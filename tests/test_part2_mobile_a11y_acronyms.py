import re
from pathlib import Path

import pytest
from django.test import Client

BASE_DIR = Path(__file__).resolve().parent.parent


def test_base_html_mobile_floating_layout_and_acronym_touch_support():
    base_html = (BASE_DIR / "articles/templates/articles/base.html").read_text(encoding="utf-8")

    assert ".lux-acronym.is-open::after" in base_html
    assert ".lux-acronym:focus-visible::after" in base_html
    assert ".lux-acronym.is-open::before" in base_html
    assert ".lux-acronym:focus-visible::before" in base_html
    assert "body.dark-mode .lux-acronym {" in base_html
    assert "max-width: min(260px, 82vw);" in base_html

    assert ".global-ai-side-btn { width: 44px !important; height: 44px !important; top: auto; bottom: 76px; left: 12px;" in base_html
    assert ".qa-floating-pill { left: 12px; right: auto; top: auto; bottom: 132px; padding: 4px; border-radius: 50%; width: 44px; height: 44px;" in base_html
    assert ".acc-toggle-btn { width: 44px; height: 44px; top: 14%; opacity: 0.88; }" in base_html
    assert ".scroll-top-btn { bottom: 20px; left: 12px; right: auto; width: 44px; height: 44px;" in base_html

    m = re.search(r"\.lux-acronym\s*\{([^}]+)\}", base_html)
    assert m is not None
    assert "text-decoration: none !important;" in m.group(1)


def test_acronyms_js_supports_tap_without_tab_fatigue_or_console_logs():
    acr_js = (BASE_DIR / "articles/static/articles/js/acronyms.js").read_text(encoding="utf-8")

    assert "console.log(" not in acr_js
    assert "span.setAttribute('tabindex'" not in acr_js
    assert "span.setAttribute('aria-label'" not in acr_js
    assert "toggleAcronymTooltip(" in acr_js
    assert "closeAllAcronyms(" in acr_js
    assert "e.key === 'Escape'" in acr_js
    assert "'ר\"י': 'רבי יצחק / רבי יוחנן / רבי יהודה / רבי יוסי'" in acr_js


def test_ui_core_js_prevents_double_toggle_and_adds_qa_pill_keyboard_access():
    ui_js = (BASE_DIR / "articles/static/articles/js/ui-core.js").read_text(encoding="utf-8")

    assert "console.log(" not in ui_js
    assert "if (toggle.tagName !== 'BUTTON')" in ui_js
    assert "if (el.tagName !== 'BUTTON')" in ui_js
    assert "bootstrap.Modal.getOrCreateInstance(document.getElementById('aiQAModal'))" in ui_js
    assert "dragEl.addEventListener('keydown'" in ui_js
    assert "'nav_search': 'חיפוש תורני'" in ui_js


@pytest.mark.django_db
def test_rendered_home_page_serves_part2_mobile_and_acronym_styles():
    client = Client(HTTP_HOST="leblibrary.co.il")
    resp = client.get("/", secure=True)
    assert resp.status_code == 200
    html = resp.content.decode("utf-8")

    assert ".lux-acronym.is-open::after" in html
    assert "bottom: 132px;" in html
    assert "articles/js/acronyms.js" in html
    assert "articles/js/ui-core.js" in html
