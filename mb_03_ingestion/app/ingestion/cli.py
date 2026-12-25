"""Điểm vào ingestion:
python -m mb_03_ingestion.app.ingestion.cli full         # build collection mới + đổi alias
python -m mb_03_ingestion.app.ingestion.cli incremental  # chỉ phần thay đổi
python -m mb_03_ingestion.app.ingestion.cli verify       # kiểm tra số lượng/metadata collection
"""

import asyncio
import sys

from mb_01_api.app.db.session import mysql_loop_factory
from mb_03_ingestion.app.ingestion import pipeline


def main(argv: list[str]) -> int:
    flags = {arg for arg in argv[1:] if arg.startswith("-")}
    positional = [arg for arg in argv[1:] if not arg.startswith("-")]
    mode = positional[0] if positional else "incremental"
    if mode not in {"full", "incremental", "verify"}:
        print(__doc__)
        return 2
    record_run = False if "--no-run-log" in flags else None
    result = asyncio.run(pipeline.run(mode, record_run=record_run), loop_factory=mysql_loop_factory)
    print(result)
    return 0 if result.get("status") in {"ok", "success"} else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
