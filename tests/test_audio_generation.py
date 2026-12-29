import io
import os
import time
from pathlib import Path
from unittest import mock

import pytest
from django.core.management import call_command
from django.db.models.signals import post_save

from articles import views as article_views
from articles.models import Article


def test_single_article_audio_post_save_receiver():
    matches = [
        ref for _, ref, *_ in post_save.receivers
        if getattr(ref(), "__name__", "") == "trigger_article_audio_pregeneration"
    ]
    assert len(matches) == 1


def test_cross_worker_file_lock_acquire_block_stale_and_release(tmp_path):
    lock_path = str(tmp_path / "article_999.mp3.lock")

    assert article_views._acquire_audio_file_lock(lock_path, stale_seconds=60) is True
    assert os.path.exists(lock_path)
    assert article_views._acquire_audio_file_lock(lock_path, stale_seconds=60) is False

    old_time = time.time() - 120
    os.utime(lock_path, (old_time, old_time))
    assert article_views._acquire_audio_file_lock(lock_path, stale_seconds=60) is True

    article_views._release_audio_file_lock(lock_path)
    assert not os.path.exists(lock_path)


def test_parallel_azure_tts_preserves_chunk_order(tmp_path):
    tmp_out = str(tmp_path / "ordered.mp3.tmp")
    chunks = ["chunk-0", "chunk-1", "chunk-2", "chunk-3"]

    def fake_open(req, timeout=30):
        body = req.data.decode("utf-8")
        for idx in range(len(chunks)):
            token = f"chunk-{idx}"
            if token in body:
                time.sleep((len(chunks) - idx) * 0.02)
                return io.BytesIO(f"[AUDIO:{idx}]".encode("ascii"))
        raise AssertionError("Unexpected chunk payload")

    with mock.patch.object(article_views, "_group_chunks_for_azure", side_effect=lambda c, max_chars=2400: list(c)):
        with mock.patch.object(article_views._IPV4_OPENER, "open", side_effect=fake_open):
            article_views._generate_audio_via_azure(chunks, tmp_out, "dummy-key", "westeurope")

    assert Path(tmp_out).read_bytes() == b"[AUDIO:0][AUDIO:1][AUDIO:2][AUDIO:3]"


def test_spawn_writes_sha256_only_after_success(tmp_path):
    mp3_path = str(tmp_path / "article_501.mp3")
    hash_path = str(tmp_path / "article_501.sha256")
    job_key = "test_post_success_501"
    sample_text = "טקסט בדיקה להקראה"

    def fake_fail(text, fp):
        raise RuntimeError("Simulated TTS failure")

    with mock.patch.object(article_views, "generate_audio_sync", side_effect=fake_fail):
        started = article_views._spawn_audio_generation_job(
            job_key, mp3_path, lambda: sample_text, force=True, hash_path=hash_path
        )
        assert started is True
        for _ in range(50):
            if job_key not in article_views._AUDIO_JOBS_IN_PROGRESS:
                break
            time.sleep(0.02)

    assert not os.path.exists(hash_path)
    assert not os.path.exists(f"{mp3_path}.lock")

    def fake_ok(text, fp):
        Path(fp).write_bytes(b"ID3" + b"\x00" * 2048)

    with mock.patch.object(article_views, "generate_audio_sync", side_effect=fake_ok):
        started = article_views._spawn_audio_generation_job(
            job_key, mp3_path, lambda: sample_text, force=True, hash_path=hash_path
        )
        assert started is True
        for _ in range(50):
            if job_key not in article_views._AUDIO_JOBS_IN_PROGRESS:
                break
            time.sleep(0.02)

    assert os.path.exists(mp3_path)
    assert article_views._read_audio_hash(hash_path) == article_views._audio_text_hash(sample_text)
    assert not os.path.exists(f"{mp3_path}.lock")


@pytest.mark.django_db
def test_background_audio_skips_unchanged_and_regenerates_on_edit(settings, tmp_path):
    settings.MEDIA_ROOT = str(tmp_path)
    art = Article.objects.create(
        title="מאמר בדיקת שמע",
        slug="test-audio-hash-check",
        content="<p>תוכן ראשוני לבדיקה</p>",
        is_published=True,
    )
    audio_dir = tmp_path / "audio"
    audio_dir.mkdir(parents=True, exist_ok=True)
    mp3_path = audio_dir / f"article_{art.id}.mp3"
    hash_path = audio_dir / f"article_{art.id}.sha256"

    initial_text = article_views._collect_article_audio_text(art)
    mp3_path.write_bytes(b"ID3" + b"\x00" * 2048)
    hash_path.write_text(article_views._audio_text_hash(initial_text), encoding="utf-8")

    with mock.patch.object(article_views, "_spawn_audio_generation_job") as mock_spawn:
        article_views.generate_article_audio_background(art.id, force=False)
        mock_spawn.assert_not_called()

        art.content = "<p>תוכן מעודכן לאחר עריכה קלה</p>"
        art.save(update_fields=["content"])
        article_views.generate_article_audio_background(art.id, force=False)
        mock_spawn.assert_called_once()


@pytest.mark.django_db
def test_generate_article_audio_command_missing_if_changed_and_lock(settings, tmp_path):
    settings.MEDIA_ROOT = str(tmp_path)
    art = Article.objects.create(
        title="מאמר בדיקת פקודת ניהול",
        slug="test-audio-mgmt-cmd",
        content="<p>פסקה ראשונה</p>",
        is_published=True,
    )
    calls = []

    def fake_sync(text, fp):
        calls.append(text)
        Path(fp).write_bytes(b"ID3" + b"\x00" * 2048)

    with mock.patch("articles.management.commands.generate_article_audio.generate_audio_sync", side_effect=fake_sync):
        call_command("generate_article_audio", article_id=art.id)
        assert len(calls) == 1

        call_command("generate_article_audio", article_id=art.id, if_changed=True)
        assert len(calls) == 1

        art.content = "<p>פסקה ראשונה עם תוספת חדשה</p>"
        art.save(update_fields=["content"])
        call_command("generate_article_audio", article_id=art.id, if_changed=True)
        assert len(calls) == 2

        lock_file = tmp_path / "audio" / f"article_{art.id}.mp3.lock"
        lock_file.write_text("1234:5678", encoding="utf-8")
        try:
            call_command("generate_article_audio", article_id=art.id, force=True)
            assert len(calls) == 2
        finally:
            lock_file.unlink(missing_ok=True)


def test_frontend_templates_support_202_429_backoff_and_progress():
    for rel in (
        "articles/templates/articles/article_detail.html",
        "articles/templates/articles/book_detail.html",
    ):
        html = Path(rel).read_text(encoding="utf-8")
        assert "response.status === 202" in html
        assert "response.status === 429" in html
        assert "fetchAudioWithPolling" in html
        assert "מכין אודיו ארוך..." in html
