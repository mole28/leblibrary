# LebLibrary

Web application and text-analysis backend for [leblibrary.co.il](https://leblibrary.co.il) — a digital library of halachic articles, books, and responsa built with Django.

![LebLibrary interface](docs/screenshot.png)

## Architecture & Components

- **Publishing & Reading (`articles/`):** Article, multi-chapter book, and Q&A models with reading progress, dark/zen modes, normalized footnotes, semantic parasha routing, and inline annotation for rabbinic acronyms and halachic measurements.
- **Multi-Corpus Search:** Full-text and pattern search across Tanakh, Mishnah, Tosefta, Babylonian and Jerusalem Talmud, Rambam, and Shulchan Aruch. Uses SQLite FTS5 and bigram pre-filtering with Hebrew *ktiv maleh/chaser* normalization, gematria, acronyms, and ELS queries.
- **Aramaic-Hebrew Lexicon:** Morphological analyzer and dictionary partitioned by Babylonian, Jerusalem, and Zohar dialects with affix stripping and corpus citations.
- **Editorial Graph (`ClusterEngine`):** Bidirectional links between articles, book chapters, responsa, and reference tools managed via `/connections-audit/`.
- **Audio Narration & AI Retrieval:** Hebrew TTS pipeline with custom rabbinic abbreviation expansion, parallel Azure Speech synthesis (Edge-TTS fallback), cross-worker file locks, SHA-256 content-change invalidation, and non-blocking HTTP 202 polling with progressive backoff. Optional semantic retrieval via ChromaDB and the Gemini API.

## Project Structure

```text
.
├── core/                  # Django settings, root URLs, WSGI/ASGI, sitemaps, llms.txt
├── articles/              # Models, views, search/aramaic engines, management commands, templates
├── tests/
│   ├── test_search.py           # Search engine parity and morphological regression tests
│   ├── test_regression.py       # Offline static, template, and security regression suite
│   ├── test_ai_agent.py         # Mocked AI agent tests
│   ├── test_audio_generation.py # Audio locking, parallel TTS ordering, hash invalidation, CLI tests
│   └── audit/                   # Standalone operational audits (security, performance, SEO, infra)
├── scripts/               # Data ingestion and maintenance utilities
├── data/                  # Static reference datasets (acronyms)
├── docs/                  # Static documentation assets
├── conftest.py            # Shared pytest fixtures
├── pytest.ini
└── manage.py
```

## Local Setup

Requires Python 3.9+ (CI runs on 3.12).

```bash
git clone https://github.com/mole28/leblibrary.git
cd leblibrary
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```

Environment variables (`.env`) are optional for local development and required only for production security settings, Sentry, Gemini API, or Azure Speech (`AZURE_SPEECH_KEY`, `AZURE_SPEECH_REGION`; falls back to Edge-TTS when unset).

## Audio Pre-Generation (CLI)

Long-form articles can be synthesized outside Gunicorn workers using the management command, which shares the same file locks and SHA-256 state as the web process:

```bash
python manage.py generate_article_audio --all-missing
python manage.py generate_article_audio --if-changed
python manage.py generate_article_audio --article-id <id> --force
```

## Testing & Verification

```bash
pytest -q
python manage.py check
python manage.py makemigrations --check --dry-run
python tests/test_regression.py --offline
```

Standalone audit suites under `tests/audit/` can be executed offline or against a staging/production instance:

```bash
python tests/audit/security.py --offline
python tests/audit/performance.py --offline
python tests/audit/seo_accessibility.py --offline
```

## Deployment

Production runs on Ubuntu Linux with Gunicorn, Nginx, SQLite (WAL mode + FTS5), shared `FileBasedCache`, and Sentry. SQLite WAL was chosen deliberately for this read-heavy scholarship workload to eliminate network hop latency while keeping FTS5 and bigram pre-filtering co-located with the corpus. Automated test and audit checks run via GitHub Actions on pushes and pull requests to `main`.
