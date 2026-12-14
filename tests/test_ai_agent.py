import pytest
import json
import io
from unittest.mock import patch
from django.urls import reverse
from articles.models import Article

@pytest.mark.django_db
@patch('urllib.request.urlopen')  # מיירטים את שליחת ה-HTTP הישירה של הפונקציה
def test_ai_agent_returns_mocked_response(mock_urlopen, client, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-ci-mock-key")
    # 1. יוצרים מאמר דמה במסד הנתונים כדי שמנגנון ה-RAG ימצא חומרים
    Article.objects.create(
        title="מאמר בדיקה על הלכה ותלמוד",
        content="תוכן בדיקה עבור הסוכן החכם של הספרייה."
    )

    # 2. מדמים תשובת HTTP מוצלחת (קוד 200 עם JSON תקין שהמודל מחזיר)
    class MockHttpRespons:
        def read(self):
            # מבנה התשובה הגולמי שה-API של גוגל מחזיר בדרך כלל בבקשות HTTP
            response_payload = {
                "candidates": [{
                    "content": {
                        "parts": [{"text": "זוהי תשובה מזויפת מה-Mock לצורכי בדיקה. המודל עובד!"}]
                    }
                }]
            }
            return json.dumps(response_payload).encode('utf-8')
        
        def __enter__(self):
            return self
            
        def __exit__(self, exc_type, exc_val, exc_tb):
            pass

    mock_urlopen.return_value = MockHttpRespons()
    
    url = reverse('articles:ai_chat') 
    
    payload = json.dumps({
        'prompt': 'מה כתוב על הלכה ותלמוד?',
        'message': 'מה כתוב על הלכה ותלמוד?',
        'question': 'מה כתוב על הלכה ותלמוד?',
        'text': 'מה כתוב על הלכה ותלמוד?'
    })
    
    # הוספנו כאן secure=True
    response = client.post(url, data=payload, content_type='application/json', secure=True)
    
    assert response.status_code == 200
    
    if getattr(response, 'streaming', False):
        body = b''.join(response.streaming_content).decode('utf-8')
        assert len(body.strip()) > 0
    else:
        if 'application/json' in response.get('Content-Type', ''):
            response_data = response.json()
            assert "זוהי תשובה מזויפת" in response_data.get('answer', '')
        else:
            body = response.content.decode('utf-8')
            assert len(body.strip()) > 0