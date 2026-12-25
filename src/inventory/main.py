"""Command-line interface for the Inventory Management System."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Callable
from pathlib import Path

from inventory.exceptions import InventoryError
from inventory.manager import InventoryManager
from inventory.models import Clothing, Electronics, Grocery, Product
from inventory.storage import FileStorage

DEFAULT_JSON_PATH = Path("data/sample_inventory.json")
DEFAULT_CSV_PATH = Path("data/sample_inventory.csv")

MENU_OPTIONS = (
    "1. Add Product",
    "2. View Products",
    "3. Search Product",
    "4. Update Stock",
    "5. Delete Product",
    "6. Sort Products",
    "7. Inventory Valuation",
    "8. Low Stock Report",
    "9. Export JSON",
    "10. Export CSV",
    "11. Exit",
)


def format_product_table(products: list[Product]) -> str:
    """Format a list of products into a readable aligned ASCII table."""
    if not products:
        return "No products found."

    headers = ("ID", "Category", "Name", "Price", "Qty", "Value", "Details")
    rows = [
        (
            p.product_id,
            p.category,
            p.name,
            f"${p.price:,.2f}",
            str(p.quantity),
            f"${p.calculate_value():,.2f}",
            p.get_details(),
        )
        for p in products
    ]

    widths = [
        max(len(headers[col]), *(len(row[col]) for row in rows))
        for col in range(len(headers))
    ]
    border = "+" + "+".join("-" * (w + 2) for w in widths) + "+"

    def _render_row(values: tuple[str, ...]) -> str:
        cells = []
        for idx, value in enumerate(values):
            if idx in (3, 4, 5):
                cells.append(f" {value:>{widths[idx]}} ")
            else:
                cells.append(f" {value:<{widths[idx]}} ")
        return "|" + "|".join(cells) + "|"

    lines = [border, _render_row(headers), border]
    lines.extend(_render_row(row) for row in rows)
    lines.append(border)
    return "\n".join(lines)


class InventoryCLI:
    """Interactive menu-driven CLI controller."""

    def __init__(
        self,
        manager: InventoryManager,
        storage: FileStorage,
        input_fn: Callable[[str], str] | None = None,
        output_fn: Callable[[str], None] | None = None,
    ) -> None:
        self._manager = manager
        self._storage = storage
        self._input = input_fn if input_fn is not None else input
        self._output = output_fn if output_fn is not None else print
        self._dirty = False

    def _prompt(self, label: str, default: str | None = None) -> str:
        prompt_text = f"{label} [{default}]: " if default is not None else f"{label}: "
        raw = self._input(prompt_text).strip()
        if not raw and default is not None:
            return default
        return raw

    def _prompt_non_empty(self, label: str) -> str:
        while True:
            value = self._prompt(label)
            if value:
                return value
            self._output("  Error: Value cannot be empty. Please try again.")

    def _prompt_float(self, label: str, *, default: float | None = None) -> float:
        while True:
            raw = self._prompt(label, str(default) if default is not None else None)
            try:
                return float(raw)
            except ValueError:
                self._output("  Error: Please enter a valid number.")

    def _prompt_int(self, label: str, *, default: int | None = None) -> int:
        while True:
            raw = self._prompt(label, str(default) if default is not None else None)
            try:
                return int(raw)
            except ValueError:
                self._output("  Error: Please enter a valid integer.")

    def _prompt_bool(self, label: str, default: bool = True) -> bool:
        hint = "Y/n" if default else "y/N"
        while True:
            raw = self._prompt(f"{label} ({hint})").lower()
            if not raw:
                return default
            if raw in {"y", "yes", "true", "1"}:
                return True
            if raw in {"n", "no", "false", "0"}:
                return False
            self._output("  Error: Please enter 'y' or 'n'.")

    def display_menu(self) -> None:
        self._output("\n" + "=" * 46)
        self._output("       INVENTORY MANAGEMENT SYSTEM")
        self._output("=" * 46)
        for option in MENU_OPTIONS:
            self._output(f"  {option}")
        self._output("=" * 46)

    def handle_add_product(self) -> None:
        self._output("\n--- Add New Product ---")
        self._output("Categories: 1. Electronics  2. Clothing  3. Grocery")
        choice = self._prompt("Select category (1-3)")

        category_map = {"1": "electronics", "2": "clothing", "3": "grocery"}
        category = category_map.get(choice, choice.lower())
        if category not in {"electronics", "clothing", "grocery"}:
            self._output("  Error: Invalid category selection.")
            return

        product_id = self._prompt_non_empty("Product ID")
        name = self._prompt_non_empty("Product Name")
        price = self._prompt_float("Unit Price ($)")
        quantity = self._prompt_int("Initial Quantity")

        if category == "electronics":
            brand = self._prompt("Brand", default="Generic")
            warranty = self._prompt_int("Warranty (months)", default=12)
            reorder = self._prompt_int("Reorder Level", default=5)
            product: Product = Electronics(
                product_id=product_id,
                name=name,
                price=price,
                quantity=quantity,
                brand=brand,
                warranty_months=warranty,
                reorder_level=reorder,
            )
        elif category == "clothing":
            size = self._prompt("Size (XS/S/M/L/XL/XXL/XXXL/ONE SIZE)", default="M")
            color = self._prompt("Color", default="Black")
            material = self._prompt("Material", default="Cotton")
            reorder = self._prompt_int("Reorder Level", default=8)
            product = Clothing(
                product_id=product_id,
                name=name,
                price=price,
                quantity=quantity,
                size=size,
                color=color,
                material=material,
                reorder_level=reorder,
            )
        else:
            expiry = self._prompt("Expiry Date (YYYY-MM-DD, optional)", default="")
            weight = self._prompt_float("Weight (kg)", default=0.5)
            perishable = self._prompt_bool("Perishable?", default=True)
            reorder = self._prompt_int("Reorder Level", default=10)
            product = Grocery(
                product_id=product_id,
                name=name,
                price=price,
                quantity=quantity,
                expiry_date=expiry,
                weight_kg=weight,
                perishable=perishable,
                reorder_level=reorder,
            )

        self._manager.add_product(product)
        self._dirty = True
        self._output(f"  Success: Added {product}")

    def handle_view_products(self) -> None:
        self._output("\n--- All Products ---")
        products = self._manager.list_products()
        self._output(format_product_table(products))
        self._output(f"Total items: {len(products)}")

    def handle_search_product(self) -> None:
        self._output("\n--- Search Product ---")
        term = self._prompt_non_empty("Enter Product ID or Name")
        matches = self._manager.search(term)
        if not matches:
            self._output(f"  No products matched '{term}'.")
            return
        self._output(format_product_table(matches))
        if len(matches) == 1:
            self._output(f"  Handling: {matches[0].get_handling_instructions()}")

    def handle_update_stock(self) -> None:
        self._output("\n--- Update Stock / Details ---")
        self._output("  1. Increase Stock")
        self._output("  2. Decrease Stock")
        self._output("  3. Update Product Name / Price / Reorder Level")
        action = self._prompt("Select action (1-3)")

        if action not in {"1", "2", "3"}:
            self._output("  Error: Invalid update action.")
            return

        product_id = self._prompt_non_empty("Product ID")
        if action == "1":
            amount = self._prompt_int("Amount to add")
            product = self._manager.increase_stock(product_id, amount)
            self._dirty = True
            self._output(f"  Success: '{product.product_id}' stock is now {product.quantity}.")
        elif action == "2":
            amount = self._prompt_int("Amount to remove")
            product = self._manager.decrease_stock(product_id, amount)
            self._dirty = True
            self._output(f"  Success: '{product.product_id}' stock is now {product.quantity}.")
        else:
            current = self._manager.get_product(product_id)
            new_name = self._prompt("New Name", default=current.name)
            new_price = self._prompt_float("New Price ($)", default=current.price)
            new_reorder = self._prompt_int("New Reorder Level", default=current.reorder_level)
            updated = self._manager.update_product(
                product_id,
                name=new_name,
                price=new_price,
                reorder_level=new_reorder,
            )
            self._dirty = True
            self._output(f"  Success: Updated {updated}")

    def handle_delete_product(self) -> None:
        self._output("\n--- Delete Product ---")
        product_id = self._prompt_non_empty("Product ID to delete")
        removed = self._manager.delete_product(product_id)
        self._dirty = True
        self._output(f"  Success: Deleted '{removed.product_id}' ({removed.name}).")

    def handle_sort_products(self) -> None:
        self._output("\n--- Sort Products ---")
        self._output("  1. Price (Low to High)   2. Price (High to Low)")
        self._output("  3. Quantity (Low to High) 4. Quantity (High to Low)")
        choice = self._prompt("Select sort order (1-4)")
        options = {
            "1": ("price", False),
            "2": ("price", True),
            "3": ("quantity", False),
            "4": ("quantity", True),
        }
        if choice not in options:
            self._output("  Error: Invalid sort selection.")
            return
        field, reverse = options[choice]
        sorted_products = self._manager.sort_products(by=field, reverse=reverse)
        self._output(format_product_table(sorted_products))

    def handle_valuation(self) -> None:
        self._output("\n--- Inventory Valuation ---")
        summary = self._manager.get_valuation_summary()
        self._output(f"  Total Products (SKUs): {summary['total_products']}")
        self._output(f"  Total Units in Stock : {summary['total_units']}")
        self._output(f"  Low-Stock Items      : {summary['low_stock_count']}")
        self._output(f"  Total Inventory Value: ${summary['total_value']:,.2f}")
        if summary["by_category"]:
            self._output("\n  Breakdown by Category:")
            for category, value in summary["by_category"].items():
                self._output(f"    - {category:<12}: ${value:,.2f}")

    def handle_low_stock_report(self) -> None:
        self._output("\n--- Low Stock Report ---")
        raw_threshold = self._prompt("Custom threshold (blank for per-product reorder level)")
        threshold: int | None = None
        if raw_threshold:
            try:
                threshold = int(raw_threshold)
            except ValueError:
                self._output("  Error: Threshold must be a whole number.")
                return
        low_items = self._manager.get_low_stock_products(threshold=threshold)
        if not low_items:
            self._output("  All products are sufficiently stocked.")
            return
        self._output(format_product_table(low_items))
        self._output(f"  Warning: {len(low_items)} product(s) require restocking.")

    def handle_export_json(self) -> None:
        self._output("\n--- Export JSON ---")
        default_path = str(self._storage.json_path)
        target = self._prompt("Destination JSON path", default=default_path)
        saved = self._storage.save_json(self._manager.list_products(), filepath=target)
        if Path(saved).resolve() == self._storage.json_path.resolve():
            self._dirty = False
        self._output(f"  Success: Exported {len(self._manager.inventory)} products to '{saved}'.")

    def handle_export_csv(self) -> None:
        self._output("\n--- Export CSV ---")
        default_path = str(self._storage.csv_path)
        target = self._prompt("Destination CSV path", default=default_path)
        saved = self._storage.export_csv(self._manager.list_products(), filepath=target)
        self._output(f"  Success: Exported {len(self._manager.inventory)} products to '{saved}'.")

    def run(self) -> None:
        """Start the interactive menu loop."""
        actions: dict[str, Callable[[], None]] = {
            "1": self.handle_add_product,
            "2": self.handle_view_products,
            "3": self.handle_search_product,
            "4": self.handle_update_stock,
            "5": self.handle_delete_product,
            "6": self.handle_sort_products,
            "7": self.handle_valuation,
            "8": self.handle_low_stock_report,
            "9": self.handle_export_json,
            "10": self.handle_export_csv,
        }

        while True:
            self.display_menu()
            try:
                choice = self._prompt("Choose an option (1-11)")
            except (EOFError, KeyboardInterrupt):
                self._output("\nExiting Inventory Management System. Goodbye!")
                return

            if choice == "11":
                if self._dirty:
                    try:
                        if self._prompt_bool(
                            f"Save unsaved changes to '{self._storage.json_path}'?",
                            default=True,
                        ):
                            self._storage.save_json(self._manager.list_products())
                            self._output(f"  Saved inventory to '{self._storage.json_path}'.")
                    except (InventoryError, EOFError, KeyboardInterrupt) as exc:
                        self._output(f"  Warning: Could not save changes: {exc}")
                self._output("Goodbye!")
                return

            handler = actions.get(choice)
            if handler is None:
                self._output("  Error: Invalid option. Please enter a number between 1 and 11.")
                continue

            try:
                handler()
            except InventoryError as exc:
                self._output(f"  Error: {exc}")
            except (EOFError, KeyboardInterrupt):
                self._output("\n  Operation cancelled.")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="inventory-cli",
        description="Object-oriented Inventory Management System CLI.",
    )
    parser.add_argument(
        "--json-file",
        default=str(DEFAULT_JSON_PATH),
        help="Path to the JSON inventory file loaded at startup (default: data/sample_inventory.json).",
    )
    parser.add_argument(
        "--csv-file",
        default=str(DEFAULT_CSV_PATH),
        help="Default CSV path for exports (default: data/sample_inventory.csv).",
    )
    parser.add_argument(
        "--import-csv",
        default=None,
        help="Import initial inventory from a CSV file instead of JSON.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """Application entry point."""
    parser = build_parser()
    args = parser.parse_args(argv)

    storage = FileStorage(json_path=args.json_file, csv_path=args.csv_file)
    manager = InventoryManager()

    try:
        if args.import_csv:
            products = storage.import_csv(args.import_csv)
            manager.load_products(products)
            print(f"Imported {len(products)} product(s) from CSV '{args.import_csv}'.")
        else:
            products = storage.load_json(missing_ok=True)
            manager.load_products(products)
            if products:
                print(f"Loaded {len(products)} product(s) from '{storage.json_path}'.")
            else:
                print(f"Starting with an empty inventory ('{storage.json_path}' not found or empty).")
    except InventoryError as exc:
        print(f"Warning: {exc}")
        print("Starting with an empty inventory.")

    cli = InventoryCLI(manager=manager, storage=storage)
    cli.run()
    return 0


if __name__ == "__main__":
    sys.exit(main())
