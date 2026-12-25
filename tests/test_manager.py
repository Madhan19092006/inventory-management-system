"""Unit tests for InventoryManager business logic, algorithms, and CLI workflows."""

from __future__ import annotations

from pathlib import Path

import pytest

from inventory.exceptions import (
    DuplicateProductError,
    InsufficientStockError,
    InvalidProductDataError,
    ProductNotFoundError,
)
from inventory.main import InventoryCLI, format_product_table, main
from inventory.manager import InventoryManager, merge_sort_products
from inventory.models import Clothing, Electronics, Grocery
from inventory.storage import FileStorage


def _build_sample_manager() -> InventoryManager:
    manager = InventoryManager()
    manager.add_product(Electronics("EL-10", "Headphones", 150.0, 4, brand="AudioX", warranty_months=12, reorder_level=5))
    manager.add_product(Clothing("CL-20", "Hoodie", 50.0, 20, size="L", color="Gray", material="Cotton", reorder_level=8))
    manager.add_product(Grocery("GR-30", "Coffee Beans", 20.0, 2, expiry_date="2027-10-01", weight_kg=0.5, perishable=False, reorder_level=10))
    return manager


class TestInventoryManagerCRUDAndStock:
    def test_add_get_update_delete(self) -> None:
        manager = _build_sample_manager()
        assert len(manager.list_products()) == 3
        assert manager.get_product("EL-10").name == "Headphones"

        with pytest.raises(DuplicateProductError):
            manager.add_product(Electronics("EL-10", "Duplicate", 10.0, 1))

        updated = manager.update_product("EL-10", name="Studio Headphones", price=175.0)
        assert updated.name == "Studio Headphones"
        assert updated.price == 175.0

        deleted = manager.delete_product("CL-20")
        assert deleted.product_id == "CL-20"
        assert len(manager.list_products()) == 2

        with pytest.raises(ProductNotFoundError):
            manager.delete_product("MISSING")

    def test_update_validation_and_rollback(self) -> None:
        manager = _build_sample_manager()
        with pytest.raises(InvalidProductDataError):
            manager.update_product("EL-10")
        with pytest.raises(InvalidProductDataError):
            manager.update_product("EL-10", product_id="NEW-ID")
        with pytest.raises(InvalidProductDataError):
            manager.update_product("EL-10", category="Clothing")
        with pytest.raises(InvalidProductDataError):
            manager.update_product("EL-10", unknown_field=123)

        # If a later field fails validation, earlier field changes are rolled back.
        with pytest.raises(InvalidProductDataError):
            manager.update_product("EL-10", name="Temp Name", price=-10.0)
        assert manager.get_product("EL-10").name == "Headphones"

    def test_stock_increase_and_decrease(self) -> None:
        manager = _build_sample_manager()
        manager.increase_stock("EL-10", 6)
        assert manager.get_product("EL-10").quantity == 10

        manager.decrease_stock("EL-10", 3)
        assert manager.get_product("EL-10").quantity == 7

        with pytest.raises(InsufficientStockError) as exc_info:
            manager.decrease_stock("EL-10", 50)
        assert exc_info.value.requested == 50
        assert exc_info.value.available == 7
        assert manager.get_product("EL-10").quantity == 7

        for bad_amount in (0, -5, True, "3"):
            with pytest.raises(InvalidProductDataError):
                manager.increase_stock("EL-10", bad_amount)  # type: ignore[arg-type]
            with pytest.raises(InvalidProductDataError):
                manager.decrease_stock("EL-10", bad_amount)  # type: ignore[arg-type]


class TestSearchSortAndReporting:
    def test_search_by_id_name_and_combined(self) -> None:
        manager = _build_sample_manager()
        assert manager.search_by_id("gr-30").name == "Coffee Beans"
        assert len(manager.search_by_name("hood")) == 1
        assert manager.search("CL-20")[0].product_id == "CL-20"
        assert manager.search("coffee")[0].product_id == "GR-30"
        assert manager.search("nonexistent") == []

        with pytest.raises(InvalidProductDataError):
            manager.search_by_name(" ")
        with pytest.raises(InvalidProductDataError):
            manager.search("")

    def test_merge_sort_and_sort_products(self) -> None:
        manager = _build_sample_manager()
        by_price = manager.sort_by_price()
        assert [p.price for p in by_price] == [20.0, 50.0, 150.0]

        by_price_desc = manager.sort_by_price(reverse=True)
        assert [p.price for p in by_price_desc] == [150.0, 50.0, 20.0]

        by_qty = manager.sort_by_quantity()
        assert [p.quantity for p in by_qty] == [2, 4, 20]

        by_name = manager.sort_products(by="name")
        assert [p.name for p in by_name] == ["Coffee Beans", "Headphones", "Hoodie"]

        by_id = manager.sort_products(by="id")
        assert [p.product_id for p in by_id] == ["CL-20", "EL-10", "GR-30"]

        assert merge_sort_products([], key=lambda p: p.price) == []

        with pytest.raises(InvalidProductDataError):
            manager.sort_products(by="invalid_field")

    def test_valuation_and_low_stock_reports(self) -> None:
        manager = _build_sample_manager()
        # 150*4 + 50*20 + 20*2 = 600 + 1000 + 40 = 1640.0
        assert manager.calculate_total_value() == 1640.0
        assert manager.calculate_value_by_category() == {
            "Clothing": 1000.0,
            "Electronics": 600.0,
            "Grocery": 40.0,
        }

        low_default = manager.get_low_stock_products()
        assert [p.product_id for p in low_default] == ["GR-30", "EL-10"]

        low_custom = manager.get_low_stock_products(threshold=2)
        assert [p.product_id for p in low_custom] == ["GR-30"]

        summary = manager.get_valuation_summary()
        assert summary["total_products"] == 3
        assert summary["total_units"] == 26
        assert summary["total_value"] == 1640.0
        assert summary["low_stock_count"] == 2

        with pytest.raises(InvalidProductDataError):
            manager.get_low_stock_products(threshold=-1)


class TestCLI:
    def test_format_product_table(self) -> None:
        assert format_product_table([]) == "No products found."
        table = format_product_table(_build_sample_manager().list_products())
        assert "Headphones" in table
        assert "$150.00" in table

    def test_cli_end_to_end_flows(self, tmp_path: Path) -> None:
        json_file = tmp_path / "inv.json"
        csv_file = tmp_path / "inv.csv"
        storage = FileStorage(json_path=json_file, csv_path=csv_file)
        manager = _build_sample_manager()

        inputs = iter(
            [
                # Invalid option
                "99",
                # 1. Add Electronics
                "1", "1", "EL-99", "Speaker", "80", "5", "BoomCo", "12", "3",
                # 1. Add Clothing
                "1", "2", "CL-99", "Beanie", "15", "10", "ONE SIZE", "Black", "Wool", "4",
                # 1. Add Grocery
                "1", "3", "GR-99", "Oats", "6.5", "20", "2027-08-01", "1.0", "n", "5",
                # 2. View Products
                "2",
                # 3. Search Product
                "3", "Speaker",
                # 4. Update Stock (increase, decrease, update details)
                "4", "1", "EL-99", "5",
                "4", "2", "EL-99", "2",
                "4", "3", "EL-99", "Smart Speaker", "85", "4",
                # 6. Sort Products
                "6", "1",
                # 7. Inventory Valuation
                "7",
                # 8. Low Stock Report (default + custom)
                "8", "",
                "8", "3",
                # 9. Export JSON
                "9", str(json_file),
                # 10. Export CSV
                "10", str(csv_file),
                # 5. Delete Product
                "5", "EL-99",
                # 11. Exit and save changes
                "11", "y",
            ]
        )
        outputs: list[str] = []
        cli = InventoryCLI(
            manager=manager,
            storage=storage,
            input_fn=lambda _prompt: next(inputs),
            output_fn=outputs.append,
        )
        cli.run()

        combined = "\n".join(outputs)
        assert "Added [Electronics] EL-99" in combined
        assert "Smart Speaker" in combined
        assert "Exported" in combined
        assert "Deleted 'EL-99'" in combined
        assert "Goodbye!" in combined
        assert json_file.exists()
        assert csv_file.exists()

    def test_cli_handles_validation_and_duplicate_errors_gracefully(self, tmp_path: Path) -> None:
        storage = FileStorage(tmp_path / "a.json", tmp_path / "a.csv")
        manager = _build_sample_manager()
        inputs = iter(
            [
                # Invalid category
                "1", "invalid",
                # Duplicate ID
                "1", "1", "EL-10", "Dup", "10", "1", "B", "12", "2",
                # Delete missing
                "5", "NO-SUCH-ID",
                # Invalid sort option
                "6", "9",
                # Invalid low-stock threshold text
                "8", "abc",
                # Invalid update action
                "4", "9",
                # Exit without saving
                "11", "n",
            ]
        )
        outputs: list[str] = []
        cli = InventoryCLI(
            manager=manager,
            storage=storage,
            input_fn=lambda _prompt: next(inputs),
            output_fn=outputs.append,
        )
        cli.run()
        combined = "\n".join(outputs)
        assert "Invalid category" in combined
        assert "already exists" in combined
        assert "not found" in combined
        assert "Goodbye!" in combined

    def test_main_entry_point_loads_json_and_csv(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
    ) -> None:
        json_file = tmp_path / "startup.json"
        csv_file = tmp_path / "startup.csv"
        storage = FileStorage(json_file, csv_file)
        products = _build_sample_manager().list_products()
        storage.save_json(products)
        storage.export_csv(products)

        monkeypatch.setattr("builtins.input", lambda _prompt: "11")
        assert main(["--json-file", str(json_file), "--csv-file", str(csv_file)]) == 0
        assert "Loaded 3 product(s)" in capsys.readouterr().out

        monkeypatch.setattr("builtins.input", lambda _prompt: "11")
        assert main(["--import-csv", str(csv_file)]) == 0
        assert "Imported 3 product(s)" in capsys.readouterr().out

        # Corrupted JSON startup handled gracefully without crashing
        corrupt = tmp_path / "corrupt.json"
        corrupt.write_text("{bad json", encoding="utf-8")
        monkeypatch.setattr("builtins.input", lambda _prompt: "11")
        assert main(["--json-file", str(corrupt)]) == 0
        out = capsys.readouterr().out
        assert "Warning:" in out
        assert "Starting with an empty inventory" in out
