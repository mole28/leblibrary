import re
from pathlib import Path
from unittest import mock

import pytest
from bs4 import BeautifulSoup
from django.core.cache import cache
from django.test import Client

from articles.clusters_engine import ClusterEngine
from articles.models import Article, Book, QA

BASE_DIR = Path(__file__).resolve().parent.parent


def _extract_main_heading_levels(html):
    soup = BeautifulSoup(html, "html.parser")
    wrapper = soup.find("div", class_="content-wrapper") or soup
    return [int(tag.name[1]) for tag in wrapper.find_all(re.compile(r"^h[1-6]$"))]


def _assert_valid_heading_hierarchy(levels):
    assert levels.count(1) == 1
    assert levels[0] == 1
    for prev, curr in zip(levels, levels[1:]):
        assert curr <= prev + 1, f"Skipped heading level from h{prev} to h{curr} in {levels}"


@pytest.mark.django_db
def test_home_page_heading_hierarchy_and_mobile_search_styles():
    cache.clear()
    Article.objects.create(
        title="מאמר לבדיקת דף הבית",
        slug="מאמר-לבדיקת-דף-הבית",
        content="תוכן מאמר לבדיקה.",
        parasha=",בראשית,",
        is_published=True,
    )
    Book.objects.create(title="ספר קריאה לבדיקת בית", author="משה לייבוביץ", is_for_sale=False)
    Book.objects.create(title="ספר חנות לבדיקת בית", author="משה לייבוביץ", is_for_sale=True, price=60, stock=5)
    QA.objects.create(question="שאלה לבדיקת דף הבית", answer="תשובה לבדיקה.", category="ברכות")

    client = Client(HTTP_HOST="leblibrary.co.il")

    resp = client.get("/", secure=True)
    assert resp.status_code == 200
    html = resp.content.decode("utf-8")
    levels = _extract_main_heading_levels(html)
    _assert_valid_heading_hierarchy(levels)
    assert 4 not in levels
    assert 5 not in levels
    assert 'aria-label="חיפוש חופשי במאמרים, שו״ת וספרים"' in html
    assert "#live-search-input { font-size: 1rem !important;" in html
    assert "מאמר מומלץ מפרשות השבוע:" in html

    for tab in ("articles", "books", "qa"):
        s_resp = client.get("/", {"q": "לבדיקת", "tab": tab}, secure=True)
        assert s_resp.status_code == 200
        s_levels = _extract_main_heading_levels(s_resp.content.decode("utf-8"))
        _assert_valid_heading_hierarchy(s_levels)


@pytest.mark.django_db
def test_article_detail_heading_hierarchy():
    tpl = (BASE_DIR / "articles/templates/articles/article_detail.html").read_text(encoding="utf-8")
    assert '<h2 class="fw-bold mb-0 bm-main-title">' in tpl
    assert '<h4 class="fw-bold mb-0 bm-main-title">' not in tpl

    art = Article.objects.create(
        title="מאמר לבדיקת כותרות",
        slug="מאמר-לבדיקת-כותרות",
        content="<p>פסקת פתיחה.</p><h2>פרק ראשון</h2><p>תוכן הפרק.</p>",
        is_published=True,
    )
    fake_learning = {
        "is_visible_to_public": True,
        "connections_status": "approved",
        "cluster": {"cluster_id": "shabbat", "cluster_title": "שבת", "icon": "bi-stars"},
        "navigation": {"total_in_path": 1},
        "related_articles": [],
        "book_units": [],
        "related_qas": [],
        "smart_tools": [],
    }
    client = Client(HTTP_HOST="leblibrary.co.il")
    with mock.patch.object(ClusterEngine, "get_learning_context", return_value=fake_learning):
        resp = client.get(f"/article/{art.slug}/", secure=True)
    assert resp.status_code == 200
    html = resp.content.decode("utf-8")
    levels = _extract_main_heading_levels(html)
    _assert_valid_heading_hierarchy(levels)
    assert '<h2 class="fw-bold mb-0 bm-main-title">' in html


@pytest.mark.django_db
def test_article_index_skips_cluster_engine_when_no_cluster_param():
    Article.objects.create(
        title="אלף מאמר לבדיקה",
        slug="אלף-מאמר-לבדיקה",
        content="תוכן לבדיקה.",
        is_published=True,
    )
    client = Client(HTTP_HOST="leblibrary.co.il")

    with mock.patch.object(ClusterEngine, "get_public_index_clusters") as mocked_clusters:
        resp = client.get("/index/", secure=True)
        assert resp.status_code == 200
        assert mocked_clusters.call_count == 0
        assert "אלף מאמר לבדיקה" in resp.content.decode("utf-8")

    with mock.patch.object(
        ClusterEngine,
        "get_public_index_clusters",
        return_value={"clusters": [], "selected_cluster": None, "public_enabled": True},
    ) as mocked_clusters_filtered:
        resp2 = client.get("/index/?cluster=shabbat", secure=True)
        assert resp2.status_code == 200
        assert mocked_clusters_filtered.call_count == 1