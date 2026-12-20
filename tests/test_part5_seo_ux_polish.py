import re
from pathlib import Path
from unittest import mock

import pytest
from bs4 import BeautifulSoup
from django.test import Client

from articles import views as views_mod
from articles.models import Article, Book, Chapter, Section

BASE_DIR = Path(__file__).resolve().parent.parent


def _extract_main_h1_count(html):
    soup = BeautifulSoup(html, "html.parser")
    wrapper = soup.find("div", class_="content-wrapper") or soup
    return len(wrapper.find_all("h1"))


@pytest.mark.django_db
def test_book_detail_and_article_detail_demote_embedded_h1_tags():
    book_with_chapters = Book.objects.create(
        title="ספר עם פרקים",
        author="משה לייבוביץ",
        summary="<h1>תקציר פנימי</h1><p>טקסט.</p>",
        is_for_sale=False,
    )
    ch = Chapter.objects.create(book=book_with_chapters, title="פרק א", order=1)
    Section.objects.create(
        chapter=ch,
        title="סעיף א",
        order=1,
        content='<h1 class="inner-title">כותרת מוורד 1</h1><p>תוכן.</p><h1>כותרת מוורד 2</h1>',
    )

    book_summary_only = Book.objects.create(
        title="ספר תקציר בלבד",
        author="משה לייבוביץ",
        summary="<h1>פתיחה</h1><p>תוכן הספר.</p><h1>המשך</h1>",
        is_for_sale=False,
    )

    article = Article.objects.create(
        title="מאמר עם כותרת פנימית",
        slug="מאמר-עם-כותרת-פנימית",
        content="<h1>כותרת פנימית במאמר</h1><p>גוף המאמר.</p>",
        is_published=True,
    )

    client = Client(HTTP_HOST="leblibrary.co.il")

    resp_ch = client.get(f"/book/{book_with_chapters.pk}/", secure=True)
    assert resp_ch.status_code == 200
    html_ch = resp_ch.content.decode("utf-8")
    assert _extract_main_h1_count(html_ch) == 1
    assert '<h3 class="inner-title h1">כותרת מוורד 1</h3>' in html_ch
    assert '<h3 class="h1">כותרת מוורד 2</h3>' in html_ch

    resp_sum = client.get(f"/book/{book_summary_only.pk}/", secure=True)
    assert resp_sum.status_code == 200
    html_sum = resp_sum.content.decode("utf-8")
    assert _extract_main_h1_count(html_sum) == 1
    assert '<h2 class="h1">פתיחה</h2>' in html_sum

    resp_art = client.get(f"/article/{article.slug}/", secure=True)
    assert resp_art.status_code == 200
    html_art = resp_art.content.decode("utf-8")
    assert _extract_main_h1_count(html_art) == 1
    assert '<h2 class="h1">כותרת פנימית במאמר</h2>' in html_art


def test_navbar_includes_advanced_search_and_hebrew_singular_plural_and_fuzzy_default():
    navbar_html = (BASE_DIR / "articles/templates/articles/includes/navbar.html").read_text(encoding="utf-8")
    assert "{% url 'articles:advanced_search' %}" in navbar_html
    assert 'data-i18n="nav_search"' in navbar_html

    books_html = (BASE_DIR / "articles/templates/articles/books_list.html").read_text(encoding="utf-8")
    assert "נמצא ספר <strong>אחד</strong>" in books_html

    adv_html = (BASE_DIR / "articles/templates/articles/advanced_search.html").read_text(encoding="utf-8")
    assert '<input type="hidden" id="searchAction" value="text_fuzzy">' in adv_html
    assert 'class="action-luxury-card active a11y-search-card-focusable" data-action="text_fuzzy"' in adv_html
    assert 'class="action-luxury-card a11y-search-card-focusable" data-action="text_exact"' in adv_html
    assert "נמצאה <span class=\"text-dark\">תוצאה אחת</span>:" in adv_html
    assert "נמצאה ויוצאה תוצאה אחת" in adv_html


@pytest.mark.django_db
def test_article_index_has_quick_search_and_letter_jump_navigation():
    Article.objects.create(title="אברהם אבינו", slug="אברהם-אבינו", content="תוכן.", is_published=True)
    Article.objects.create(title="ברכת המזון", slug="ברכת-המזון", content="תוכן.", is_published=True)

    client = Client(HTTP_HOST="leblibrary.co.il")
    resp = client.get("/index/", secure=True)
    assert resp.status_code == 200
    html = resp.content.decode("utf-8")

    assert 'id="indexQuickSearch"' in html
    assert 'id="indexLetterNav"' in html
    assert 'href="#letter-group-1"' in html
    assert 'id="letter-group-1"' in html
    assert "נמצא מאמר אחד התואם לחיפוש." in html


@pytest.mark.django_db
def test_parasha_list_highlights_current_weekly_parasha_single_and_double():
    client = Client(HTTP_HOST="leblibrary.co.il")

    with mock.patch.object(
        views_mod,
        "get_jewish_calendar_info",
        return_value={"parasha": "פרשת ויגש", "haftarah": "", "holidays": [], "hebrew_date": ""},
    ):
        resp = client.get("/parasha/", secure=True)
        assert resp.status_code == 200
        html = resp.content.decode("utf-8")
        assert "פרשת השבוע הנוכחית:" in html
        assert "פרשת ויגש" in html
        assert 'class="parasha-link  current-week"' in html
        assert '<span class="current-week-badge">השבוע</span>' in html

    assert views_mod._extract_weekly_parashot("פרשת ויקהל-פקודי") == ["ויקהל", "פקודי"]
    assert views_mod._extract_weekly_parashot("פרשת חוקת") == ["חקת"]