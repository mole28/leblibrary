from django.test import TestCase
from django.urls import NoReverseMatch, reverse


class AboutPageTests(TestCase):
    def _about_url(self):
        for name in ("articles:about", "about"):
            try:
                return reverse(name)
            except NoReverseMatch:
                continue
        return "/about/"

    def test_about_page_renders_rtl_and_justify_styles(self):
        url = self._about_url()
        response = self.client.get(url, HTTP_X_FORWARDED_PROTO="https", follow=True)
        self.assertEqual(response.status_code, 200)
        html = response.content.decode("utf-8")
        self.assertIn("dir=\"rtl\"", html)
        self.assertIn("text-align: justify", html)
        self.assertIn(".article-content p", html)
        self.assertIn("max-width: 100%", html)
        self.assertIn("עשרות מאמרים תורניים ועיוניים", html)

    def test_about_page_is_not_stuck_on_stale_cache(self):
        url = self._about_url()
        r1 = self.client.get(url, HTTP_X_FORWARDED_PROTO="https", follow=True)
        r2 = self.client.get(url, HTTP_X_FORWARDED_PROTO="https", follow=True)
        self.assertEqual(r1.status_code, 200)
        self.assertEqual(r2.status_code, 200)
        self.assertIn("עשרות מאמרים תורניים ועיוניים", r2.content.decode("utf-8"))
