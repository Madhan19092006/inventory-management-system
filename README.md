# Inventory Management System

A complete, object-oriented Python command-line application for managing retail and warehouse inventory. Built with zero third-party runtime dependencies, it demonstrates clean OOP architecture, custom exception handling, classic sorting/searching algorithms, atomic JSON/CSV persistence, and comprehensive unit testing with measured code coverage.

---

## Project Overview

The **Inventory Management System** tracks products across three concrete categories—**Electronics**, **Clothing**, and **Grocery**—using an extensible class hierarchy. It provides an interactive menu-driven CLI, validates all inputs at the domain boundary, prevents duplicate product IDs and negative stock levels, computes inventory valuations and low-stock reports, and safely persists data to JSON and CSV files.

---

## Features

- **Product Lifecycle Management**: Add, view, update, and delete products across multiple categories.
- **Stock Control**: Increase and decrease stock safely with positive-amount validation and insufficient-stock protection.
- **Duplicate Prevention**: Case-insensitive unique product ID enforcement across memory and file imports.
- **Search & Sorting Algorithms**:
  - Search by exact Product ID (`O(1)` dictionary lookup) or partial name (case-insensitive substring scan).
  - Stable **Merge Sort** (`O(n log n)`) by price, quantity, name, or ID (ascending or descending).
- **Analytics & Reporting**:
  - Total inventory valuation with per-category breakdown.
  - Low-stock report using per-product reorder thresholds or a custom threshold.
- **Safe File Persistence**:
  - Load inventory automatically from JSON (or optional CSV) on startup.
  - Atomic JSON save/export with metadata (`version`, `updated_at`, `count`, `products`).
  - Full CSV export and import reconstructing concrete subclasses polymorphically.
  - Graceful error handling for missing, empty, malformed, or corrupted files.
- **Interactive CLI**: Clean 11-option menu with tabular formatting and resilient input validation.

---

## OOP Concepts Used

| Concept | Implementation |
| --- | --- |
| **Abstraction** | `Product(ABC)` defines abstract properties/methods (`category`, `get_details()`, `get_handling_instructions()`, `_specific_to_dict()`, `_build_from_dict()`); `BaseStorage(ABC)` defines persistence contracts. |
| **Inheritance** | `Electronics`, `Clothing`, and `Grocery` extend `Product`, reusing common validation, valuation, and serialization logic. Custom exceptions extend `InventoryError`. |
| **Encapsulation** | Attributes are stored as private fields (`_product_id`, `_name`, `_price`, `_quantity`, `_products`) exposed via `@property` getters and validating setters (`product_id` is read-only). |
| **Polymorphism** | Each subclass provides distinct category behavior for `category`, `get_details()`, `get_handling_instructions()`, and `to_dict()`, and `Product.from_dict()` dynamically instantiates the matching subclass. |

### Architecture

```text
inventory-management-system/
├── README.md
├── pyproject.toml
├── .gitignore
├── src/
│   └── inventory/
│       ├── __init__.py      # Public package exports
│       ├── exceptions.py    # Custom exception hierarchy
│       ├── models.py        # Product, Electronics, Clothing, Grocery, Inventory
│       ├── manager.py       # InventoryManager & merge_sort_products
│       ├── storage.py       # BaseStorage & FileStorage (JSON/CSV)
│       └── main.py          # Interactive CLI & argparse entry point
├── tests/
│   ├── test_models.py       # Model, OOP, validation & Inventory tests
│   ├── test_manager.py      # CRUD, stock, search, sort, reports & CLI tests
│   └── test_storage.py      # JSON/CSV persistence & corruption tests
└── data/
    ├── sample_inventory.json
    └── sample_inventory.csv
```

### Custom Exceptions

- `InventoryError` — Base exception class.
- `ProductNotFoundError` — Requested product ID does not exist.
- `DuplicateProductError` — Attempted insertion of a duplicate product ID.
- `InvalidProductDataError` — Validation failure on product fields or operation inputs.
- `InsufficientStockError` — Stock reduction exceeds available quantity.
- `StorageError` — Missing, unreadable, corrupted, or invalid JSON/CSV storage files.

---

## Installation Instructions

Requires **Python 3.10+**.

```bash
# 1. Clone the repository
git clone <your-repo-url>
cd inventory-management-system

# 2. Create and activate a virtual environment
python -m venv .venv

# Windows (PowerShell)
.\.venv\Scripts\Activate.ps1

# macOS / Linux
source .venv/bin/activate

# 3. Install the package with development dependencies (pytest & pytest-cov)
pip install -e ".[dev]"
```

---

## Execution Instructions

Run the CLI using any of the following commands:

```bash
# Using the installed console script (loads data/sample_inventory.json)
inventory-cli

# Using Python module execution
python -m inventory.main

# Specify a custom JSON startup file
inventory-cli --json-file path/to/inventory.json

# Import initial inventory from a CSV file
inventory-cli --import-csv data/sample_inventory.csv
```

### Menu Options

```text
==============================================
       INVENTORY MANAGEMENT SYSTEM
==============================================
  1. Add Product
  2. View Products
  3. Search Product
  4. Update Stock
  5. Delete Product
  6. Sort Products
  7. Inventory Valuation
  8. Low Stock Report
  9. Export JSON
  10. Export CSV
  11. Exit
==============================================
```

> **Note:** Selecting `4. Update Stock` provides sub-options to increase stock, decrease stock, or update product name/price/reorder level.

---

## Example Output

```text
Loaded 9 product(s) from 'data/sample_inventory.json'.

--- Inventory Valuation ---
  Total Products (SKUs): 9
  Total Units in Stock : 153
  Low-Stock Items      : 3
  Total Inventory Value: $6,826.27

  Breakdown by Category:
    - Clothing    : $2,226.45
    - Electronics : $3,942.88
    - Grocery     : $656.94
```

*(Exact values are computed live from the loaded inventory file.)*

---

## Testing Instructions

Run the full test suite with coverage reporting:

```bash
pytest --cov=inventory --cov-report=term-missing
```

The project configures `fail_under = 80` in `pyproject.toml`, enforcing at least 80% measured branch+line coverage.

---

## License

This project is released under the MIT License.
