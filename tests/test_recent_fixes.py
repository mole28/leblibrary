import json
import re
from pathlib import Path

import pytest
from django.test import Client

BASE_DIR = Path(__file__).resolve().parent.parent


def test_es_modules_and_css_extraction_integrity():
    scripts_html = (BASE_DIR / "articles/templates/articles/includes/scripts.html").read_text(encoding="utf-8")
    base_html = (BASE_DIR / "articles/templates/articles/base.html").read_text(encoding="utf-8")

    assert len(scripts_html.splitlines()) <= 15
    assert "articles/css/live-reading.css" in base_html
    assert (BASE_DIR / "articles/static/articles/css/live-reading.css").is_file()

    expected_modules = (
        "articles/js/ui-core.js",
        "articles/js/footnotes.js",
        "articles/js/acronyms.js",
        "articles/js/live-reading.js",
    )
    for mod in expected_modules:
        assert mod in scripts_html
        mod_path = BASE_DIR / "articles/static" / mod
        assert mod_path.is_file()
        assert "console.log(" not in mod_path.read_text(encoding="utf-8")

    ui_core = (BASE_DIR / "articles/static/articles/js/ui-core.js").read_text(encoding="utf-8")
    for fn in (
        "toggleLanguage",
        "toggleDarkMode",
        "toggleAccessibilityMenu",
        "toggleAccSubMenu",
        "changeFontSize",
        "resetFontSize",
        "toggleA11yClass",
        "resetA11y",
        "openShareModal",
        "copyShareUrl",
        "sendGlobalNavMessage",
        "sendQAMessage",
    ):
        assert fn in ui_core


@pytest.mark.django_db
@pytest.mark.parametrize(
    "url,expected_type",
    [
        ("/calculator/", "WebApplication"),
        ("/volume-calculator/", "WebApplication"),
        ("/weight-calculator/", "WebApplication"),
        ("/aramaic-translator/", "SoftwareApplication"),
    ],
)
def test_tool_pages_json_ld_schema_complete(url, expected_type):
    client = Client()
    resp = client.get(url, secure=True)
    assert resp.status_code == 200
    html = resp.content.decode("utf-8")
    blocks = re.findall(r'<script[^>]+type="application/ld\+json"[^>]*>(.*?)</script>', html, re.S)
    parsed = [json.loads(b) for b in blocks]
    matches = [obj for obj in parsed if isinstance(obj, dict) and obj.get("@type") == expected_type]
    assert len(matches) == 1
    schema = matches[0]
    assert schema["url"].endswith(url)
    assert schema["isAccessibleForFree"] is True
    assert isinstance(schema.get("offers"), dict)
    assert isinstance(schema.get("author"), dict)


@pytest.mark.django_db
def test_about_and_llms_txt_updates():
    client = Client()

    about_resp = client.get("/about/", secure=True)
    assert about_resp.status_code == 200
    about_html = about_resp.content.decode("utf-8")
    assert "אודות ספריית לייבוביץ" in about_html
    assert "כלי עזר של בינה מלאכותית" in about_html
    assert "https://www.youtube.com/@leblibrary" in about_html
    assert "הבהרה: למניעת בלבול" in about_html

    llms_resp = client.get("/llms.txt", secure=True)
    assert llms_resp.status_code == 200
    llms_text = llms_resp.content.decode("utf-8")
    assert len(llms_text.strip()) > 0


def test_repo_layout_and_audit_rename():
    assert (BASE_DIR / "scripts/import_tanakh.py").is_file()
    assert not (BASE_DIR / "import_tanakh.py").exists()
    assert (BASE_DIR / "data/final_acronyms.csv").is_file()
    assert not (BASE_DIR / "final_acronyms.csv").exists()
    assert (BASE_DIR / "tests/audit/system_audit.py").is_file()
    assert not (BASE_DIR / "tests/audit/platform.py").exists()
from django.conf import settings as django_settings
from django.test import TestCase as DjangoTestCase


class AramaicParashaAndSecurityRegressionTests(DjangoTestCase):
    def test_aramaic_badge_uses_css_data_letter_without_dom_duplication(self):
        resp = self.client.get("/aramaic-translator/", secure=True)
        self.assertEqual(resp.status_code, 200)
        html = resp.content.decode("utf-8")
        self.assertIn('.letter-group-badge::before', html)
        self.assertIn('data-letter="', html)
        self.assertNotIn(
            '''<span class="letter-group-badge" aria-hidden="true">' + escapeHtml(item.first_letter)''',
            html,
        )

    def test_aramaic_lexicon_excludes_tts_pronunciation_only_entries(self):
        resp = self.client.get("/aramaic-translator/", secure=True)
        self.assertEqual(resp.status_code, 200)
        html = resp.content.decode("utf-8")
        m = re.search(r'<script id="bavli-json-data" type="application/json">(.*?)</script>', html, re.S)
        self.assertIsNotNone(m, "bavli-json-data script tag missing")
        bavli_entries = json.loads(m.group(1))
        leaked = [
            e for e in bavli_entries
            if (e.get("term") == "אחסנתיהון" and "אַחְסַנְתְּהוֹן" in e.get("he", ""))
            or e.get("term") in {"פאפיה", "הלכך"}
        ]
        self.assertEqual(leaked, [], f"TTS pronunciation entries leaked into Aramaic lexicon: {leaked}")

    def test_home_weekly_parasha_label_matches_random_selection(self):
        tpl = (BASE_DIR / "articles/templates/articles/article_list.html").read_text(encoding="utf-8")
        self.assertIn("מאמר מומלץ מפרשות השבוע:", tpl)
        self.assertNotIn("מאמר עיוני מומלץ לפרשה:", tpl)

    def test_secret_key_meets_hardening_requirements(self):
        sk = getattr(django_settings, "SECRET_KEY", "")
        self.assertGreaterEqual(len(sk), 50)
        self.assertFalse(sk.startswith("django-insecure-"))

    def test_aramaic_compiled_lexicon_has_no_tts_or_identical_leaks(self):
        from articles.aramaic_engine import get_full_compiled_lexicon

        lex = get_full_compiled_lexicon()
        self.assertGreater(len(lex), 2000)
        leaks = []
        for k, info in lex.items():
            v_raw = str(info.get("he", "")).strip()
            has_nikud = bool(re.search(r"[\u0591-\u05C7]", v_raw))
            v_clean = re.sub(r"[\u0591-\u05C7]", "", v_raw).strip()
            if v_clean == k.strip() or (has_nikud and len(v_clean.split()) <= len(k.strip().split())):
                leaks.append((k, v_raw))
        self.assertEqual(leaks, [], f"Found TTS/identical leaks in compiled Aramaic lexicon: {leaks[:10]}")

    def test_article_footnotes_full_width_and_inline_backref(self):
        from bs4 import BeautifulSoup
        from articles.models import normalize_article_footnotes_html

        raw_html = (
            '<p>טקסט מאמר עם הפניה <sup><a href="#footnote-1" class="footnote-ref">[1]</a></sup>.</p>'
            '<div class="custom-footnotes-container" style="margin-right: 10px;">'
            '<div id="footnote-1" style="margin-bottom: 15px; display: flex; align-items: flex-start;">'
            '<span style="min-width: 35px; flex-shrink: 0;">1.</span>'
            '<div class="footnote-body" style="flex: 1 1 0%; min-width: 0;">'
            'טקסט ארוך של הערת שוליים שאמור להיפרס עד סוף השורה בצורה נקייה ומקצועית.'
            '</div>'
            '</div></div>'
        )
        normalized = normalize_article_footnotes_html(raw_html)
        soup = BeautifulSoup(normalized, "html.parser")
        fn_div = soup.find(id="footnote-1")
        self.assertIsNotNone(fn_div)
        self.assertIn("footnote-item", fn_div.get("class") or [])
        body_div = fn_div.find("div", class_="footnote-body", recursive=False)
        self.assertIsNotNone(body_div)
        # ודא שמתקיים המבנה של 3 ילדים ישירים (מספר, גוף ההערה, חץ חזרה) ושאין style דורסני על החץ
        backref = fn_div.find("a", class_="footnote-backref", recursive=False)
        self.assertIsNotNone(backref)
        self.assertFalse(backref.has_attr("style"))

        tpl = (BASE_DIR / "articles/templates/articles/article_detail.html").read_text(encoding="utf-8")
        self.assertIn(".custom-footnotes-container .footnote-body", tpl)
        self.assertIn("text-align: justify !important;", tpl)

    def test_tts_azure_support_and_non_destructive_regeneration(self):
        import os
        import pathlib
        import tempfile
        from unittest import mock
        from articles import views as v_mod

        v_src = (BASE_DIR / "articles/views.py").read_text(encoding="utf-8")
        self.assertIn("def _generate_audio_via_azure(", v_src)
        self.assertIn("AZURE_SPEECH_KEY", v_src)
        self.assertIn("he-IL-AvriNeural", v_src)
        self.assertNotIn("he-IL-HilaNeural", v_src)
        self.assertIn("os.path.getsize(file_path) < 1024", v_src)

        # ודא ש-trigger_article_audio_pregeneration אינו מוחק קובץ שמע קיים לפני שהחדש מוכן
        trig_start = v_src.index("def trigger_article_audio_pregeneration(")
        trig_end = v_src.index("@ratelimit(", trig_start)
        self.assertNotIn("os.remove", v_src[trig_start:trig_end])

        # בדיקת קיבוץ מקטעים ל-Azure
        grouped = v_mod._group_chunks_for_azure(["א" * 1000, "ב" * 1000, "ג" * 1000], max_chars=2200)
        self.assertEqual(len(grouped), 2)

        # בדיקת החלפה אטומית: כישלון יצירה לא מוחק קובץ שמע תקין קיים
        with tempfile.TemporaryDirectory() as tmpdir:
            existing = pathlib.Path(tmpdir) / "article_999.mp3"
            existing.write_bytes(b"VALID_MP3" * 200)
            with mock.patch.dict(os.environ, {"AZURE_SPEECH_KEY": ""}, clear=False),                  mock.patch.object(v_mod.edge_tts, "Communicate", side_effect=RuntimeError("blocked")):
                with self.assertRaises(RuntimeError):
                    v_mod.generate_audio_sync("טקסט לבדיקה", str(existing))
            self.assertTrue(existing.exists())
            self.assertEqual(existing.read_bytes(), b"VALID_MP3" * 200)

    def test_legacy_article_redirects_and_deleted_id_404(self):
        from urllib.parse import quote
        from django.test import Client
        from articles.models import Article

        c = Client(HTTP_HOST="leblibrary.co.il")
        r_missing = c.get("/article/999999/", secure=True)
        self.assertEqual(r_missing.status_code, 404)

        art = Article.objects.create(
            title="מאמר בדיקת הפניה",
            slug="מאמר-בדיקת-הפניה",
            content="תוכן לבדיקת הפניית 301 נקייה.",
            is_published=True,
        )
        expected_loc = f"/article/{quote(art.slug)}/"
        for old_url in (f"/article/{art.id}/", f"/article/article-{art.id}/"):
            resp = c.get(old_url, secure=True)
            self.assertEqual(resp.status_code, 301)
            self.assertEqual(resp["Location"], expected_loc)

    def test_article_youtube_video_card_and_url_validation(self):
        from django.test import Client
        from articles.models import Article

        c = Client(HTTP_HOST="leblibrary.co.il")
        art = Article.objects.create(
            title="מאמר עם שיעור יוטיוב",
            slug="מאמר-עם-שיעור-יוטיוב",
            content="תוכן מאמר לבדיקה.",
            is_published=True,
            youtube_url="https://youtu.be/0P517UKpamk",
        )
        self.assertEqual(art.youtube_video_id, "0P517UKpamk")
        self.assertEqual(art.youtube_watch_url, "https://www.youtube.com/watch?v=0P517UKpamk")

        resp = c.get(f"/article/{art.slug}/", secure=True)
        self.assertEqual(resp.status_code, 200)
        html = resp.content.decode("utf-8")
        self.assertIn('class="yt-video-promo', html)
        self.assertIn("https://www.youtube.com/watch?v=0P517UKpamk", html)
        self.assertIn('rel="noopener noreferrer"', html)
        self.assertLess(html.index('class="yt-video-promo'), html.index('<header class="text-center mb-5">'))

        # קישור לא תקין או ריק לא מציג כרטיס
        art.youtube_url = "javascript:alert(1)"
        self.assertEqual(art.youtube_video_id, "")
        art.save()
        resp2 = c.get(f"/article/{art.slug}/", secure=True)
        self.assertNotIn('class="yt-video-promo', resp2.content.decode("utf-8"))
