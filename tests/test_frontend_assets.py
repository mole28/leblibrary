from pathlib import Path
from bs4 import BeautifulSoup
from articles.models import normalize_article_footnotes_html


def test_no_unused_recaptcha_in_templates_or_static():
    for rel in (
        "articles/templates/articles/base.html",
        "articles/static/articles/js/ui-core.js",
    ):
        content = Path(rel).read_text(encoding="utf-8").lower()
        assert "recaptcha/api.js" not in content
        assert "grecaptcha-badge" not in content


def test_book_detail_dedup_avoids_forced_reflow_and_mobile_zen_spacing():
    bd = Path("articles/templates/articles/book_detail.html").read_text(encoding="utf-8")
    assert "firstEl.innerText" not in bd
    assert "bottom: 188px;" in bd
    assert 'style="color: #a67c52; border-color: #a67c52;"' not in bd


def test_footnotes_js_uses_event_delegation():
    fn_js = Path("articles/static/articles/js/footnotes.js").read_text(encoding="utf-8")
    assert "document.querySelectorAll('a[href^="#"]')" not in fn_js
    assert "closest('a[href^="#"]')" in fn_js


def test_unpaired_footnote_backrefs_get_accessible_name():
    html = '<ol><li id="_ftn1"><span>הערה</span> <a href="#_ftnref1"></a></li></ol>'
    out = normalize_article_footnotes_html(html)
    soup = BeautifulSoup(out, "html.parser")
    a = soup.find("a", href="#_ftnref1")
    assert a is not None
    assert a.get("aria-label") == "חזרה להפניה 1 בטקסט"


def test_accessibility_menu_uses_native_buttons_not_li_role_button():
    modals = Path("articles/templates/articles/includes/modals.html").read_text(encoding="utf-8")
    ui_core = Path("articles/static/articles/js/ui-core.js").read_text(encoding="utf-8")
    assert 'class="acc-menu-trigger"' in modals
    assert "li.setAttribute('role', 'button')" not in ui_core
