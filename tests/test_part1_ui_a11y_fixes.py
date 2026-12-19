import re
from pathlib import Path

import pytest
from django.test import Client

from articles.models import Article

BASE_DIR = Path(__file__).resolve().parent.parent


def test_modals_accessibility_and_ai_disclaimers():
    modals_html = (BASE_DIR / "articles/templates/articles/includes/modals.html").read_text(encoding="utf-8")

    assert re.search(
        r'<button\b[^>]*id="acc-floating-toggle"[^>]*aria-controls="acc-main-menu"[^>]*aria-expanded="false"',
        modals_html,
    )
    assert '<div id="acc-floating-toggle"' not in modals_html
    assert 'aria-label="איפוס כל ההגדרות"' in modals_html
    assert 'aria-label="סגור תפריט נגישות"' in modals_html
    assert 'aria-label="עוזר AI להתמצאות באתר"' in modals_html

    assert 'aria-labelledby="aiGlobalNavModalTitle"' in modals_html
    assert 'id="aiGlobalNavModalTitle"' in modals_html
    assert 'aria-labelledby="aiQAModalTitle"' in modals_html
    assert 'id="aiQAModalTitle"' in modals_html
    assert 'aria-labelledby="luxShareModalTitle"' in modals_html
    assert 'id="luxShareModalTitle"' in modals_html
    assert '<h5 class="modal-title' not in modals_html

    assert 'role="note"' in modals_html
    assert "הערת שקיפות (AI):" in modals_html
    assert "הסתייגות הלכתית וטכנולוגית:" in modals_html
    assert "אין לסמוך על תשובות ה-AI להלכה למעשה" in modals_html


def test_ai_modal_partials_match_accessibility_and_disclaimers():
    qa_html = (BASE_DIR / "articles/templates/articles/partials/ai_qa_modal.html").read_text(encoding="utf-8")
    nav_html = (BASE_DIR / "articles/templates/articles/partials/ai_nav_modal.html").read_text(encoding="utf-8")

    assert 'aria-labelledby="aiQAModalTitle"' in qa_html
    assert '<h2 id="aiQAModalTitle"' in qa_html
    assert 'role="note"' in qa_html
    assert "הסתייגות הלכתית וטכנולוגית:" in qa_html
    assert 'aria-label="סגור"' in qa_html
    assert 'aria-label="שלח שאלה"' in qa_html

    assert 'aria-labelledby="aiGlobalNavModalTitle"' in nav_html
    assert '<h2 id="aiGlobalNavModalTitle"' in nav_html
    assert 'role="note"' in nav_html
    assert "הערת שקיפות (AI):" in nav_html
    assert 'aria-label="סגור"' in nav_html
    assert 'aria-label="שלח שאלת ניווט"' in nav_html


def test_article_index_template_contrast_heading_hierarchy_and_scoped_css():
    index_html = (BASE_DIR / "articles/templates/articles/article_index.html").read_text(encoding="utf-8")

    assert "article-index-card" in index_html
    assert "color: #1d4ed8;" in index_html
    assert "color: #4e8cff;" not in index_html
    assert "body.dark-mode .article-link" in index_html
    assert ".article-index-card ul {" in index_html
    assert ".article-index-card ul li::marker {" in index_html
    assert re.search(r"^\s*ul\s*\{", index_html, re.M) is None
    assert "<h4" not in index_html


@pytest.mark.django_db
def test_rendered_home_and_index_pages_include_part1_fixes():
    Article.objects.create(
        title="בדיקת אינדקס מאמרים",
        slug="בדיקת-אינדקס-מאמרים",
        content="תוכן בדיקה.",
        is_published=True,
    )
    client = Client(HTTP_HOST="leblibrary.co.il")

    home_resp = client.get("/", secure=True)
    assert home_resp.status_code == 200
    home_html = home_resp.content.decode("utf-8")
    assert '<button type="button" id="acc-floating-toggle"' in home_html
    assert "הסתייגות הלכתית וטכנולוגית:" in home_html
    assert "הערת שקיפות (AI):" in home_html
    assert '<h2 id="aiQAModalTitle"' in home_html

    index_resp = client.get("/index/", secure=True)
    assert index_resp.status_code == 200
    index_html = index_resp.content.decode("utf-8")
    assert "article-index-card" in index_html
    assert "color: #1d4ed8;" in index_html
    assert "בדיקת אינדקס מאמרים" in index_html
    assert len(re.findall(r"<h1\b", index_html)) == 1