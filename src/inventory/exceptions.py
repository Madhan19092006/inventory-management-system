"""Custom exception hierarchy for the Inventory Management System."""

from __future__ import annotations


class InventoryError(Exception):
    """Base exception for all inventory-related errors."""


class ProductNotFoundError(InventoryError):
    """Raised when a requested product cannot be found in the inventory."""

    def __init__(self, product_id: str, message: str | None = None) -> None:
        self.product_id = product_id
        super().__init__(message or f"Product with ID '{product_id}' was not found.")


class DuplicateProductError(InventoryError):
    """Raised when attempting to add a product with an existing ID."""

    def __init__(self, product_id: str, message: str | None = None) -> None:
        self.product_id = product_id
        super().__init__(message or f"Product with ID '{product_id}' already exists.")


class InvalidProductDataError(InventoryError):
    """Raised when product attributes or operation arguments fail validation."""


class InsufficientStockError(InventoryError):
    """Raised when attempting to remove more stock than is currently available."""

    def __init__(
        self,
        product_id: str,
        requested: int,
        available: int,
        message: str | None = None,
    ) -> None:
        self.product_id = product_id
        self.requested = requested
        self.available = available
        super().__init__(
            message
            or (
                f"Insufficient stock for product '{product_id}': "
                f"requested {requested}, available {available}."
            )
        )


class StorageError(InventoryError):
    """Raised when reading from or writing to persistent storage fails."""
