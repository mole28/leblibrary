import os
import time
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from articles.models import Article
from articles.views import (
    _acquire_audio_file_lock,
    _audio_text_hash,
    _collect_article_audio_text,
    _read_audio_hash,
    _release_audio_file_lock,
    _write_audio_hash_atomic,
    generate_audio_sync,
)


class Command(BaseCommand):
    help = "Pre-generate article TTS audio outside Gunicorn workers using shared file locks and SHA-256 tracking"

    def add_arguments(self, parser):
        parser.add_argument("--article-id", type=int, help="Specific published article ID")
        parser.add_argument("--all-missing", action="store_true", help="Generate audio for published articles without a valid MP3")
        parser.add_argument("--if-changed", action="store_true", help="Regenerate audio for published articles whose TTS text hash changed")
        parser.add_argument("--force", action="store_true", help="Overwrite existing MP3 file even if hash matches")
        parser.add_argument("--lock-ttl", type=int, default=1200, help="Stale lock timeout in seconds")

    def handle(self, *args, **options):
        article_id = options["article_id"]
        all_missing = options["all_missing"]
        if_changed = options["if_changed"]
        force = options["force"]
        lock_ttl = options["lock_ttl"]

        if not article_id and not all_missing and not if_changed:
            raise CommandError("Pass --article-id <id>, --all-missing, or --if-changed")

        qs = Article.objects.filter(is_published=True).order_by("id")
        if article_id:
            qs = qs.filter(id=article_id)

        articles = list(qs)
        if not articles:
            raise CommandError("No matching published articles found")

        base_media = getattr(settings, "MEDIA_ROOT", os.path.join(settings.BASE_DIR, "media"))
        audio_dir = os.path.join(base_media, "audio")
        os.makedirs(audio_dir, exist_ok=True)

        for article in articles:
            file_path = os.path.join(audio_dir, f"article_{article.id}.mp3")
            hash_path = os.path.join(audio_dir, f"article_{article.id}.sha256")
            lock_path = f"{file_path}.lock"

            has_valid = os.path.exists(file_path) and os.path.getsize(file_path) >= 1024
            text = _collect_article_audio_text(article)
            if not text:
                self.stdout.write(self.style.WARNING(f"[EMPTY] article_{article.id} has no TTS text"))
                continue

            current_hash = _audio_text_hash(text)
            hash_matches = has_valid and (_read_audio_hash(hash_path) == current_hash)

            if not force:
                if has_valid and not if_changed:
                    self.stdout.write(f"[SKIP] article_{article.id}.mp3 already exists")
                    continue
                if hash_matches:
                    self.stdout.write(f"[SKIP] article_{article.id}.mp3 is up to date")
                    continue

            if not _acquire_audio_file_lock(lock_path, stale_seconds=lock_ttl):
                self.stdout.write(self.style.WARNING(f"[LOCKED] article_{article.id} is already generating"))
                continue

            t0 = time.monotonic()
            try:
                generate_audio_sync(text, file_path)
                if os.path.exists(file_path) and os.path.getsize(file_path) >= 1024:
                    _write_audio_hash_atomic(hash_path, current_hash)
                    elapsed = time.monotonic() - t0
                    size_mb = os.path.getsize(file_path) / (1024 * 1024)
                    self.stdout.write(self.style.SUCCESS(f"[OK] article_{article.id}.mp3 ({size_mb:.1f} MB) in {elapsed:.1f}s"))
                else:
                    self.stdout.write(self.style.ERROR(f"[FAIL] article_{article.id}.mp3 was not created"))
            finally:
                _release_audio_file_lock(lock_path)
