"""Pytest session bootstrap: unify paths and shared module aliases across mb_01_api, mb_02_embedding, mb_03_ingestion."""
from pathlib import Path
import sys

_ROOT = Path(__file__).resolve().parents[1]
for _p in (_ROOT, _ROOT / "mb_01_api", _ROOT / "mb_02_embedding", _ROOT / "mb_03_ingestion"):
    _s = str(_p)
    if _p.is_dir() and _s not in sys.path:
        sys.path.append(_s)

# Prevent dual module identity when tests import `app.*` while mb_02_embedding/mb_03_ingestion import `mb_01_api.app.*`
from app.core import errors as _app_errors  # noqa: E402
from app.schemas import chat_schema as _app_chat_schema  # noqa: E402

sys.modules.setdefault("mb_01_api.app.core.errors", _app_errors)
sys.modules.setdefault("mb_01_api.app.schemas.chat_schema", _app_chat_schema)
