from pathlib import Path


def test_no_unused_recaptcha_in_templates_or_static():
    for rel in (
        "articles/templates/articles/base.html",
        "articles/static/articles/js/ui-core.js",
    ):
        content = Path(rel).read_text(encoding="utf-8").lower()
        assert "recaptcha/api.js" not in content
        assert "grecaptcha-badge" not in content
