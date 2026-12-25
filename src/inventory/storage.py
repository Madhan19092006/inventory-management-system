"""File persistence layer supporting JSON and CSV serialization with atomic writes."""

from __future__ import annotations

import csv
import json
import os
import tempfile
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from inventory.exceptions import InvalidProductDataError, StorageError
from inventory.models import Product

CSV_FIELDNAMES = (
    "product_id",
    "category",
    "name",
    "price",
    "quantity",
    "reorder_level",
    "brand",
    "warranty_months",
    "size",
    "color",
    "material",
    "expiry_date",
    "weight_kg",
    "perishable",
)

REQUIRED_CSV_COLUMNS = frozenset({"product_id", "category", "name", "price", "quantity"})


class BaseStorage(ABC):
    """Abstract storage interface defining persistence contracts."""

    @abstractmethod
    def save_json(self, products: list[Product], filepath: str | Path | None = None) -> Path:
        """Persist products to a JSON file."""

    @abstractmethod
    def load_json(self, filepath: str | Path | None = None) -> list[Product]:
        """Load products from a JSON file."""


class FileStorage(BaseStorage):
    """Handles safe JSON and CSV persistence for inventory products."""

    def __init__(
        self,
        json_path: str | Path = "data/sample_inventory.json",
        csv_path: str | Path = "data/sample_inventory.csv",
    ) -> None:
        self._json_path = Path(json_path)
        self._csv_path = Path(csv_path)

    @property
    def json_path(self) -> Path:
        return self._json_path

    @property
    def csv_path(self) -> Path:
        return self._csv_path

    def _resolve_path(self, filepath: str | Path | None, default: Path) -> Path:
        return Path(filepath) if filepath is not None else default

    @staticmethod
    def _atomic_write_text(target: Path, content: str) -> None:
        """Write text atomically using a temporary file in the target directory."""
        temp_path: Path | None = None
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                newline="",
                dir=target.parent,
                prefix=".inventory_",
                suffix=".tmp",
                delete=False,
            ) as tmp:
                temp_path = Path(tmp.name)
                tmp.write(content)
            os.replace(temp_path, target)
        except OSError as exc:
            if temp_path is not None and temp_path.exists():
                temp_path.unlink(missing_ok=True)
            raise StorageError(f"Failed to write file '{target}': {exc}") from exc

    def save_json(self, products: list[Product], filepath: str | Path | None = None) -> Path:
        """Save products to a structured UTF-8 JSON file."""
        target = self._resolve_path(filepath, self._json_path)
        payload = {
            "version": "1.0",
            "updated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "count": len(products),
            "products": [product.to_dict() for product in products],
        }
        try:
            serialized = json.dumps(payload, indent=2, ensure_ascii=False)
        except (TypeError, ValueError) as exc:
            raise StorageError(f"Failed to serialize inventory to JSON: {exc}") from exc

        self._atomic_write_text(target, serialized + "\n")
        return target

    def load_json(
        self,
        filepath: str | Path | None = None,
        *,
        missing_ok: bool = True,
    ) -> list[Product]:
        """Load products from a JSON file.

        Supports both the wrapped object format (`{"products": [...]}`) and a raw
        JSON list of product dictionaries.
        """
        target = self._resolve_path(filepath, self._json_path)
        if not target.exists():
            if missing_ok:
                return []
            raise StorageError(f"JSON file not found: '{target}'.")

        try:
            raw_text = target.read_text(encoding="utf-8")
            data = json.loads(raw_text)
        except OSError as exc:
            raise StorageError(f"Unable to read JSON file '{target}': {exc}") from exc
        except json.JSONDecodeError as exc:
            raise StorageError(f"Corrupted JSON file '{target}': {exc.msg}") from exc

        if isinstance(data, dict):
            records = data.get("products")
            if not isinstance(records, list):
                raise StorageError(
                    f"Invalid JSON structure in '{target}': expected a 'products' list."
                )
        elif isinstance(data, list):
            records = data
        else:
            raise StorageError(
                f"Invalid JSON structure in '{target}': expected an object or list."
            )

        products: list[Product] = []
        seen_ids: set[str] = set()
        for index, record in enumerate(records, start=1):
            try:
                product = Product.from_dict(record)
            except InvalidProductDataError as exc:
                raise StorageError(
                    f"Invalid product data at JSON entry #{index} in '{target}': {exc}"
                ) from exc
            normalized_id = product.product_id.upper()
            if normalized_id in seen_ids:
                raise StorageError(
                    f"Duplicate product ID '{product.product_id}' found in JSON file '{target}'."
                )
            seen_ids.add(normalized_id)
            products.append(product)
        return products

    def export_csv(self, products: list[Product], filepath: str | Path | None = None) -> Path:
        """Export products to a UTF-8 CSV file with consistent columns."""
        target = self._resolve_path(filepath, self._csv_path)
        temp_path: Path | None = None
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                newline="",
                dir=target.parent,
                prefix=".inventory_",
                suffix=".tmp",
                delete=False,
            ) as tmp:
                temp_path = Path(tmp.name)
                writer = csv.DictWriter(
                    tmp,
                    fieldnames=CSV_FIELDNAMES,
                    extrasaction="ignore",
                )
                writer.writeheader()
                for product in products:
                    row = {field: "" for field in CSV_FIELDNAMES}
                    row.update(product.to_dict())
                    writer.writerow(row)
            os.replace(temp_path, target)
        except OSError as exc:
            if temp_path is not None and temp_path.exists():
                temp_path.unlink(missing_ok=True)
            raise StorageError(f"Failed to export CSV file '{target}': {exc}") from exc
        return target

    @staticmethod
    def _parse_bool(raw_value: str, row_num: int) -> bool:
        normalized = raw_value.strip().lower()
        if normalized in {"true", "1", "yes", "y"}:
            return True
        if normalized in {"false", "0", "no", "n"}:
            return False
        raise StorageError(
            f"Invalid boolean value '{raw_value}' for 'perishable' at CSV row {row_num}."
        )

    @classmethod
    def _coerce_csv_row(cls, row: dict[str, str | None], row_num: int) -> dict[str, Any]:
        cleaned: dict[str, str] = {
            key: (value.strip() if value is not None else "")
            for key, value in row.items()
            if key is not None
        }
        try:
            record: dict[str, Any] = {
                "product_id": cleaned["product_id"],
                "category": cleaned["category"],
                "name": cleaned["name"],
                "price": float(cleaned["price"]),
                "quantity": int(cleaned["quantity"]),
            }
            if cleaned.get("reorder_level"):
                record["reorder_level"] = int(cleaned["reorder_level"])
            if cleaned.get("brand"):
                record["brand"] = cleaned["brand"]
            if cleaned.get("warranty_months"):
                record["warranty_months"] = int(cleaned["warranty_months"])
            if cleaned.get("size"):
                record["size"] = cleaned["size"]
            if cleaned.get("color"):
                record["color"] = cleaned["color"]
            if cleaned.get("material"):
                record["material"] = cleaned["material"]
            if cleaned.get("expiry_date"):
                record["expiry_date"] = cleaned["expiry_date"]
            if cleaned.get("weight_kg"):
                record["weight_kg"] = float(cleaned["weight_kg"])
            if cleaned.get("perishable"):
                record["perishable"] = cls._parse_bool(cleaned["perishable"], row_num)
        except ValueError as exc:
            raise StorageError(f"Invalid numeric value at CSV row {row_num}: {exc}") from exc
        return record

    def import_csv(self, filepath: str | Path | None = None) -> list[Product]:
        """Import products from a CSV file, reconstructing concrete Product subclasses."""
        target = self._resolve_path(filepath, self._csv_path)
        if not target.exists():
            raise StorageError(f"CSV file not found: '{target}'.")

        try:
            with target.open(mode="r", encoding="utf-8", newline="") as handle:
                reader = csv.DictReader(handle)
                if not reader.fieldnames:
                    raise StorageError(f"CSV file '{target}' is empty or missing headers.")
                header_set = {col.strip() for col in reader.fieldnames if col}
                missing = REQUIRED_CSV_COLUMNS - header_set
                if missing:
                    missing_list = ", ".join(sorted(missing))
                    raise StorageError(
                        f"CSV file '{target}' is missing required columns: {missing_list}."
                    )

                products: list[Product] = []
                seen_ids: set[str] = set()
                for row_num, row in enumerate(reader, start=2):
                    if not any(value and value.strip() for value in row.values() if value):
                        continue
                    record = self._coerce_csv_row(row, row_num)
                    try:
                        product = Product.from_dict(record)
                    except InvalidProductDataError as exc:
                        raise StorageError(
                            f"Invalid product data at CSV row {row_num} in '{target}': {exc}"
                        ) from exc
                    normalized_id = product.product_id.upper()
                    if normalized_id in seen_ids:
                        raise StorageError(
                            f"Duplicate product ID '{product.product_id}' at CSV row {row_num}."
                        )
                    seen_ids.add(normalized_id)
                    products.append(product)
                return products
        except (OSError, csv.Error) as exc:
            raise StorageError(f"Failed to read CSV file '{target}': {exc}") from exc
