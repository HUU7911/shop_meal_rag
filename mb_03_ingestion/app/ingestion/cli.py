"""Điểm vào ingestion:
    python -m mb_03_ingestion.app.ingestion.cli full         # build collection mới + đổi alias
    python -m mb_03_ingestion.app.ingestion.cli incremental  # chỉ phần thay đổi
    python -m mb_03_ingestion.app.ingestion.cli verify       # kiểm tra số lượng/metadata collection
"""
import asyncio
import sys
from pathlib import Path


def _ensure_paths() -> None:
    repo_root = Path(__file__).resolve().parents[3]
    mb01_dir = repo_root / "mb_01_api"
    if str(repo_root) not in sys.path:
        sys.path.insert(0, str(repo_root))
    if mb01_dir.is_dir() and str(mb01_dir) not in sys.path:
        sys.path.append(str(mb01_dir))


def main(argv: list[str]) -> int:
    _ensure_paths()
    if __package__:
        from . import pipeline
    else:
        from mb_03_ingestion.app.ingestion import pipeline

    flags = {arg for arg in argv[1:] if arg.startswith("-")}
    positional = [arg for arg in argv[1:] if not arg.startswith("-")]
    mode = positional[0] if positional else "incremental"
    if mode not in {"full", "incremental", "verify"}:
        print(__doc__)
        return 2
    record_run = False if "--no-run-log" in flags else None
    result = asyncio.run(pipeline.run(mode, record_run=record_run))
    print(result)
    return 1 if mode == "verify" and result.get("status") != "ok" else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
