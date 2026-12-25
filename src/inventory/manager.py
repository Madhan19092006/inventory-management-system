"""Business logic layer managing inventory operations, search, sorting, and reports."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable
from typing import Any

from inventory.exceptions import (
    InsufficientStockError,
    InvalidProductDataError,
    ProductNotFoundError,
)
from inventory.models import Inventory, Product


def merge_sort_products(
    products: list[Product],
    key: Callable[[Product], Any],
    reverse: bool = False,
) -> list[Product]:
    """Sort products stably in O(n log n) time using the Merge Sort algorithm."""
    if len(products) <= 1:
        return list(products)

    midpoint = len(products) // 2
    left = merge_sort_products(products[:midpoint], key=key, reverse=reverse)
    right = merge_sort_products(products[midpoint:], key=key, reverse=reverse)

    merged: list[Product] = []
    i = 0
    j = 0
    while i < len(left) and j < len(right):
        left_val = key(left[i])
        right_val = key(right[j])
        take_left = left_val >= right_val if reverse else left_val <= right_val
        if take_left:
            merged.append(left[i])
            i += 1
        else:
            merged.append(right[j])
            j += 1

    merged.extend(left[i:])
    merged.extend(right[j:])
    return merged


def _validate_positive_int(value: Any, field_name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise InvalidProductDataError(f"{field_name} must be a positive integer.")
    return value


class InventoryManager:
    """High-level service coordinating inventory operations and analytics."""

    _MUTABLE_RESTRICTED = frozenset({"product_id", "category"})

    def __init__(self, inventory: Inventory | None = None) -> None:
        self._inventory = inventory if inventory is not None else Inventory()

    @property
    def inventory(self) -> Inventory:
        """Expose the managed Inventory instance."""
        return self._inventory

    def add_product(self, product: Product) -> Product:
        """Add a new product to the inventory."""
        self._inventory.add(product)
        return product

    def get_product(self, product_id: str) -> Product:
        """Retrieve a product by its unique ID."""
        return self._inventory.get(product_id)

    def update_product(self, product_id: str, /, **updates: Any) -> Product:
        """Update mutable attributes on an existing product atomically."""
        product = self._inventory.get(product_id)
        if not updates:
            raise InvalidProductDataError("At least one field must be provided for update.")

        for field in updates:
            if field in self._MUTABLE_RESTRICTED:
                raise InvalidProductDataError(f"Field '{field}' cannot be modified.")
            if not hasattr(product, field):
                raise InvalidProductDataError(
                    f"Field '{field}' does not exist on {product.__class__.__name__}."
                )
            descriptor = getattr(type(product), field, None)
            if isinstance(descriptor, property) and descriptor.fset is None:
                raise InvalidProductDataError(f"Field '{field}' is read-only.")

        previous_values = {field: getattr(product, field) for field in updates}
        try:
            for field, value in updates.items():
                setattr(product, field, value)
        except Exception:
            for field, old_value in previous_values.items():
                setattr(product, field, old_value)
            raise
        return product

    def increase_stock(self, product_id: str, amount: int) -> Product:
        """Increase stock quantity for a product by a positive integer amount."""
        qty = _validate_positive_int(amount, "Stock increase amount")
        product = self._inventory.get(product_id)
        product.quantity += qty
        return product

    def decrease_stock(self, product_id: str, amount: int) -> Product:
        """Decrease stock quantity, raising InsufficientStockError if stock is too low."""
        qty = _validate_positive_int(amount, "Stock decrease amount")
        product = self._inventory.get(product_id)
        if qty > product.quantity:
            raise InsufficientStockError(
                product_id=product.product_id,
                requested=qty,
                available=product.quantity,
            )
        product.quantity -= qty
        return product

    def delete_product(self, product_id: str) -> Product:
        """Delete a product from the inventory and return it."""
        return self._inventory.remove(product_id)

    def search_by_id(self, product_id: str) -> Product:
        """Find a single product by exact ID (case-insensitive)."""
        return self._inventory.get(product_id)

    def search_by_name(self, query: str) -> list[Product]:
        """Search products whose name contains `query` (case-insensitive)."""
        if not isinstance(query, str) or not query.strip():
            raise InvalidProductDataError("Search query cannot be empty.")
        needle = query.strip().lower()
        return [
            product
            for product in self._inventory.list_all()
            if needle in product.name.lower()
        ]

    def search(self, term: str) -> list[Product]:
        """Search by exact ID first, falling back to substring match on name."""
        if not isinstance(term, str) or not term.strip():
            raise InvalidProductDataError("Search term cannot be empty.")
        try:
            return [self.search_by_id(term)]
        except ProductNotFoundError:
            return self.search_by_name(term)

    def list_products(self) -> list[Product]:
        """Return all products currently in inventory."""
        return self._inventory.list_all()

    def sort_products(self, by: str = "price", reverse: bool = False) -> list[Product]:
        """Sort products using Merge Sort by 'price', 'quantity', 'name', or 'id'."""
        key_map: dict[str, Callable[[Product], Any]] = {
            "price": lambda p: p.price,
            "quantity": lambda p: p.quantity,
            "name": lambda p: p.name.lower(),
            "id": lambda p: p.product_id.upper(),
        }
        field = by.strip().lower() if isinstance(by, str) else ""
        if field not in key_map:
            valid = ", ".join(sorted(key_map))
            raise InvalidProductDataError(
                f"Invalid sort field '{by}'. Expected one of: {valid}."
            )
        return merge_sort_products(self._inventory.list_all(), key=key_map[field], reverse=reverse)

    def sort_by_price(self, reverse: bool = False) -> list[Product]:
        """Return products sorted by unit price."""
        return self.sort_products(by="price", reverse=reverse)

    def sort_by_quantity(self, reverse: bool = False) -> list[Product]:
        """Return products sorted by stock quantity."""
        return self.sort_products(by="quantity", reverse=reverse)

    def calculate_total_value(self) -> float:
        """Calculate the total monetary value of all stock in inventory."""
        return round(sum(product.calculate_value() for product in self._inventory), 2)

    def calculate_value_by_category(self) -> dict[str, float]:
        """Return total inventory value grouped by product category."""
        totals: dict[str, float] = defaultdict(float)
        for product in self._inventory:
            totals[product.category] += product.calculate_value()
        return {category: round(value, 2) for category, value in sorted(totals.items())}

    def get_low_stock_products(self, threshold: int | None = None) -> list[Product]:
        """Return products at or below the given threshold (or each product's reorder level)."""
        if threshold is not None:
            if isinstance(threshold, bool) or not isinstance(threshold, int) or threshold < 0:
                raise InvalidProductDataError("Low-stock threshold must be a non-negative integer.")
        low_stock = [product for product in self._inventory if product.is_low_stock(threshold)]
        return merge_sort_products(low_stock, key=lambda p: p.quantity, reverse=False)

    def get_valuation_summary(self) -> dict[str, Any]:
        """Generate a complete valuation and stock summary report."""
        products = self._inventory.list_all()
        total_units = sum(p.quantity for p in products)
        return {
            "total_products": len(products),
            "total_units": total_units,
            "total_value": self.calculate_total_value(),
            "by_category": self.calculate_value_by_category(),
            "low_stock_count": len(self.get_low_stock_products()),
        }

    def load_products(self, products: list[Product]) -> None:
        """Replace current inventory contents atomically with loaded products."""
        self._inventory.replace_all(products)
