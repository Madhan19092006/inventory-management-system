"""Inventory Management System package."""

from inventory.exceptions import (
    DuplicateProductError,
    InsufficientStockError,
    InvalidProductDataError,
    InventoryError,
    ProductNotFoundError,
    StorageError,
)
from inventory.manager import InventoryManager, merge_sort_products
from inventory.models import Clothing, Electronics, Grocery, Inventory, Product
from inventory.storage import BaseStorage, FileStorage

__all__ = [
    "BaseStorage",
    "Clothing",
    "DuplicateProductError",
    "Electronics",
    "FileStorage",
    "Grocery",
    "InsufficientStockError",
    "InvalidProductDataError",
    "Inventory",
    "InventoryError",
    "InventoryManager",
    "Product",
    "ProductNotFoundError",
    "StorageError",
    "merge_sort_products",
]

__version__ = "1.0.0"
