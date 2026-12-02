import json
import re

import pytest
from django.test import Client


@pytest.mark.django_db
@pytest.mark.parametrize(
    "url,expected_type",
    [
        ("/calculator/", "WebApplication"),
        ("/volume-calculator/", "WebApplication"),
        ("/weight-calculator/", "WebApplication"),
        ("/aramaic-translator/", "SoftwareApplication"),
    ],
)
def test_tool_pages_emit_valid_application_json_ld(url, expected_type):
    client = Client()
    resp = client.get(url, secure=True)
    assert resp.status_code == 200
    html = resp.content.decode("utf-8")
    blocks = re.findall(r'<script[^>]+type="application/ld\+json"[^>]*>(.*?)</script>', html, re.S)
    parsed = [json.loads(b) for b in blocks]
    matching = [obj for obj in parsed if isinstance(obj, dict) and obj.get("@type") == expected_type]
    assert len(matching) == 1
    assert matching[0]["url"].endswith(url)
    assert matching[0]["isAccessibleForFree"] is True
