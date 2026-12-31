# -*- coding: utf-8 -*-
from pathlib import Path
from PIL import Image

from articles.og_generator import (
    OG_HEIGHT,
    OG_WIDTH,
    compute_og_hash,
    ensure_article_og_image,
    expected_og_filename,
)


def test_bundled_hebrew_font_and_ofl_license_exist():
    fonts_dir = Path("articles/static/fonts")
    ttf_files = [p for p in fonts_dir.glob("*.ttf") if p.stat().st_size > 15_000]
    assert ttf_files, "Expected bundled Hebrew .ttf font in articles/static/fonts/"
    ofl = fonts_dir / "OFL_FrankRuhlLibre.txt"
    assert ofl.exists() and "OFL" in ofl.read_text(encoding="utf-8").upper()


def test_og_generator_handles_edge_cases_and_exact_dimensions(tmp_path):
    cases = [
        (48, 'לקראת שנת מעשר שני - התשפ"ז', ",ראה,"),
        (58, 'הקשר בין א"י לעמ"י הוא כקשר נישואין', ",general,"),
        (53, "ברכת חכם הרזים — על ראיית 600,000 מישראל", ""),
        (901, "", ""),
        (902, 'כותרת ארוכה במיוחד עם גרשיים התשפ"ז, מקף — ומספר 2026 וגם SEO באנגלית ' * 2, ",בראשית,"),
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
    h1 = compute_og_hash("ברכת חכם הרזים", "ספריית לייבוביץ • מאמר תורני")
    h2 = compute_og_hash("ברכת חכם הרזים", "ספריית לייבוביץ • מאמר תורני")
    h3 = compute_og_hash("ברכת חכם הרזים", "ספריית לייבוביץ • פרשת ראה")
    assert len(h1) == 8
    assert h1 == h2
    assert h1 != h3
