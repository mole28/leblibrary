# -*- coding: utf-8 -*-
import json
import re
import pytest
from django.test import Client


@pytest.mark.django_db
def test_article_detail_renders_square_logo_og_twitter_and_valid_json_ld():
    from articles.models import Article

    art = Article.objects.create(
        title='ברכה על הים התיכון',
        slug='test-og-clean-logo',
        content='<p>תוכן המאמר ללא שינוי.</p>',
        is_published=True,
        seo_description='תיאור SEO מסונכרן ל-Schema.',
    )

    client = Client(HTTP_HOST="leblibrary.co.il")
    resp = client.get(f"/article/{art.slug}/", secure=True)
    assert resp.status_code == 200
    html = resp.content.decode("utf-8")

    logo_url = "https://leblibrary.co.il/static/images/icon-512x512.png"
    assert f'property="og:image" content="{logo_url}"' in html
    assert 'property="og:image:width" content="512"' in html
    assert 'property="og:image:height" content="512"' in html
    assert 'property="og:site_name" content="ספריית לייבוביץ"' in html
    assert 'property="og:locale" content="he_IL"' in html
    assert 'name="twitter:card" content="summary"' in html
    assert f'name="twitter:image" content="{logo_url}"' in html

    ld_blocks = re.findall(
        r'<script[^>]*type="application/ld\+json"[^>]*>(.*?)</script>',
        html,
        flags=re.DOTALL | re.IGNORECASE,
    )
    assert len(ld_blocks) >= 2
    graphs = []
    for raw_ld in ld_blocks:
        parsed = json.loads(raw_ld)
        graphs.extend(parsed.get("@graph", [parsed]))

    org = next(n for n in graphs if n.get("@id") == "https://leblibrary.co.il/#organization")
    assert org["logo"]["@type"] == "ImageObject"
    assert org["logo"]["url"] == logo_url

    scholar = next(n for n in graphs if n.get("@type") == "ScholarlyArticle")
    assert scholar["description"] == "תיאור SEO מסונכרן ל-Schema."
    assert scholar["image"]["@type"] == "ImageObject"
    assert scholar["image"]["url"] == logo_url
    assert scholar["image"]["width"] == 512
    assert scholar["image"]["height"] == 512
