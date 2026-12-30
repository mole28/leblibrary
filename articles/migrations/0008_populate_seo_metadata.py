# -*- coding: utf-8 -*-
from django.db import migrations

SEO_UPDATES = {
    'לקראת-שנת-מעשר-שני-התשפז': {
        'seo_title': 'שנת מעשר תשפ״ז: מעשר שני או מעשר עני?',
        'seo_description': (
            'שנת התשפ״ז היא השנה החמישית לשמיטה ושנת מעשר שני. '
            'מה מפרישים בפועל, דיני הפדיון וההשלכות ההלכתיות — מאת הרב משה לייבוביץ.'
        ),
    },
    'ברכת-שהחיינו-בעלייה-לארץ-ישראל': {
        'seo_title': '',
        'seo_description': (
            'האם מברכים שהחיינו בעלייה לארץ ישראל? דיון הלכתי בברכת שהחיינו '
            'על העלייה ועל הישיבה בארץ, עם מקורות ומסקנה למעשה — מאת הרב משה לייבוביץ.'
        ),
    },
    'ברכת-חכם-הרזים': {
        'seo_title': 'ברכת חכם הרזים — מתי מברכים ועל כמה אנשים',
        'seo_description': (
            'ברכת חכם הרזים על ראיית שישים ריבוא מישראל: מקור הברכה בתלמוד, '
            'התנאים לברכתה כיום ומחלוקות הפוסקים — מאת הרב משה לייבוביץ.'
        ),
    },
}


def populate_initial_seo_metadata(apps, schema_editor):
    Article = apps.get_model('articles', 'Article')
    for slug, fields in SEO_UPDATES.items():
        art = Article.objects.filter(slug=slug).first()
        if not art:
            continue
        changed = False
        if fields['seo_title'] and not (art.seo_title or '').strip():
            art.seo_title = fields['seo_title']
            changed = True
        if fields['seo_description'] and not (art.seo_description or '').strip():
            art.seo_description = fields['seo_description']
            changed = True
        if changed:
            art.save(update_fields=['seo_title', 'seo_description'])


class Migration(migrations.Migration):

    dependencies = [
        ('articles', '0007_article_seo_metadata'),
    ]

    operations = [
        migrations.RunPython(populate_initial_seo_metadata, migrations.RunPython.noop),
    ]