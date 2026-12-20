import re
from pathlib import Path

import pytest
from bs4 import BeautifulSoup
from django.test import Client

from articles import views as views_mod
from articles.models import Book

BASE_DIR = Path(__file__).resolve().parent.parent


def test_ci_workflow_runs_deploy_check_and_offline_audit_suites():
    ci_text = (BASE_DIR / ".github/workflows/ci.yml").read_text(encoding="utf-8")

    assert "python manage.py check --deploy" in ci_text
    assert "python tests/test_regression.py --offline" in ci_text
    assert "python tests/audit/migrations.py" in ci_text
    assert "python tests/audit/security.py --offline" in ci_text
    assert "python tests/audit/performance.py --offline" in ci_text
    assert "python tests/audit/seo_accessibility.py --offline" in ci_text


def test_duplicate_articles_pytest_ini_removed():
    assert (BASE_DIR / "pytest.ini").is_file()
    assert not (BASE_DIR / "articles/pytest.ini").exists()


def test_normalize_embedded_headings_strips_empty_headings():
    fn = views_mod._normalize_embedded_headings

    assert fn("<h3>&nbsp;</h3><h2>פרק א</h2>", min_level=2) == "<h2>פרק א</h2>"
    assert fn("<h3>   <br/> </h3><p>תוכן</p>", min_level=2) == "<p>תוכן</p>"
    assert fn("<h3><strong>&nbsp;</strong></h3><h1>שער</h1>", min_level=2) == '<h2 class="h1">שער</h2>'


@pytest.mark.django_db
def test_book_detail_page_starts_heading_tree_at_h1_without_toc_h2_before_it():
    book = Book.objects.create(
        title="ספר לבדיקת תוכן עניינים",
        author="משה לייבוביץ",
        summary="<h3>&nbsp;</h3><h1>שער ראשון</h1><p>טקסט.</p>",
        is_for_sale=False,
    )
    client = Client(HTTP_HOST="leblibrary.co.il")
    resp = client.get(f"/book/{book.pk}/", secure=True)
    assert resp.status_code == 200
    html = resp.content.decode("utf-8")

    soup = BeautifulSoup(html, "html.parser")
    wrapper = soup.find("div", class_="content-wrapper") or soup
    levels = [int(tag.name[1]) for tag in wrapper.find_all(re.compile(r"^h[1-6]$"))]
    assert levels[0] == 1
    assert levels.count(1) == 1
    assert "<h3>&nbsp;</h3>" not in html

def test_ai_engine_uses_active_gemini_models_without_retired_versions():
    ai_src = (BASE_DIR / "articles/ai_engine.py").read_text(encoding="utf-8")

    for retired in ("gemini-2.5-flash", "gemini-2.5-flash-lite", "gemini-2.0-flash", "gemini-1.5-flash-latest"):
        assert retired not in ai_src
    assert "gemini-flash-latest" in ai_src
    assert "gemini-3.5-flash-lite" in ai_src
