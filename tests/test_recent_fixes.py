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
    assert "מאגר תורני מקוון" in about_html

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
