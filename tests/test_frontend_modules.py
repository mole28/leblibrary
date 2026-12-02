from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def test_scripts_html_loads_extracted_es_modules():
    scripts_html = (BASE_DIR / "articles/templates/articles/includes/scripts.html").read_text(encoding="utf-8")
    base_html = (BASE_DIR / "articles/templates/articles/base.html").read_text(encoding="utf-8")

    assert len(scripts_html.splitlines()) <= 15
    assert "articles/css/live-reading.css" in base_html
    assert (BASE_DIR / "articles/static/articles/css/live-reading.css").is_file()

    expected_modules = (
        "articles/js/ui-core.js",
        "articles/js/footnotes.js",
        "articles/js/acronyms.js",
        "articles/js/live-reading.js",
    )
    for mod in expected_modules:
        expected_tag = '<script type="module" src="{% static \'' + mod + '\' %}"></script>'
        assert expected_tag in scripts_html
        mod_path = BASE_DIR / "articles/static" / mod
        assert mod_path.is_file()
        assert "console.log(" not in mod_path.read_text(encoding="utf-8")
