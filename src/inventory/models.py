"""Domain models demonstrating abstraction, inheritance, encapsulation, and polymorphism."""

from __future__ import annotations

import math
from abc import ABC, abstractmethod
from datetime import date
from typing import Any, Iterator

from inventory.exceptions import (
    DuplicateProductError,
    InvalidProductDataError,
    ProductNotFoundError,
)

VALID_CLOTHING_SIZES = frozenset({"XS", "S", "M", "L", "XL", "XXL", "XXXL", "ONE SIZE"})


def _validate_non_empty_string(value: Any, field_name: str) -> str:
    """Validate that a value is a non-empty string after stripping whitespace."""
    if not isinstance(value, str):
        raise InvalidProductDataError(f"{field_name} must be a string.")
    cleaned = value.strip()
    if not cleaned:
        raise InvalidProductDataError(f"{field_name} cannot be empty.")
    return cleaned


def _validate_positive_number(value: Any, field_name: str) -> float:
    """Validate that a value is a finite positive number (excluding booleans)."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise InvalidProductDataError(f"{field_name} must be a number.")
    numeric = float(value)
    if not math.isfinite(numeric) or numeric <= 0:
        raise InvalidProductDataError(f"{field_name} must be a finite number greater than 0.")
    return round(numeric, 2)


def _validate_non_negative_float(value: Any, field_name: str) -> float:
    """Validate that a value is a finite non-negative number (excluding booleans)."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise InvalidProductDataError(f"{field_name} must be a number.")
    numeric = float(value)
    if not math.isfinite(numeric) or numeric < 0:
        raise InvalidProductDataError(f"{field_name} must be a non-negative finite number.")
    return round(numeric, 3)


def _validate_non_negative_int(value: Any, field_name: str) -> int:
    """Validate that a value is a non-negative integer (excluding booleans)."""
    if isinstance(value, bool) or not isinstance(value, int):
        raise InvalidProductDataError(f"{field_name} must be an integer.")
    if value < 0:
        raise InvalidProductDataError(f"{field_name} cannot be negative.")
    return value


class Product(ABC):
    """Abstract base class representing a generic inventory product.

    Encapsulates common attributes behind validated properties and defines
    polymorphic hooks implemented by concrete product categories.
    """

    def __init__(
        self,
        product_id: str,
        name: str,
        price: float,
        quantity: int,
        reorder_level: int = 5,
    ) -> None:
        self._product_id = _validate_non_empty_string(product_id, "Product ID")
        self.name = name
        self.price = price
        self.quantity = quantity
        self.reorder_level = reorder_level

    @property
    def product_id(self) -> str:
        """Read-only unique identifier for the product."""
        return self._product_id

    @property
    def name(self) -> str:
        """Display name of the product."""
        return self._name

    @name.setter
    def name(self, value: str) -> None:
        self._name = _validate_non_empty_string(value, "Product name")

    @property
    def price(self) -> float:
        """Unit price of the product (strictly greater than zero)."""
        return self._price

    @price.setter
    def price(self, value: float) -> None:
        self._price = _validate_positive_number(value, "Price")

    @property
    def quantity(self) -> int:
        """Current stock count on hand."""
        return self._quantity

    @quantity.setter
    def quantity(self, value: int) -> None:
        self._quantity = _validate_non_negative_int(value, "Quantity")

    @property
    def reorder_level(self) -> int:
        """Stock threshold at or below which the product is flagged low-stock."""
        return self._reorder_level

    @reorder_level.setter
    def reorder_level(self, value: int) -> None:
        self._reorder_level = _validate_non_negative_int(value, "Reorder level")

    @property
    @abstractmethod
    def category(self) -> str:
        """Return the human-readable category name."""

    @abstractmethod
    def get_details(self) -> str:
        """Return a category-specific summary string."""

    @abstractmethod
    def get_handling_instructions(self) -> str:
        """Return storage or handling guidance specific to this category."""

    @abstractmethod
    def _specific_to_dict(self) -> dict[str, Any]:
        """Return category-specific serializable attributes."""

    def calculate_value(self) -> float:
        """Calculate total inventory valuation for this product."""
        return round(self._price * self._quantity, 2)

    def is_low_stock(self, threshold: int | None = None) -> bool:
        """Return True if current stock is at or below the given or default threshold."""
        limit = self._reorder_level if threshold is None else _validate_non_negative_int(
            threshold, "Threshold"
        )
        return self._quantity <= limit

    def to_dict(self) -> dict[str, Any]:
        """Serialize the product into a JSON/CSV-compatible dictionary."""
        data: dict[str, Any] = {
            "product_id": self._product_id,
            "category": self.category,
            "name": self._name,
            "price": self._price,
            "quantity": self._quantity,
            "reorder_level": self._reorder_level,
        }
        data.update(self._specific_to_dict())
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Product:
        """Construct the appropriate concrete Product subclass from a dictionary."""
        if not isinstance(data, dict):
            raise InvalidProductDataError("Product record must be a dictionary.")

        category = str(data.get("category", "")).strip().lower()
        registry = _PRODUCT_REGISTRY
        product_cls = registry.get(category)
        if product_cls is None:
            valid = ", ".join(sorted(name.title() for name in registry))
            raise InvalidProductDataError(
                f"Unknown product category '{data.get('category', '')}'. Expected one of: {valid}."
            )
        return product_cls._build_from_dict(data)

    @classmethod
    @abstractmethod
    def _build_from_dict(cls, data: dict[str, Any]) -> Product:
        """Instantiate this subclass from a raw dictionary."""

    def __str__(self) -> str:
        return (
            f"[{self.category}] {self._product_id} - {self._name} | "
            f"${self._price:,.2f} x {self._quantity} | {self.get_details()}"
        )

    def __repr__(self) -> str:
        return (
            f"{self.__class__.__name__}(product_id={self._product_id!r}, "
            f"name={self._name!r}, price={self._price!r}, quantity={self._quantity!r})"
        )

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Product):
            return NotImplemented
        return self.to_dict() == other.to_dict()


class Electronics(Product):
    """Represents electronic devices and hardware items."""

    def __init__(
        self,
        product_id: str,
        name: str,
        price: float,
        quantity: int,
        brand: str = "Generic",
        warranty_months: int = 12,
        reorder_level: int = 5,
    ) -> None:
        super().__init__(product_id, name, price, quantity, reorder_level=reorder_level)
        self.brand = brand
        self.warranty_months = warranty_months

    @property
    def category(self) -> str:
        return "Electronics"

    @property
    def brand(self) -> str:
        return self._brand

    @brand.setter
    def brand(self, value: str) -> None:
        self._brand = _validate_non_empty_string(value, "Brand")

    @property
    def warranty_months(self) -> int:
        return self._warranty_months

    @warranty_months.setter
    def warranty_months(self, value: int) -> None:
        self._warranty_months = _validate_non_negative_int(value, "Warranty months")

    def get_details(self) -> str:
        return f"Brand: {self._brand}, Warranty: {self._warranty_months} mo"

    def get_handling_instructions(self) -> str:
        return "Keep dry, protect from static discharge, and store in padded packaging."

    def _specific_to_dict(self) -> dict[str, Any]:
        return {
            "brand": self._brand,
            "warranty_months": self._warranty_months,
        }

    @classmethod
    def _build_from_dict(cls, data: dict[str, Any]) -> Electronics:
        try:
            return cls(
                product_id=data["product_id"],
                name=data["name"],
                price=data["price"],
                quantity=data["quantity"],
                brand=data.get("brand") or "Generic",
                warranty_months=data.get("warranty_months", 12),
                reorder_level=data.get("reorder_level", 5),
            )
        except KeyError as exc:
            raise InvalidProductDataError(f"Missing required Electronics field: {exc}") from exc


class Clothing(Product):
    """Represents apparel and wearable merchandise."""

    def __init__(
        self,
        product_id: str,
        name: str,
        price: float,
        quantity: int,
        size: str = "M",
        color: str = "Black",
        material: str = "Cotton",
        reorder_level: int = 8,
    ) -> None:
        super().__init__(product_id, name, price, quantity, reorder_level=reorder_level)
        self.size = size
        self.color = color
        self.material = material

    @property
    def category(self) -> str:
        return "Clothing"

    @property
    def size(self) -> str:
        return self._size

    @size.setter
    def size(self, value: str) -> None:
        normalized = _validate_non_empty_string(value, "Size").upper()
        if normalized not in VALID_CLOTHING_SIZES:
            allowed = ", ".join(sorted(VALID_CLOTHING_SIZES))
            raise InvalidProductDataError(
                f"Invalid size '{value}'. Allowed values: {allowed}."
            )
        self._size = normalized

    @property
    def color(self) -> str:
        return self._color

    @color.setter
    def color(self, value: str) -> None:
        self._color = _validate_non_empty_string(value, "Color")

    @property
    def material(self) -> str:
        return self._material

    @material.setter
    def material(self, value: str) -> None:
        self._material = _validate_non_empty_string(value, "Material")

    def get_details(self) -> str:
        return f"Size: {self._size}, Color: {self._color}, Material: {self._material}"

    def get_handling_instructions(self) -> str:
        return "Store folded or hung in a cool, dry, moth-free area away from sunlight."

    def _specific_to_dict(self) -> dict[str, Any]:
        return {
            "size": self._size,
            "color": self._color,
            "material": self._material,
        }

    @classmethod
    def _build_from_dict(cls, data: dict[str, Any]) -> Clothing:
        try:
            return cls(
                product_id=data["product_id"],
                name=data["name"],
                price=data["price"],
                quantity=data["quantity"],
                size=data.get("size") or "M",
                color=data.get("color") or "Black",
                material=data.get("material") or "Cotton",
                reorder_level=data.get("reorder_level", 8),
            )
        except KeyError as exc:
            raise InvalidProductDataError(f"Missing required Clothing field: {exc}") from exc


class Grocery(Product):
    """Represents perishable and non-perishable grocery products."""

    def __init__(
        self,
        product_id: str,
        name: str,
        price: float,
        quantity: int,
        expiry_date: str = "",
        weight_kg: float = 0.5,
        perishable: bool = True,
        reorder_level: int = 10,
    ) -> None:
        super().__init__(product_id, name, price, quantity, reorder_level=reorder_level)
        self.expiry_date = expiry_date
        self.weight_kg = weight_kg
        self.perishable = perishable

    @property
    def category(self) -> str:
        return "Grocery"

    @property
    def expiry_date(self) -> str:
        return self._expiry_date

    @expiry_date.setter
    def expiry_date(self, value: str) -> None:
        if not isinstance(value, str):
            raise InvalidProductDataError("Expiry date must be a string in YYYY-MM-DD format.")
        cleaned = value.strip()
        if cleaned:
            try:
                date.fromisoformat(cleaned)
            except ValueError as exc:
                raise InvalidProductDataError(
                    f"Invalid expiry date '{value}'. Expected YYYY-MM-DD format."
                ) from exc
        self._expiry_date = cleaned

    @property
    def weight_kg(self) -> float:
        return self._weight_kg

    @weight_kg.setter
    def weight_kg(self, value: float) -> None:
        self._weight_kg = _validate_non_negative_float(value, "Weight (kg)")

    @property
    def perishable(self) -> bool:
        return self._perishable

    @perishable.setter
    def perishable(self, value: bool) -> None:
        if not isinstance(value, bool):
            raise InvalidProductDataError("Perishable flag must be a boolean.")
        self._perishable = value

    def is_expired(self, as_of: date | None = None) -> bool:
        """Return True if the product has an expiry date earlier than `as_of` (default: today)."""
        if not self._expiry_date:
            return False
        reference = as_of or date.today()
        return date.fromisoformat(self._expiry_date) < reference

    def get_details(self) -> str:
        expiry_label = self._expiry_date or "N/A"
        kind = "Perishable" if self._perishable else "Non-perishable"
        return f"Exp: {expiry_label}, Weight: {self._weight_kg:.2f} kg, {kind}"

    def get_handling_instructions(self) -> str:
        if self._perishable:
            return "Refrigerate as required and rotate stock using FEFO (first expired, first out)."
        return "Store in a cool, dry pantry and monitor best-before date."

    def _specific_to_dict(self) -> dict[str, Any]:
        return {
            "expiry_date": self._expiry_date,
            "weight_kg": self._weight_kg,
            "perishable": self._perishable,
        }

    @classmethod
    def _build_from_dict(cls, data: dict[str, Any]) -> Grocery:
        try:
            raw_perishable = data.get("perishable", True)
            if not isinstance(raw_perishable, bool):
                raise InvalidProductDataError("Perishable flag must be a boolean.")
            return cls(
                product_id=data["product_id"],
                name=data["name"],
                price=data["price"],
                quantity=data["quantity"],
                expiry_date=data.get("expiry_date") or "",
                weight_kg=data.get("weight_kg", 0.5),
                perishable=raw_perishable,
                reorder_level=data.get("reorder_level", 10),
            )
        except KeyError as exc:
            raise InvalidProductDataError(f"Missing required Grocery field: {exc}") from exc


_PRODUCT_REGISTRY: dict[str, type[Product]] = {
    "electronics": Electronics,
    "clothing": Clothing,
    "grocery": Grocery,
}


class Inventory:
    """Collection class that encapsulates product storage and enforces ID uniqueness."""

    def __init__(self, products: list[Product] | None = None) -> None:
        self._products: dict[str, Product] = {}
        if products:
            for product in products:
                self.add(product)

    @staticmethod
    def _normalize_id(product_id: str) -> str:
        if not isinstance(product_id, str) or not product_id.strip():
            raise InvalidProductDataError("Product ID must be a non-empty string.")
        return product_id.strip().upper()

    def add(self, product: Product) -> None:
        """Add a product to the inventory, rejecting duplicate IDs."""
        if not isinstance(product, Product):
            raise InvalidProductDataError("Only Product instances can be added to inventory.")
        key = self._normalize_id(product.product_id)
        if key in self._products:
            raise DuplicateProductError(product.product_id)
        self._products[key] = product

    def get(self, product_id: str) -> Product:
        """Retrieve a product by ID (case-insensitive) or raise ProductNotFoundError."""
        key = self._normalize_id(product_id)
        if key not in self._products:
            raise ProductNotFoundError(product_id.strip())
        return self._products[key]

    def remove(self, product_id: str) -> Product:
        """Remove and return a product by ID."""
        key = self._normalize_id(product_id)
        if key not in self._products:
            raise ProductNotFoundError(product_id.strip())
        return self._products.pop(key)

    def contains(self, product_id: str) -> bool:
        """Return True if a product with the given ID exists."""
        if not isinstance(product_id, str) or not product_id.strip():
            return False
        return product_id.strip().upper() in self._products

    def list_all(self) -> list[Product]:
        """Return a shallow list copy of all stored products."""
        return list(self._products.values())

    def clear(self) -> None:
        """Remove all products from the inventory."""
        self._products.clear()

    def replace_all(self, products: list[Product]) -> None:
        """Atomically validate and replace all inventory items."""
        staged: dict[str, Product] = {}
        for product in products:
            if not isinstance(product, Product):
                raise InvalidProductDataError("All items must be Product instances.")
            key = self._normalize_id(product.product_id)
            if key in staged:
                raise DuplicateProductError(product.product_id)
            staged[key] = product
        self._products = staged

    def __len__(self) -> int:
        return len(self._products)

    def __iter__(self) -> Iterator[Product]:
        return iter(self._products.values())

    def __contains__(self, product_id: object) -> bool:
        if not isinstance(product_id, str):
            return False
        return self.contains(product_id)
