"""Loader `product_loader`: duyệt sản phẩm qua app.integrations.product_client
(không tự gọi HTTP trực tiếp). Trả về danh sách bản ghi thô (dict).
"""
import logging
import sys
from dataclasses import is_dataclass
from pathlib import Path
from typing import Any

try:
    from app.integrations.product_client import ProductClient, ProductInfo
    from app.integrations.product_source import create_product_client
except ImportError:
    _MB01_DIR = Path(__file__).resolve().parents[4] / "mb_01_api"
    if _MB01_DIR.is_dir() and str(_MB01_DIR) not in sys.path:
        sys.path.append(str(_MB01_DIR))
    try:
        from app.integrations.product_client import ProductClient, ProductInfo
        from app.integrations.product_source import create_product_client
    except ImportError:
        from mb_01_api.app.integrations.product_client import ProductClient, ProductInfo
        from mb_01_api.app.integrations.product_source import create_product_client

log = logging.getLogger("app.ingestion.loaders.product")


class ProductLoader:
    def __init__(self, client: ProductClient | None = None):
        self.client = client or create_product_client()
        self.last_error: Exception | None = None

    async def load_all(self, page_size: int = 100) -> list[dict[str, Any]]:
        records: list[dict[str, Any]] = []
        self.last_error = None
        try:
            items_iterator = self.client.iter_all(page_size=page_size)
            if hasattr(items_iterator, "__aiter__"):
                async for item in items_iterator:
                    records.append(self._to_dict(item))
            elif hasattr(items_iterator, "__iter__"):
                for item in items_iterator:
                    records.append(self._to_dict(item))
        except NotImplementedError as exc:
            self.last_error = exc
            log.warning("ProductClient.iter_all chưa được implement bởi Member 01. Bỏ qua nạp sản phẩm.")
        except Exception as exc:
            self.last_error = exc
            log.error("Lỗi khi nạp sản phẩm từ ProductClient: %s", exc, exc_info=True)

        log.info("ProductLoader nạp được %d sản phẩm", len(records))
        return records

    @staticmethod
    def _to_dict(item: Any) -> dict[str, Any]:
        if isinstance(item, dict):
            return item
        if (
            isinstance(item, ProductInfo)
            or is_dataclass(item)
            or (hasattr(item, "product_id") and hasattr(item, "name"))
        ):
            return {
                "product_id": item.product_id,
                "name": item.name,
                "description": item.description,
                "category": item.category,
                "product_type": item.product_type,
                "price": item.price,
                "status": item.status,
                "url": item.url,
                "enabled": getattr(item, "enabled", True),
            }
        return dict(item)
