import re
from pathlib import Path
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
        self.assertIn('dir="rtl"', html)
        self.assertIn("text-align: right", html)
        self.assertIn(".article-content p", html)
        self.assertIn("max-width: 100%", html)
        self.assertIn("אודות ספריית לייבוביץ", html)

    def test_about_page_is_not_stuck_on_stale_cache(self):
        url = self._about_url()
        r1 = self.client.get(url, HTTP_X_FORWARDED_PROTO="https", follow=True)
        r2 = self.client.get(url, HTTP_X_FORWARDED_PROTO="https", follow=True)
        self.assertEqual(r1.status_code, 200)
        self.assertEqual(r2.status_code, 200)
        self.assertIn("אודות ספריית לייבוביץ", r2.content.decode("utf-8"))
        self.assertIn("התוכן התורני והשימוש בבינה מלאכותית", r2.content.decode("utf-8"))


class SiteFixesRegressionTests(TestCase):
    def test_acronyms_ri_and_am_definitions(self):
        js = Path("articles/static/articles/js/acronyms.js").read_text(encoding="utf-8")
        self.assertIn("'ר\"י': 'רבי יצחק / רבי יוחנן / רבי יהודה / רבי יוסי'", js)
        self.assertIn(r"'עמ\'': 'עמוד'", js)
        self.assertIn("\"עמ'\": ['ו', 'ב', 'ל', 'מ', 'ה', 'וב', 'ומ', 'ול']", js)

    def test_live_reading_excludes_kav_after_daf_or_amud(self):
        js = Path("articles/static/articles/js/live-reading.js").read_text(encoding="utf-8")
        self.assertIn("KAV_PAGE_CTX_RE", js)
        self.assertIn("getPrecedingMeasureContext(node, start)", js)

        ctx_re = re.compile(r"(?:^|[^א-ת])(?:[והבלמשכ]{0,2}דף|עמוד|[והבלמשכ]{0,2}עמ['׳])\s*$")
        for should_skip in ("דף ", "במסכת שבת דף ", "בדף ", "מדף ", "עמ' ", "בעמ' ", "עמוד "):
            self.assertIsNotNone(ctx_re.search(should_skip), f"Expected skip for: {should_skip!r}")
        for should_match_measure in ("שיעור ", "בשיעור ", "מדד ", ""):
            self.assertIsNone(ctx_re.search(should_match_measure), f"Expected measure for: {should_match_measure!r}")

    def test_advanced_search_bavli_full_unit_labels(self):
        html = Path("articles/templates/articles/advanced_search.html").read_text(encoding="utf-8")
        self.assertIn("function getFullUnitLabels", html)
        self.assertIn("הצג עמוד מלא", html)
        self.assertIn("העתק עמוד מלא", html)
        self.assertIn("הצג דף מלא", html)
        self.assertIn("העתק דף מלא", html)
        self.assertIn("הצג פרק מלא", html)
        self.assertIn('id="chapterModalCopyBtn"', html)
        self.assertIn("${unitLabels.showBtn}", html)
