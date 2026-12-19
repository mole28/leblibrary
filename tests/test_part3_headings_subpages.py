import re
from pathlib import Path

import pytest
from bs4 import BeautifulSoup
from django.test import Client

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
@pytest.mark.parametrize(
    "url",
    [
        "/calculator/",
        "/volume-calculator/",
        "/weight-calculator/",
    ],
)
def test_calculator_pages_have_single_h1_and_ordered_h2_headings(url):
    client = Client(HTTP_HOST="leblibrary.co.il")
    resp = client.get(url, secure=True)
    assert resp.status_code == 200
    levels = _extract_main_heading_levels(resp.content.decode("utf-8"))
    _assert_valid_heading_hierarchy(levels)
    assert levels == [1, 2, 2]


@pytest.mark.django_db
def test_books_list_heading_hierarchy_and_dark_mode_selector():
    Book.objects.create(title="ספר קריאה לבדיקה", author="משה לייבוביץ", is_for_sale=False)
    Book.objects.create(title="ספר חנות לבדיקה", author="משה לייבוביץ", is_for_sale=True, price=50, stock=3)

    client = Client(HTTP_HOST="leblibrary.co.il")
    resp = client.get("/books/", secure=True)
    assert resp.status_code == 200
    html = resp.content.decode("utf-8")
    levels = _extract_main_heading_levels(html)
    _assert_valid_heading_hierarchy(levels)
    assert 4 not in levels
    assert 5 not in levels
    assert "body.dark-mode .store-card-hover h3" in html


@pytest.mark.django_db
def test_qa_list_heading_hierarchy_and_search_aria_labels():
    QA.objects.create(question="שאלה לבדיקת כותרות", answer="תשובה לבדיקה", category="הלכה")

    client = Client(HTTP_HOST="leblibrary.co.il")
    resp = client.get("/qa/", secure=True)
    assert resp.status_code == 200
    html = resp.content.decode("utf-8")
    levels = _extract_main_heading_levels(html)
    _assert_valid_heading_hierarchy(levels)
    assert 4 not in levels
    assert 5 not in levels
    assert 'aria-label="חיפוש בשאלות ותשובות"' in html
    assert 'aria-label="חפש בשאלות ותשובות"' in html


@pytest.mark.django_db
def test_parasha_detail_heading_hierarchy():
    Article.objects.create(
        title="מאמר לבדיקת פרשת בראשית",
        slug="מאמר-לבדיקת-פרשת-בראשית",
        content="תוכן לבדיקה.",
        parasha=",בראשית,",
        is_published=True,
    )

    client = Client(HTTP_HOST="leblibrary.co.il")
    resp = client.get("/parasha/בראשית/", secure=True)
    assert resp.status_code == 200
    levels = _extract_main_heading_levels(resp.content.decode("utf-8"))
    _assert_valid_heading_hierarchy(levels)
    assert levels == [1, 2, 3]