#!/usr/bin/env python3
"""Clean corrupted OCR/prompt-leak rows from Acronym DB table (idempotent)."""
import os
import sys

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "core.settings")
import django
django.setup()

from collections import Counter
from articles.models import Acronym

PROMPT_LEAK_MARKERS = (
    "Wait",
    "correction",
    "re-checking",
    "one more check",
    "Abbreviation",
    "distinct abbreviations",
    "DER HEBRÄISCHEN",
)


def classify_junk(short_val, meaning_val):
    s = (short_val or "").strip()
    m = (meaning_val or "").strip()
    if not s or not m:
        return "empty"
    if any(ch.isascii() and ch.isalpha() for ch in s):
        return "ascii_in_short"
    if any(marker in m for marker in PROMPT_LEAK_MARKERS):
        return "prompt_leak_in_meaning"
    if len(s) > 16 or s.startswith(("*", '"', "-", "•", ".", ",")):
        return "malformed_short"
    return None


def clean_acronyms(dry_run=False):
    bad_pks = []
    reasons = Counter()
    total_before = Acronym.objects.count()

    for pk, short_val, meaning_val in Acronym.objects.values_list("pk", "short", "meaning"):
        reason = classify_junk(short_val, meaning_val)
        if reason:
            bad_pks.append(pk)
            reasons[reason] += 1

    deleted = 0
    if bad_pks and not dry_run:
        deleted, _ = Acronym.objects.filter(pk__in=bad_pks).delete()

    total_after = Acronym.objects.count()
    return {
        "total_before": total_before,
        "junk_found": len(bad_pks),
        "deleted": deleted,
        "total_after": total_after,
        "reasons": dict(reasons),
    }


if __name__ == "__main__":
    dry = "--dry-run" in sys.argv
    res = clean_acronyms(dry_run=dry)
    mode = "DRY-RUN" if dry else "CLEANED"
    print(f"[{mode}] Acronym DB: before={res['total_before']} | junk={res['junk_found']} | deleted={res['deleted']} | after={res['total_after']} | reasons={res['reasons']}")
