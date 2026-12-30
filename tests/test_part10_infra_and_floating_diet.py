import codecs
from pathlib import Path

import pytest
from django.test import Client

BASE_DIR = Path(__file__).resolve().parent.parent


def test_requirements_txt_is_clean_utf8_and_pinned_to_django_52():
    req_path = BASE_DIR / "requirements.txt"
    raw = req_path.read_bytes()
    assert not raw.startswith(codecs.BOM_UTF8), "requirements.txt must not contain UTF-8 BOM"

    lines = [line.strip() for line in raw.decode("utf-8").splitlines() if line.strip() and not line.strip().startswith("#")]
    assert all("==" in line for line in lines), f"All requirements must be strictly pinned with ==: {lines}"
    assert "Django==5.2.20" in lines
    assert "Pillow==13.0.0" in lines
    for unused in ("openai", "sentence-transformers", "django-ratelimit"):
        assert not any(line.lower().startswith(unused) for line in lines), f"Unused package still listed: {unused}"


def test_ci_workflow_matches_django_52_lts():
    ci_text = (BASE_DIR / ".github/workflows/ci.yml").read_text(encoding="utf-8")
    assert "RemovedInDjango51Warning" not in ci_text
    assert "RemovedInDjango61Warning" in ci_text
    assert "python manage.py check --deploy" in ci_text
    assert "python tests/audit/security.py --offline" in ci_text
    assert "python tests/audit/performance.py --offline" in ci_text
    assert "python tests/audit/seo_accessibility.py --offline" in ci_text


def test_floating_ai_consolidated_and_a11y_button_refined():
    modals_html = (BASE_DIR / "articles/templates/articles/includes/modals.html").read_text(encoding="utf-8")
    base_html = (BASE_DIR / "articles/templates/articles/base.html").read_text(encoding="utf-8")
    ui_js = (BASE_DIR / "articles/static/articles/js/ui-core.js").read_text(encoding="utf-8")

    assert 'id="aiHubBtn"' in modals_html
    assert 'id="aiAssistantModal"' in modals_html
    assert 'id="aiQaTabBtn"' in modals_html
    assert 'id="aiNavTabBtn"' in modals_html
    assert 'id="globalQAChatBox"' in modals_html
    assert 'id="globalNavChatBox"' in modals_html
    assert 'id="globalQAInput"' in modals_html
    assert 'id="globalNavInput"' in modals_html
    assert "global-ai-side-btn" not in modals_html
    assert "draggableQaPill" not in modals_html
    assert "qa-floating-pill" not in modals_html

    assert "#d927c8" not in base_html
    assert "width: 80px; height: 70px;" not in base_html
    assert ".acc-toggle-btn { position: fixed; left: 0; top: 18%; width: 46px; height: 46px;" in base_html
    assert ".ai-hub-btn { position: fixed; bottom: 24px; left: 24px;" in base_html
    assert ".ai-hub-btn, .site-footer" in base_html

    assert "sendQAMessage" in ui_js
    assert "sendGlobalNavMessage" in ui_js
    assert "draggableQaPill" not in ui_js
    assert "touchstart" not in ui_js

    for rel in ("articles/templates/articles/book_detail.html", "articles/templates/articles/article_detail.html"):
        tpl = (BASE_DIR / rel).read_text(encoding="utf-8")
        assert "body.zen-mode .ai-hub-btn," in tpl
        assert "global-ai-side-btn" not in tpl
        assert "qa-floating-pill" not in tpl


@pytest.mark.django_db
def test_rendered_home_page_has_single_ai_hub_and_refined_floating_controls():
    client = Client(HTTP_HOST="leblibrary.co.il")
    resp = client.get("/", secure=True)
    assert resp.status_code == 200
    html = resp.content.decode("utf-8")

    assert 'id="aiHubBtn"' in html
    assert 'id="aiAssistantModal"' in html
    assert 'id="acc-floating-toggle"' in html
    assert 'id="draggableQaPill"' not in html
    assert "global-ai-side-btn" not in html


def test_split_safe_markdown_stream_reassembles_split_links_and_blocks_xss():
    from articles.ai_engine import _sanitize_ai_chunk, _split_safe_markdown_stream

    chunks = [
        "בספריית לייבוביץ:\n- מידות אורך: [מחשבון ",
        "מידות אורך]",
        "(/calcu",
        "lator/)\n- מידות נפח: [מחשבון מידות נפח](/volume-",
        "calculator/)\n- מידות משקל: [",
        "מחשבון מידות משקל](/weight-calculator/)\n",
        "בדיקה [רע](java",
        "script:alert(1)) וגם [חוץ](//evil.example/x)",
    ]
    pending = ""
    out = []
    for c in chunks:
        pending += c
        ready, pending = _split_safe_markdown_stream(pending)
        if ready:
            out.append(_sanitize_ai_chunk(ready, "#2575fc", "_self"))
    if pending:
        out.append(_sanitize_ai_chunk(pending, "#2575fc", "_self"))
    rendered = "".join(out)

    assert '<a href="/calculator/" target="_self"' in rendered
    assert '<a href="/volume-calculator/" target="_self"' in rendered
    assert '<a href="/weight-calculator/" target="_self"' in rendered
    assert "](/calculator/)" not in rendered
    assert "](/volume-calculator/)" not in rendered
    assert "](/weight-calculator/)" not in rendered
    assert "javascript:" not in rendered
    assert "//evil.example" not in rendered


@pytest.mark.django_db
def test_ai_nav_stream_renders_split_calculator_markdown_links_as_clickable_anchors(monkeypatch):
    import io
    import json
    from django.core.cache import cache
    from articles import ai_engine

    cache.clear()
    monkeypatch.setenv("GEMINI_API_KEY", "test-dummy-key")

    sse_parts = [
        "בספריית לייבוביץ עומדים לרשותך מחשבונים:\n- מידות אורך: [מחשבון ",
        "מידות אורך](/calculator/)\n- מידות נפח: [מחשבון מידות ",
        "נפח](/volume-calculator/)\n- מידות משקל: [מחשבון מידות משקל](",
        "/weight-calculator/)\nבחר במחשבון המתאים.",
    ]
    sse_payload = "".join(
        "data: " + json.dumps({"candidates": [{"content": {"parts": [{"text": part}]}}]}, ensure_ascii=False) + "\n\n"
        for part in sse_parts
    ).encode("utf-8")

    class _FakeSSEResponse(io.BytesIO):
        def close(self):
            super().close()

    monkeypatch.setattr(ai_engine._IPV4_OPENER, "open", lambda req, timeout=25: _FakeSSEResponse(sse_payload))

    client = Client(HTTP_HOST="leblibrary.co.il")
    resp = client.post(
        "/api/ai-chat/",
        data=json.dumps({"question": "לחשב מידות", "mode": "nav"}),
        content_type="application/json",
        secure=True,
    )
    assert resp.status_code == 200
    body = b"".join(resp.streaming_content).decode("utf-8")

    assert '<a href="/calculator/" target="_self"' in body
    assert '<a href="/volume-calculator/" target="_self"' in body
    assert '<a href="/weight-calculator/" target="_self"' in body
    assert "](/calculator/)" not in body
    assert "](/volume-calculator/)" not in body
    assert "](/weight-calculator/)" not in body


@pytest.mark.django_db
def test_article_seo_metadata_overrides_head_without_changing_visible_heading_or_content():
    from articles.models import Article

    art = Article.objects.create(
        title='לקראת שנת מעשר שני - התשפ"ז',
        slug='test-seo-maaser-5787',
        content='<p>גוף המאמר המקורי ללא שינוי.</p>',
        is_published=True,
        seo_title='שנת מעשר תשפ״ז: מעשר שני או מעשר עני?',
        seo_description='שנת התשפ״ז היא השנה החמישית לשמיטה ושנת מעשר שני. מה מפרישים בפועל, דיני הפדיון וההשלכות ההלכתיות — מאת הרב משה לייבוביץ.',
    )

    client = Client(HTTP_HOST="leblibrary.co.il")
    resp = client.get(f"/article/{art.slug}/", secure=True)
    assert resp.status_code == 200
    html = resp.content.decode("utf-8")

    assert '<title>שנת מעשר תשפ״ז: מעשר שני או מעשר עני? | ספריית לייבוביץ</title>' in html
    assert 'content="שנת התשפ״ז היא השנה החמישית לשמיטה ושנת מעשר שני. מה מפרישים בפועל, דיני הפדיון וההשלכות ההלכתיות — מאת הרב משה לייבוביץ."' in html
    assert 'גוף המאמר המקורי ללא שינוי.' in html
    assert 'לקראת שנת מעשר שני - התשפ&quot;ז' in html or 'לקראת שנת מעשר שני - התשפ"ז' in html


@pytest.mark.django_db
def test_article_without_seo_overrides_keeps_default_title_and_description():
    from articles.models import Article

    art = Article.objects.create(
        title='מאמר בדיקה רגיל',
        slug='test-seo-default-article',
        content='<p>תוכן לבדיקת ברירת מחדל של תיאור מטא.</p>',
        is_published=True,
    )

    client = Client(HTTP_HOST="leblibrary.co.il")
    resp = client.get(f"/article/{art.slug}/", secure=True)
    assert resp.status_code == 200
    html = resp.content.decode("utf-8")

    assert '<title>מאמר בדיקה רגיל | ספריית לייבוביץ</title>' in html
    assert 'מאת הרב משה לייבוביץ בספריית לייבוביץ.' in html


@pytest.mark.django_db
def test_aramaic_translator_has_optimized_search_title_and_keeps_meta_description():
    client = Client(HTTP_HOST="leblibrary.co.il")
    resp = client.get("/aramaic-translator/", secure=True)
    assert resp.status_code == 200
    html = resp.content.decode("utf-8")

    assert '<title>תרגום ארמית לעברית — מילון לתלמוד ולזוהר | ספריית לייבוביץ</title>' in html
    assert 'property="og:title" content="תרגום ארמית לעברית — מילון לתלמוד ולזוהר | ספריית לייבוביץ"' in html
    assert 'מתרגם ומילון ארמי-עברי דו-כיווני לתלמוד הבבלי' in html
