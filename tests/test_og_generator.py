# -*- coding: utf-8 -*-
from pathlib import Path
from PIL import Image

from articles.og_generator import (
    OG_HEIGHT,
    OG_WIDTH,
    compute_og_hash,
    ensure_article_og_image,
    expected_og_filename,
    font_supports_hebrew_and_latin,
)


def test_bundled_hebrew_font_has_full_hebrew_latin_cmap_and_ofl_license():
    fonts_dir = Path("articles/static/fonts")
    ttf_files = [p for p in fonts_dir.glob("*.ttf") if p.stat().st_size > 15_000]
    assert ttf_files, "Expected bundled Hebrew .ttf font in articles/static/fonts/"
    for ttf in ttf_files:
        assert font_supports_hebrew_and_latin(ttf), f"Font {ttf.name} is missing Hebrew or Latin glyphs!"
    ofl = fonts_dir / "OFL_FrankRuhlLibre.txt"
    assert ofl.exists() and "OFL" in ofl.read_text(encoding="utf-8").upper()


def test_og_generator_handles_edge_cases_and_exact_dimensions(tmp_path):
    cases = [
        (48, 'לקראת שנת מעשר שני - התשפ"ז', ",ראה,"),
        (58, 'הקשר בין א"י לעמ"י הוא כקשר נישואין', ",general,"),
        (53, "ברכת חכם הרזים \u2014 על ראיית 600,000 מישראל", ""),
        (901, "", ""),
        (902, 'כותרת ארוכה במיוחד עם גרשיים התשפ"ז, מקף \u2014 ומספר 2026 וגם SEO באנגלית ' * 2, ",בראשית,"),
        (903, "א" * 60, ""),
    ]
    for aid, title, parasha in cases:
        out = ensure_article_og_image(tmp_path, aid, title, parasha, is_published=True)
        assert out is not None and out.exists()
        with Image.open(out) as im:
            assert im.format == "PNG"
            assert im.size == (OG_WIDTH, OG_HEIGHT)


def test_og_generator_versioning_and_stale_cleanup(tmp_path):
    p1 = ensure_article_og_image(tmp_path, 77, "כותרת מקורית", ",נח,", is_published=True)
    assert p1 is not None and p1.exists()
    assert p1.name == expected_og_filename(77, "כותרת מקורית", ",נח,")

    p1_again = ensure_article_og_image(tmp_path, 77, "כותרת מקורית", ",נח,", is_published=True)
    assert p1_again == p1
    assert len(list(tmp_path.glob("article_77_*.png"))) == 1

    p2 = ensure_article_og_image(tmp_path, 77, "כותרת מעודכנת", ",נח,", is_published=True)
    assert p2 is not None and p2.exists()
    assert p2.name != p1.name
    assert not p1.exists()
    assert len(list(tmp_path.glob("article_77_*.png"))) == 1


def test_og_generator_unpublished_draft_never_generates_and_cleans_up(tmp_path):
    p_pub = ensure_article_og_image(tmp_path, 88, "מאמר שיהפוך לטיוטה", "", is_published=True)
    assert p_pub is not None and p_pub.exists()

    res = ensure_article_og_image(tmp_path, 88, "מאמר שיהפוך לטיוטה", "", is_published=False)
    assert res is None
    assert list(tmp_path.glob("article_88_*.png")) == []


def test_og_hash_is_deterministic_and_sensitive_to_subtitle():
    h1 = compute_og_hash("ברכת חכם הרזים", "ספריית לייבוביץ \u2022 מאמר תורני")
    h2 = compute_og_hash("ברכת חכם הרזים", "ספריית לייבוביץ \u2022 מאמר תורני")
    h3 = compute_og_hash("ברכת חכם הרזים", "ספריית לייבוביץ \u2022 פרשת ראה")
    assert len(h1) == 8
    assert h1 == h2
    assert h1 != h3


import json
import re
import pytest
from django.test import Client, override_settings


@pytest.mark.django_db
def test_article_detail_renders_static_og_twitter_and_valid_json_ld(tmp_path):
    from articles.apps import _sync_article_og_on_disk
    from articles.models import Article

    with override_settings(MEDIA_ROOT=str(tmp_path)):
        art = Article.objects.create(
            title='לקראת שנת מעשר שני - התשפ"ז',
            slug='test-og-phase-b-published',
            parasha=',ראה,',
            content='<p>תוכן המאמר ללא שינוי.</p>',
            is_published=True,
            seo_description='תיאור SEO מסונכרן ל-Schema.',
        )
        _sync_article_og_on_disk(art.pk, art.title, art.parasha, art.is_published)
        assert art.has_generated_og_image is True
        expected_url = art.og_image_absolute_url
        assert f"/media/og/article_{art.pk}_" in expected_url

        client = Client(HTTP_HOST="leblibrary.co.il")
        resp = client.get(f"/article/{art.slug}/", secure=True)
        assert resp.status_code == 200
        html = resp.content.decode("utf-8")

        assert f'property="og:image" content="{expected_url}"' in html
        assert 'property="og:image:width" content="1200"' in html
        assert 'property="og:image:height" content="630"' in html
        assert 'property="og:site_name" content="ספריית לייבוביץ"' in html
        assert 'property="og:locale" content="he_IL"' in html
        assert 'name="twitter:card" content="summary_large_image"' in html
        assert f'name="twitter:image" content="{expected_url}"' in html

        ld_blocks = re.findall(
            r'<script[^>]*type="application/ld\+json"[^>]*>(.*?)</script>',
            html,
            flags=re.DOTALL | re.IGNORECASE,
        )
        assert len(ld_blocks) >= 2
        graphs = []
        for raw_ld in ld_blocks:
            parsed = json.loads(raw_ld)
            graphs.extend(parsed.get("@graph", [parsed]))

        org = next(n for n in graphs if n.get("@id") == "https://leblibrary.co.il/#organization")
        assert org["logo"]["@type"] == "ImageObject"
        assert org["logo"]["url"].endswith("/static/images/icon-512x512.png")

        scholar = next(n for n in graphs if n.get("@type") == "ScholarlyArticle")
        assert scholar["description"] == "תיאור SEO מסונכרן ל-Schema."
        assert scholar["image"]["@type"] == "ImageObject"
        assert scholar["image"]["url"] == expected_url
        assert scholar["image"]["width"] == 1200
        assert scholar["image"]["height"] == 630


@pytest.mark.django_db
def test_article_without_generated_og_or_draft_falls_back_cleanly(tmp_path):
    from articles.apps import _sync_article_og_on_disk
    from articles.models import Article

    with override_settings(MEDIA_ROOT=str(tmp_path)):
        art = Article.objects.create(
            title='מאמר לפני ייצור תמונה',
            slug='test-og-fallback-article',
            content='<p>בדיקת fallback.</p>',
            is_published=True,
        )
        assert art.has_generated_og_image is False
        assert art.og_image_absolute_url == "https://leblibrary.co.il/static/images/icon-512x512.png"

        client = Client(HTTP_HOST="leblibrary.co.il")
        resp = client.get(f"/article/{art.slug}/", secure=True)
        assert resp.status_code == 200
        html = resp.content.decode("utf-8")
        assert 'name="twitter:card" content="summary"' in html
        assert 'property="og:image:width" content="512"' in html

        draft = Article.objects.create(
            title='טיוטה פנימית חסויה',
            slug='test-og-secret-draft',
            content='<p>טיוטה.</p>',
            is_published=False,
        )
        _sync_article_og_on_disk(draft.pk, draft.title, draft.parasha, draft.is_published)
        assert draft.has_generated_og_image is False
        assert draft.og_image_filename == ""
        assert list((tmp_path / "og").glob(f"article_{draft.pk}_*.png")) == []
