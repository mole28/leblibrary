# -*- coding: utf-8 -*-
import re
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand
from PIL import Image

from articles.models import Article
from articles.og_generator import (
    OG_HEIGHT,
    OG_WIDTH,
    cleanup_article_og_files,
    ensure_article_og_image,
    has_raqm,
    render_article_og_image,
    save_png_atomic,
)


def _challenge_score(article):
    t = article.title or ""
    score = len(t)
    if '"' in t or "״" in t or "'" in t or "׳" in t:
        score += 30
    if "-" in t or "—" in t or "–" in t:
        score += 20
    if re.search(r"[0-9A-Za-z]", t):
        score += 35
    if any(k in t for k in ("מעשר שני", 'א"י', "שהחיינו", "חכם הרזים")):
        score += 50
    return score


def _build_contact_sheet(image_paths, out_path):
    if not image_paths:
        return
    cols = 2
    thumb_w, thumb_h = 600, 315
    pad = 16
    rows = (len(image_paths) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * thumb_w + (cols + 1) * pad, rows * thumb_h + (rows + 1) * pad), (18, 22, 30))
    for idx, path in enumerate(image_paths):
        r, c = divmod(idx, cols)
        x = pad + c * (thumb_w + pad)
        y = pad + r * (thumb_h + pad)
        with Image.open(path) as im:
            thumb = im.convert("RGB").resize((thumb_w, thumb_h), Image.Resampling.LANCZOS)
        sheet.paste(thumb, (x, y))
    save_png_atomic(sheet, out_path)


class Command(BaseCommand):
    help = "Generate static versioned 1200x630 Open Graph PNG cards for published articles."

    def add_arguments(self, parser):
        parser.add_argument(
            "--preview",
            action="store_true",
            help="Phase-A safe preview: render 10 challenging real articles + 3 synthetic edge cases into og_preview/.",
        )
        parser.add_argument("--output-dir", type=str, default="", help="Optional custom output directory.")
        parser.add_argument("--force", action="store_true", help="Force re-rendering existing files.")

    def handle(self, *args, **options):
        raqm_ok = has_raqm()
        self.stdout.write(
            f"Pillow libraqm RTL engine: {'ENABLED' if raqm_ok else 'DISABLED (fallback mode — verify on Ubuntu too!)'}"
        )

        if options["preview"]:
            out_dir = Path(options["output_dir"]) if options["output_dir"] else (Path(settings.BASE_DIR) / "og_preview")
            out_dir.mkdir(parents=True, exist_ok=True)

            published = list(Article.objects.filter(is_published=True))
            selected = sorted(published, key=_challenge_score, reverse=True)[:10]

            rendered_paths = []
            for idx, art in enumerate(selected, start=1):
                img = render_article_og_image(title=art.title, parasha_field=art.parasha)
                out_path = out_dir / f"{idx:02d}_article_{art.id}.png"
                save_png_atomic(img, out_path)
                rendered_paths.append(out_path)
                self.stdout.write(f"  [REAL {idx:02d}] id={art.id} -> {out_path.name} | {art.title}")

            synthetic = [
                ("edge_01_empty_title.png", "", ""),
                (
                    "edge_02_ultra_long_title.png",
                    'מאמר עיון ארוך במיוחד לבדיקת גלישת שורות והקטנת גופן אוטומטית על שנת מעשר שני התשפ"ז ודיני תרומות ומעשרות בזמן הזה — חלק א׳ וב׳',
                    ",ראה,",
                ),
                (
                    "edge_03_mixed_he_en_nums.png",
                    "שילוב עברית, מספרים 600,000 ותאריך 2026 עם מונחי SEO ו-HTML במאמר אחד",
                    ",בראשית,",
                ),
            ]
            for fname, title, parasha in synthetic:
                img = render_article_og_image(title=title, parasha_field=parasha)
                out_path = out_dir / fname
                save_png_atomic(img, out_path)
                rendered_paths.append(out_path)
                self.stdout.write(f"  [EDGE] -> {out_path.name}")

            sheet_path = out_dir / "00_CONTACT_SHEET.png"
            _build_contact_sheet(rendered_paths, sheet_path)
            self.stdout.write(self.style.SUCCESS(
                f"Preview complete ({len(rendered_paths)} cards, {OG_WIDTH}x{OG_HEIGHT}).\n"
                f"Contact sheet: {sheet_path}"
            ))
            return

        og_dir = Path(options["output_dir"]) if options["output_dir"] else (Path(settings.MEDIA_ROOT) / "og")
        og_dir.mkdir(parents=True, exist_ok=True)
        force = bool(options["force"])

        generated = 0
        cleaned = 0
        published_ids = set()

        for art in Article.objects.all().iterator():
            if art.is_published:
                published_ids.add(art.id)
                ensure_article_og_image(
                    og_dir=og_dir,
                    article_id=art.id,
                    title=art.title,
                    parasha_field=art.parasha,
                    is_published=True,
                    force=force,
                )
                generated += 1
            else:
                cleaned += cleanup_article_og_files(og_dir, art.id, keep_filename=None)

        for path in og_dir.glob("article_*_*.png"):
            parts = path.stem.split("_")
            if len(parts) >= 3 and parts[1].isdigit() and int(parts[1]) not in published_ids:
                path.unlink(missing_ok=True)
                cleaned += 1

        self.stdout.write(self.style.SUCCESS(
            f"OG sync complete: {generated} published cards ready in {og_dir}, {cleaned} stale/draft files removed."
        ))
