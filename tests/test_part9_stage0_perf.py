from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def test_acronyms_js_defers_scanning_with_intersection_observer_and_idle_callback():
    src = (BASE_DIR / "articles/static/articles/js/acronyms.js").read_text(encoding="utf-8")

    assert "IntersectionObserver" in src
    assert "requestIdleCallback" in src
    assert ".chapter-section" in src
    assert "WeakSet" in src
    assert "console.log" not in src
    assert "contentAreas.forEach(area => walkTextNodes(area));" not in src
    assert "closeAllAcronyms" in src
    assert "toggleAcronymTooltip" in src


def test_book_detail_loads_styles_in_extra_head_and_scopes_content_visibility():
    src = (BASE_DIR / "articles/templates/articles/book_detail.html").read_text(encoding="utf-8")

    style_pos = src.index("<style>")
    style_end = src.index("</style>")
    content_pos = src.index("{% block content %}")
    toc_pos = src.index('id="toc-column"')

    assert style_pos < style_end < content_pos < toc_pos
    assert ".chapter-section:nth-child(n+3) { content-visibility: auto; contain-intrinsic-size: auto 900px; }" in src
    assert "@media print" in src
    assert "content-visibility: visible !important" in src
    assert 'fetchpriority="high"' in src
    assert 'decoding="async"' in src
    assert 'src="{{ book.cover_image.url }}" alt="{{ book.title|striptags }}" loading="lazy"' not in src
    assert 'id="chapter-{{ chapter.id }}"' in src
    assert "#chapter-625" in src
    assert "<!--" not in src