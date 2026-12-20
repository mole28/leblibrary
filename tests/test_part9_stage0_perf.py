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
    assert "Frank Ruhl Libre Fallback" in src
    assert 'id="chapter-{{ chapter.id }}"' in src
    assert "#chapter-625" in src
    assert "<!--" not in src


def test_hero_banner_webp_and_font_fallback_reduce_lcp_and_cls():
    banner_png = BASE_DIR / "articles/static/images/banner.png"
    banner_webp = BASE_DIR / "articles/static/images/banner.webp"
    assert banner_png.is_file()
    assert banner_webp.is_file()
    assert banner_webp.stat().st_size < banner_png.stat().st_size

    base_src = (BASE_DIR / "articles/templates/articles/base.html").read_text(encoding="utf-8")
    assert "rel=\"preload\" as=\"image\" href=\"{% static 'images/banner.webp' %}\"" in base_src
    assert 'fetchpriority="high"' in base_src
    assert "scrollbar-gutter: stable;" in base_src
    assert "font-family: 'Frank Ruhl Libre Fallback';" in base_src
    assert "size-adjust:" in base_src

    for rel_path in (
        "articles/templates/articles/base.html",
        "articles/templates/articles/advanced_search.html",
        "articles/templates/articles/aramaic_translator.html",
        "articles/templates/articles/contact.html",
    ):
        tpl_src = (BASE_DIR / rel_path).read_text(encoding="utf-8")
        assert "images/banner.webp" in tpl_src
        assert "url('{% static \"images/banner.png\" %}')" not in tpl_src


def test_ci_workflow_runs_migrate_before_offline_audits():
    ci_text = (BASE_DIR / ".github/workflows/ci.yml").read_text(encoding="utf-8")
    mig_pos = ci_text.index("python manage.py migrate --noinput")
    audit_pos = ci_text.index("python tests/audit/migrations.py")
    assert mig_pos < audit_pos