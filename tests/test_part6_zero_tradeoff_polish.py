import re
from pathlib import Path
from unittest import mock

import pytest
from bs4 import BeautifulSoup
from django.test import Client

from articles import views as views_mod
from articles.models import Article, Book, Chapter, Section

BASE_DIR = Path(__file__).resolve().parent.parent


def _extract_article_heading_levels(html):
    soup = BeautifulSoup(html, "html.parser")
    wrapper = soup.find("div", class_="content-wrapper") or soup
    assert len(wrapper.find_all("h1")) == 1
    article_el = wrapper.find("article") or wrapper
    return [int(tag.name[1]) for tag in article_el.find_all(re.compile(r"^h[1-6]$"))]


def _assert_valid_heading_hierarchy(levels):
    assert levels.count(1) == 1
    assert levels[0] == 1
    for prev, curr in zip(levels, levels[1:]):
        assert curr <= prev + 1, f"Skipped heading level from h{prev} to h{curr} in {levels}"


def test_normalize_embedded_headings_hierarchy_and_visual_size_preservation():
    fn = views_mod._normalize_embedded_headings

    assert fn("<h2>תקין</h2><h3>משנה</h3>", min_level=2) == "<h2>תקין</h2><h3>משנה</h3>"

    shifted = fn('<h1 class="lead-h">ראשי</h1><h2>משנה</h2><h4>עמוק</h4>', min_level=2)
    assert shifted == '<h2 class="lead-h h1">ראשי</h2><h3 class="h2">משנה</h3><h4>עמוק</h4>'

    section_shifted = fn("<h1>ראשי</h1><h2>משנה</h2><h4>פרט</h4>", min_level=3)
    assert section_shifted == '<h3 class="h1">ראשי</h3><h4 class="h2">משנה</h4><h5 class="h4">פרט</h5>'

    gap_fixed = fn("<h2>א</h2><h4>ב</h4><h2>ג</h2><h4>ד</h4>", min_level=2)
    assert gap_fixed == '<h2>א</h2><h3 class="h4">ב</h3><h2>ג</h2><h3 class="h4">ד</h3>'

    preserved_size_class = fn('<h1 class="fs-3">כותרת</h1>', min_level=2)
    assert preserved_size_class == '<h2 class="fs-3">כותרת</h2>'


@pytest.mark.django_db
def test_rendered_book_and_article_have_no_heading_skips_and_preserve_sizes():
    book_summary = Book.objects.create(
        title="ספר תקציר מלא",
        author="משה לייבוביץ",
        summary="<h1>שער א</h1><h2>פרק א</h2><h4>סעיף א</h4>",
        is_for_sale=False,
    )
    book_chapters = Book.objects.create(
        title="ספר עם פרקים ותקציר",
        author="משה לייבוביץ",
        summary="<h1>על המהדורה</h1><h3>הערה</h3>",
        is_for_sale=True,
        price=70,
        stock=2,
    )
    ch = Chapter.objects.create(book=book_chapters, title="פרק ראשון", order=1)
    Section.objects.create(
        chapter=ch,
        title="סעיף ראשון",
        order=1,
        content="<h1>כותרת ראשית</h1><h2>כותרת משנה</h2><h4>תת פרט</h4>",
    )
    article = Article.objects.create(
        title="מאמר היררכיה מלאה",
        slug="מאמר-היררכיה-מלאה",
        content="<h1>חלק א</h1><h2>סעיף א</h2><h4>ביאור</h4>",
        is_published=True,
    )

    client = Client(HTTP_HOST="leblibrary.co.il")

    resp_sum = client.get(f"/book/{book_summary.pk}/", secure=True)
    assert resp_sum.status_code == 200
    html_sum = resp_sum.content.decode("utf-8")
    _assert_valid_heading_hierarchy(_extract_article_heading_levels(html_sum))
    assert '<h2 class="h1">שער א</h2>' in html_sum
    assert '<h3 class="h2">פרק א</h3>' in html_sum
    assert "<h4>סעיף א</h4>" in html_sum

    resp_ch = client.get(f"/book/{book_chapters.pk}/", secure=True)
    assert resp_ch.status_code == 200
    html_ch = resp_ch.content.decode("utf-8")
    _assert_valid_heading_hierarchy(_extract_article_heading_levels(html_ch))
    assert '<h3 class="h1">על המהדורה</h3>' in html_ch
    assert '<h4 class="h3">הערה</h4>' in html_ch
    assert '<h3 class="h1">כותרת ראשית</h3>' in html_ch
    assert '<h4 class="h2">כותרת משנה</h4>' in html_ch
    assert '<h5 class="h4">תת פרט</h5>' in html_ch

    resp_art = client.get(f"/article/{article.slug}/", secure=True)
    assert resp_art.status_code == 200
    html_art = resp_art.content.decode("utf-8")
    _assert_valid_heading_hierarchy(_extract_article_heading_levels(html_art))
    assert '<h2 class="h1">חלק א</h2>' in html_art
    assert '<h3 class="h2">סעיף א</h3>' in html_art
    assert "<h4>ביאור</h4>" in html_art


def test_article_index_normalizes_final_letters_and_uses_44px_mobile_pills():
    idx_html = (BASE_DIR / "articles/templates/articles/article_index.html").read_text(encoding="utf-8")

    assert "const finalLettersMap = { 'ך': 'כ', 'ם': 'מ', 'ן': 'נ', 'ף': 'פ', 'ץ': 'צ' };" in idx_html
    assert ".replace(/[ךםןףץ]/g, ch => finalLettersMap[ch] || ch)" in idx_html
    assert "min-width: 34px;" in idx_html
    assert "height: 34px;" in idx_html
    assert "@media (max-width: 768px)" in idx_html
    assert "min-width: 44px;" in idx_html
    assert "height: 44px;" in idx_html


@pytest.mark.django_db
def test_parasha_banner_links_both_parashot_on_double_parasha_week():
    client = Client(HTTP_HOST="leblibrary.co.il")

    with mock.patch.object(
        views_mod,
        "get_jewish_calendar_info",
        return_value={"parasha": "פרשת ויקהל-פקודי", "haftarah": "", "holidays": [], "hebrew_date": ""},
    ):
        resp = client.get("/parasha/", secure=True)
        assert resp.status_code == 200
        html = resp.content.decode("utf-8")
        soup = BeautifulSoup(html, "html.parser")
        banner = soup.select_one(".current-week-banner")
        assert banner is not None
        banner_hrefs = [a.get("href") for a in banner.find_all("a")]
        assert "/parasha/ויקהל/#parasha-articles" in banner_hrefs
        assert "/parasha/פקודי/#parasha-articles" in banner_hrefs
        assert len(banner_hrefs) == 2

        highlighted_cells = soup.select("a.parasha-link.current-week")
        assert len(highlighted_cells) == 2

    with mock.patch.object(
        views_mod,
        "get_jewish_calendar_info",
        return_value={"parasha": "פרשת ויחי", "haftarah": "", "holidays": [], "hebrew_date": ""},
    ):
        resp_single = client.get("/parasha/", secure=True)
        assert resp_single.status_code == 200
        soup_single = BeautifulSoup(resp_single.content.decode("utf-8"), "html.parser")
        banner_single = soup_single.select_one(".current-week-banner")
        assert banner_single is not None
        banner_links_single = banner_single.find_all("a")
        assert len(banner_links_single) == 1
        assert banner_links_single[0].get("href") == "/parasha/ויחי/#parasha-articles"