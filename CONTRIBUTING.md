# Contributing to aintbroke

## Adding a New Provider

1. Create `aintbroke/providers/yourprovider.py` implementing the `Provider` protocol:

```python
from aintbroke.providers.base import Provider
from aintbroke.models import UsageData

class YourProvider(Provider):
    name = "yourprovider"

    def is_available(self) -> bool:
        # Return True if credentials exist
        ...

    async def fetch(self) -> UsageData:
        # Fetch and return UsageData
        ...
```

2. Register in `aintbroke/providers/__init__.py`:

```python
from aintbroke.providers.yourprovider import YourProvider

PROVIDERS["yourprovider"] = YourProvider
```

3. Add to `aintbroke/config.py`:
   - `PROVIDER_ENV_KEYS` (env var names)
   - `ALL_PROVIDERS` list (auto-updated from keys)

4. Use `aintbroke.errors` for consistent error messages:
   - `not_configured(provider)`
   - `format_http_error(exc)`
   - `format_request_error(exc)`

5. Add tests in `tests/test_yourprovider.py` using `pytest-httpx` for HTTP mocks.

6. Document setup in `docs/PROVIDERS.md`.

## Development Setup

```bash
git clone https://github.com/piyapolr/aintbroke.git
cd aintbroke
pip install -e ".[dev]"
```

## Running Checks

```bash
ruff check aintbroke/ tests/
mypy aintbroke/ --ignore-missing-imports
pytest tests/ -v
```

## Pull Requests

- Keep changes focused — one provider or one feature per PR
- All CI checks must pass
- Add tests for new functionality