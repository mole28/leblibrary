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
        assert f"articles/js/{mod.split('/')[-1]}" in scripts_html or mod in scripts_html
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
    assert "\u05e2\u05e9\u05e8\u05d5\u05ea \u05de\u05d0\u05de\u05e8\u05d9\u05dd" in about_html

    llms_resp = client.get("/llms.txt", secure=True)
    assert llms_resp.status_code == 200
    llms_text = llms_resp.content.decode("utf-8")
    assert "\u05d4\u05e8\u05d1 \u05de\u05e9\u05d4 \u05dc\u05d9\u05d9\u05d1\u05d5\u05d1\u05d9\u05e5" in llms_text


def test_repo_layout_and_audit_rename():
    assert (BASE_DIR / "scripts/import_tanakh.py").is_file()
    assert not (BASE_DIR / "import_tanakh.py").exists()
    assert (BASE_DIR / "data/final_acronyms.csv").is_file()
    assert not (BASE_DIR / "final_acronyms.csv").exists()
    assert (BASE_DIR / "tests/audit/system_audit.py").is_file()
    assert not (BASE_DIR / "tests/audit/platform.py").exists()
