import logging
from pathlib import Path

from django.apps import AppConfig
from django.conf import settings
from django.db import transaction
from django.db.backends.signals import connection_created
from django.db.models.signals import post_delete, post_save

logger = logging.getLogger(__name__)


def _configure_sqlite_connection(sender, connection, **kwargs):
    if connection.vendor != 'sqlite':
        return
    db_name = str(connection.settings_dict.get('NAME', ''))
    is_memory = not db_name or db_name == ':memory:' or 'mode=memory' in db_name
    with connection.cursor() as cursor:
        cursor.execute('PRAGMA busy_timeout = 20000;')
        cursor.execute('PRAGMA foreign_keys = ON;')
        cursor.execute('PRAGMA temp_store = MEMORY;')
        cursor.execute('PRAGMA cache_size = -16000;')
        if not is_memory:
            cursor.execute('PRAGMA journal_mode = WAL;')
            cursor.execute('PRAGMA synchronous = NORMAL;')


def _sync_article_og_on_disk(article_id, title, parasha, is_published):
    try:
        media_root = getattr(settings, 'MEDIA_ROOT', '')
        if not media_root:
            return
        from articles.og_generator import ensure_article_og_image
        og_dir = Path(media_root) / 'og'
        ensure_article_og_image(
            og_dir=og_dir,
            article_id=article_id,
            title=title,
            parasha_field=parasha,
            is_published=bool(is_published),
            force=False,
        )
    except Exception:
        logger.exception("Failed to sync static OG card for Article %s", article_id)


def _cleanup_article_og_on_disk(article_id):
    try:
        media_root = getattr(settings, 'MEDIA_ROOT', '')
        if not media_root:
            return
        from articles.og_generator import cleanup_article_og_files
        cleanup_article_og_files(Path(media_root) / 'og', article_id, keep_filename=None)
    except Exception:
        logger.exception("Failed to clean up static OG card for deleted Article %s", article_id)


def _on_article_post_save(sender, instance, **kwargs):
    aid = instance.pk
    title = instance.title
    parasha = instance.parasha
    is_pub = bool(instance.is_published)
    transaction.on_commit(lambda: _sync_article_og_on_disk(aid, title, parasha, is_pub))


def _on_article_post_delete(sender, instance, **kwargs):
    aid = instance.pk
    if aid:
        transaction.on_commit(lambda: _cleanup_article_og_on_disk(aid))


class ArticlesConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'articles'

    def ready(self):
        connection_created.connect(
            _configure_sqlite_connection,
            dispatch_uid='leblibrary_sqlite_pragmas',
        )
        from articles.models import Article
        post_save.connect(
            _on_article_post_save,
            sender=Article,
            dispatch_uid='leblibrary_article_og_post_save',
        )
        post_delete.connect(
            _on_article_post_delete,
            sender=Article,
            dispatch_uid='leblibrary_article_og_post_delete',
        )
