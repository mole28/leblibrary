import codecs
from pathlib import Path

import pytest
from django.test import Client

BASE_DIR = Path(__file__).resolve().parent.parent


def test_requirements_txt_is_clean_utf8_and_pinned_to_django_52():
    req_path = BASE_DIR / "requirements.txt"
    raw = req_path.read_bytes()
    assert not raw.startswith(codecs.BOM_UTF8), "requirements.txt must not contain UTF-8 BOM"

    lines = [line.strip() for line in raw.decode("utf-8").splitlines() if line.strip() and not line.strip().startswith("#")]
    assert "Django==5.2.20" in lines
    assert any(line.startswith("Pillow>=13.0.0") for line in lines)
    assert not any(line.lower().startswith("sentence-transformers") for line in lines)
    assert not any(line.lower().startswith("django-ratelimit") for line in lines)


def test_ci_workflow_matches_django_52_lts():
    ci_text = (BASE_DIR / ".github/workflows/ci.yml").read_text(encoding="utf-8")
    assert "RemovedInDjango51Warning" not in ci_text
    assert "RemovedInDjango61Warning" in ci_text
    assert "python manage.py check --deploy" in ci_text
    assert "python tests/audit/security.py --offline" in ci_text
    assert "python tests/audit/performance.py --offline" in ci_text
    assert "python tests/audit/seo_accessibility.py --offline" in ci_text


def test_floating_ai_consolidated_and_a11y_button_refined():
    modals_html = (BASE_DIR / "articles/templates/articles/includes/modals.html").read_text(encoding="utf-8")
    base_html = (BASE_DIR / "articles/templates/articles/base.html").read_text(encoding="utf-8")
    ui_js = (BASE_DIR / "articles/static/articles/js/ui-core.js").read_text(encoding="utf-8")

    assert 'id="aiHubBtn"' in modals_html
    assert 'id="aiAssistantModal"' in modals_html
    assert 'id="aiQaTabBtn"' in modals_html
    assert 'id="aiNavTabBtn"' in modals_html
    assert 'id="globalQAChatBox"' in modals_html
    assert 'id="globalNavChatBox"' in modals_html
    assert 'id="globalQAInput"' in modals_html
    assert 'id="globalNavInput"' in modals_html
    assert "global-ai-side-btn" not in modals_html
    assert "draggableQaPill" not in modals_html
    assert "qa-floating-pill" not in modals_html

    assert "#d927c8" not in base_html
    assert "width: 80px; height: 70px;" not in base_html
    assert ".acc-toggle-btn { position: fixed; left: 0; top: 18%; width: 46px; height: 46px;" in base_html
    assert ".ai-hub-btn { position: fixed; bottom: 24px; left: 24px;" in base_html
    assert ".ai-hub-btn, .site-footer" in base_html

    assert "sendQAMessage" in ui_js
    assert "sendGlobalNavMessage" in ui_js
    assert "draggableQaPill" not in ui_js
    assert "touchstart" not in ui_js

    for rel in ("articles/templates/articles/book_detail.html", "articles/templates/articles/article_detail.html"):
        tpl = (BASE_DIR / rel).read_text(encoding="utf-8")
        assert "body.zen-mode .ai-hub-btn," in tpl
        assert "global-ai-side-btn" not in tpl
        assert "qa-floating-pill" not in tpl


@pytest.mark.django_db
def test_rendered_home_page_has_single_ai_hub_and_refined_floating_controls():
    client = Client(HTTP_HOST="leblibrary.co.il")
    resp = client.get("/", secure=True)
    assert resp.status_code == 200
    html = resp.content.decode("utf-8")

    assert 'id="aiHubBtn"' in html
    assert 'id="aiAssistantModal"' in html
    assert 'id="acc-floating-toggle"' in html
    assert 'id="draggableQaPill"' not in html
    assert "global-ai-side-btn" not in html
