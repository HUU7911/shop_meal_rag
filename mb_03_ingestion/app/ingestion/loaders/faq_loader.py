"""Loader `faq_loader`: đọc các file FAQ JSON và trả về bản ghi thô (dict).
Không chunk hay embed ở đây.
"""

import json
import logging
from pathlib import Path

log = logging.getLogger("app.ingestion.loaders.faq")


class FAQLoader:
    def __init__(self, directory: Path | str | None = None):
        self.directory = Path(directory) if directory else Path("data/faq")

    def load(self) -> list[dict]:
        records: list[dict] = []
        # iterdir propagates read failures. An unreadable source is not an empty snapshot.
        for file_path in sorted(self.directory.iterdir()):
            if file_path.suffix.lower() != ".json":
                continue
            content = file_path.read_text(encoding="utf-8")
            items = json.loads(content)
            if not isinstance(items, list):
                raise ValueError(f"FAQ {file_path} phải chứa một danh sách JSON")

            for item in items:
                if not isinstance(item, dict):
                    raise ValueError(f"Bản ghi FAQ không hợp lệ trong {file_path}")
                item["_source_file"] = str(file_path)
                records.append(item)

        log.info("FAQLoader nạp được %d bản ghi từ %s", len(records), self.directory)
        return records
