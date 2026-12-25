"""CRUD FAQ cho admin, ghi trực tiếp vào data/faq/*.json."""

import json
import os
import shutil
import threading
import uuid
from pathlib import Path
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, Field, StringConstraints

from mb_01_api.app.api.v1.admin import require_admin
from mb_01_api.app.core.errors import NotFoundError

FAQ_DIR = Path(__file__).resolve().parents[4] / "data" / "faq"
# nhóm -> file, theo đúng cách dữ liệu hiện tại đang chia
CATEGORY_FILES = {
    "MENU": "faq_menu.json",
    "ORDER": "faq_order.json",
    "DELIVERY": "faq_order.json",
    "PAYMENT": "faq_payment.json",
    "RESERVATIONS": "faq_service.json",
    "CATERING": "faq_service.json",
    "SUPPORT": "faq_support.json",
}
_lock = threading.Lock()  # tránh hai request ghi đè nhau

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)]


class FaqInput(BaseModel):
    category: Literal[
        "MENU", "ORDER", "DELIVERY", "PAYMENT", "RESERVATIONS", "CATERING", "SUPPORT"
    ]
    question: Text
    answer: Text
    keywords: list[Text] = Field(default_factory=list, max_length=30)
    enabled: bool = True


router = APIRouter(dependencies=[Depends(require_admin)])


def _read(path: Path) -> list[dict]:
    return json.loads(path.read_text(encoding="utf-8"))


def _write(path: Path, items: list[dict]) -> None:
    if path.exists():
        shutil.copy2(path, path.with_name(path.name + ".bak"))
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(items, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, path)  # thay file một lần, không để lại file ghi dở


def _find(faq_id: str) -> tuple[Path, list[dict], int]:
    for path in sorted(FAQ_DIR.glob("*.json")):
        items = _read(path)
        for index, item in enumerate(items):
            if item.get("id") == faq_id:
                return path, items, index
    raise NotFoundError("Không tìm thấy FAQ.")


@router.get("")
def list_faq() -> list[dict]:
    return [item for path in sorted(FAQ_DIR.glob("*.json")) for item in _read(path)]


@router.post("", status_code=status.HTTP_201_CREATED)
def create_faq(body: FaqInput) -> dict:
    with _lock:
        path = FAQ_DIR / CATEGORY_FILES[body.category]
        items = _read(path) if path.exists() else []
        item = {"id": f"faq-{body.category.lower()}-{uuid.uuid4().hex[:8]}", **body.model_dump()}
        _write(path, [*items, item])
        return item


@router.put("/{faq_id}")
def update_faq(faq_id: str, body: FaqInput) -> dict:
    with _lock:
        path, items, index = _find(faq_id)
        items[index] = {**items[index], **body.model_dump()}
        _write(path, items)
        return items[index]


@router.delete("/{faq_id}")
def delete_faq(faq_id: str) -> dict:
    with _lock:
        path, items, index = _find(faq_id)
        removed = items.pop(index)
        _write(path, items)
        return removed