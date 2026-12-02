# LebLibrary

Web application and text-analysis backend for [leblibrary.co.il](https://leblibrary.co.il) — a digital library of halachic articles, books, and responsa built with Django.

![LebLibrary interface](docs/screenshot.png)

## Components

- **Publishing & Reading (`articles/`):** Article, multi-chapter book, and Q&A models with reading progress, dark/zen modes, footnotes, and inline annotation for rabbinic acronyms and halachic measurements.
- **Multi-Corpus Search:** Full-text and pattern search across Tanakh, Mishnah, Tosefta, Babylonian and Jerusalem Talmud, Rambam, and Shulchan Aruch. Supports SQLite FTS5 / bigram pre-filtering, Hebrew *ktiv maleh/chaser* normalization, gematria, acronyms, and ELS queries.
- **Aramaic-Hebrew Lexicon:** Morphological analyzer and dictionary partitioned by Babylonian, Jerusalem, and Zohar dialects with affix stripping and corpus citations.
- **Editorial Graph (`ClusterEngine`):** Bidirectional links between articles, book chapters, responsa, and reference tools managed via `/connections-audit/`.
- **Optional Integrations:** Semantic retrieval (ChromaDB + Gemini API) and Hebrew TTS narration (Edge-TTS) with custom abbreviation expansion.

## Project Structure

```text
.
├── core/                  # Django settings, root URLs, WSGI/ASGI, sitemaps, llms.txt
├── articles/              # Models, views, search/aramaic engines, templates, app tests
├── tests/
│   ├── test_search.py     # Search engine parity and morphological regression tests
│   ├── test_regression.py # Offline static, template, and security regression suite
│   ├── test_ai_agent.py   # Mocked AI agent tests
│   └── audit/             # Standalone operational checks (security, performance, infra, SEO, migrations)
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

Environment variables (`.env`) are optional for local development and required only for production security settings, Sentry, or Gemini API integration.

## Testing

```bash
pytest -v
python manage.py check
python manage.py makemigrations --check --dry-run
python tests/test_regression.py --offline
```

Standalone audit checks under `tests/audit/` can be executed directly against a local or staging instance (for example: `python tests/audit/security.py --offline`).

## Deployment

Production runs on Ubuntu Linux with Gunicorn, Nginx, SQLite (WAL mode + FTS5), and Sentry. SQLite WAL was chosen deliberately for this read-heavy scholarship workload to eliminate network hop latency while keeping FTS5 and bigram pre-filtering co-located with the corpus. CI checks run via GitHub Actions on pushes and pull requests to `main`.
