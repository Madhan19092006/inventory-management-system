"""Unit tests for JSON and CSV persistence, corruption handling, and sample data."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from inventory.exceptions import StorageError
from inventory.models import Clothing, Electronics, Grocery, Product
from inventory.storage import BaseStorage, FileStorage


def _sample_products() -> list[Product]:
    return [
        Electronics("EL-01", "Monitor", 299.99, 8, brand="PixelPro", warranty_months=24, reorder_level=3),
        Clothing("CL-01", "Denim Jacket", 79.5, 14, size="L", color="Indigo", material="Denim", reorder_level=5),
        Grocery("GR-01", "Olive Oil", 14.25, 22, expiry_date="2027-12-31", weight_kg=0.75, perishable=False, reorder_level=8),
    ]


class TestJSONPersistence:
    def test_implements_base_storage(self) -> None:
        storage = FileStorage()
        assert isinstance(storage, BaseStorage)

    def test_save_and_load_json_round_trip(self, tmp_path: Path) -> None:
        path = tmp_path / "nested" / "inventory.json"
        storage = FileStorage(json_path=path)
        original = _sample_products()

        saved_path = storage.save_json(original)
        assert saved_path == path
        assert path.exists()

        loaded = storage.load_json()
        assert loaded == original
        assert [type(p) for p in loaded] == [Electronics, Clothing, Grocery]

    def test_load_raw_list_json_format(self, tmp_path: Path) -> None:
        path = tmp_path / "raw_list.json"
        products = _sample_products()
        path.write_text(json.dumps([p.to_dict() for p in products]), encoding="utf-8")

        loaded = FileStorage(json_path=path).load_json()
        assert loaded == products

    def test_missing_json_behavior(self, tmp_path: Path) -> None:
        path = tmp_path / "does_not_exist.json"
        storage = FileStorage(json_path=path)
        assert storage.load_json(missing_ok=True) == []
        with pytest.raises(StorageError):
            storage.load_json(missing_ok=False)

    def test_corrupted_and_invalid_json_files(self, tmp_path: Path) -> None:
        storage = FileStorage()

        bad_syntax = tmp_path / "bad.json"
        bad_syntax.write_text("{not valid json", encoding="utf-8")
        with pytest.raises(StorageError, match="Corrupted JSON"):
            storage.load_json(bad_syntax)

        bad_schema = tmp_path / "bad_schema.json"
        bad_schema.write_text(json.dumps({"items": []}), encoding="utf-8")
        with pytest.raises(StorageError, match="products"):
            storage.load_json(bad_schema)

        bad_type = tmp_path / "bad_type.json"
        bad_type.write_text(json.dumps("just a string"), encoding="utf-8")
        with pytest.raises(StorageError, match="object or list"):
            storage.load_json(bad_type)

        bad_record = tmp_path / "bad_record.json"
        bad_record.write_text(
            json.dumps({"products": [{"category": "Electronics", "product_id": "E1"}]}),
            encoding="utf-8",
        )
        with pytest.raises(StorageError, match="Invalid product data"):
            storage.load_json(bad_record)

        dup_record = tmp_path / "dup.json"
        item = _sample_products()[0].to_dict()
        dup_record.write_text(json.dumps({"products": [item, item]}), encoding="utf-8")
        with pytest.raises(StorageError, match="Duplicate product ID"):
            storage.load_json(dup_record)


class TestCSVPersistence:
    def test_export_and_import_csv_round_trip(self, tmp_path: Path) -> None:
        path = tmp_path / "exports" / "inventory.csv"
        storage = FileStorage(csv_path=path)
        original = _sample_products()

        saved_path = storage.export_csv(original)
        assert saved_path == path
        assert path.exists()

        loaded = storage.import_csv()
        assert loaded == original
        assert [type(p) for p in loaded] == [Electronics, Clothing, Grocery]

    def test_csv_error_cases(self, tmp_path: Path) -> None:
        storage = FileStorage()

        with pytest.raises(StorageError, match="not found"):
            storage.import_csv(tmp_path / "missing.csv")

        empty_csv = tmp_path / "empty.csv"
        empty_csv.write_text("", encoding="utf-8")
        with pytest.raises(StorageError, match="empty"):
            storage.import_csv(empty_csv)

        missing_cols = tmp_path / "missing_cols.csv"
        missing_cols.write_text("product_id,name\nE1,Mouse\n", encoding="utf-8")
        with pytest.raises(StorageError, match="missing required columns"):
            storage.import_csv(missing_cols)

        bad_number = tmp_path / "bad_num.csv"
        bad_number.write_text(
            "product_id,category,name,price,quantity\nE1,Electronics,Mouse,abc,5\n",
            encoding="utf-8",
        )
        with pytest.raises(StorageError, match="Invalid numeric value"):
            storage.import_csv(bad_number)

        bad_bool = tmp_path / "bad_bool.csv"
        bad_bool.write_text(
            "product_id,category,name,price,quantity,perishable\nG1,Grocery,Milk,4.0,5,maybe\n",
            encoding="utf-8",
        )
        with pytest.raises(StorageError, match="Invalid boolean"):
            storage.import_csv(bad_bool)

        bad_data = tmp_path / "bad_data.csv"
        bad_data.write_text(
            "product_id,category,name,price,quantity\nE1,Electronics,Mouse,-5.0,5\n",
            encoding="utf-8",
        )
        with pytest.raises(StorageError, match="Invalid product data"):
            storage.import_csv(bad_data)

        dup_csv = tmp_path / "dup.csv"
        dup_csv.write_text(
            "product_id,category,name,price,quantity\n"
            "E1,Electronics,Mouse,20.0,5\n"
            "e1,Electronics,Mouse Copy,20.0,5\n",
            encoding="utf-8",
        )
        with pytest.raises(StorageError, match="Duplicate product ID"):
            storage.import_csv(dup_csv)


class TestBundledSampleData:
    def test_sample_json_and_csv_match_and_load_cleanly(self) -> None:
        root = Path(__file__).resolve().parent.parent
        storage = FileStorage(
            json_path=root / "data" / "sample_inventory.json",
            csv_path=root / "data" / "sample_inventory.csv",
        )
        from_json = storage.load_json(missing_ok=False)
        from_csv = storage.import_csv()

        assert len(from_json) == 9
        assert from_json == from_csv
