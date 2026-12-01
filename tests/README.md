# Test Layout

- `articles/` — App-level unit and view tests (`test_views.py`, `tests.py`), collected automatically by `pytest`.
- `tests/` — Cross-cutting pytest modules (`test_search.py`, `test_regression.py`, `test_ai_agent.py`), collected automatically by `pytest`.
- `tests/audit/` — Standalone operational verification scripts (security, performance, infrastructure, SEO/a11y, migrations, platform). Excluded from `pytest` via `pytest.ini` because they target live/staging instances or run custom CLI checks.

## Common Commands

```bash
pytest -v
python tests/test_regression.py --offline
python tests/audit/migrations.py
python tests/audit/security.py --offline
```
