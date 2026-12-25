"""Unit tests for domain models, OOP principles, validation, and Inventory collection."""

from __future__ import annotations

from datetime import date

import pytest

from inventory.exceptions import (
    DuplicateProductError,
    InvalidProductDataError,
    ProductNotFoundError,
)
from inventory.models import Clothing, Electronics, Grocery, Inventory, Product


class TestProductAbstractionAndHierarchy:
    def test_cannot_instantiate_abstract_product(self) -> None:
        with pytest.raises(TypeError):
            Product("P-001", "Generic", 10.0, 5)  # type: ignore[abstract]

    def test_inheritance_and_polymorphism(self) -> None:
        items: list[Product] = [
            Electronics("EL-1", "Laptop", 999.99, 3, brand="TechCo", warranty_months=24),
            Clothing("CL-1", "Jacket", 79.5, 10, size="l", color="Blue", material="Wool"),
            Grocery("GR-1", "Pasta", 3.25, 20, expiry_date="2028-01-01", weight_kg=0.5, perishable=False),
        ]

        categories = [item.category for item in items]
        assert categories == ["Electronics", "Clothing", "Grocery"]

        details = [item.get_details() for item in items]
        assert "TechCo" in details[0]
        assert "Warranty: 24 mo" in details[0]
        assert "Size: L" in details[1]
        assert "Exp: 2028-01-01" in details[2]

        instructions = [item.get_handling_instructions() for item in items]
        assert len(set(instructions)) == 3

        for item in items:
            assert isinstance(item, Product)
            assert item.calculate_value() == round(item.price * item.quantity, 2)
            assert str(item).startswith(f"[{item.category}] {item.product_id}")
            assert item.product_id in repr(item)

    def test_round_trip_to_dict_and_from_dict(self) -> None:
        products: list[Product] = [
            Electronics("EL-10", "Monitor", 250.0, 7, brand="ViewMax", warranty_months=36),
            Clothing("CL-10", "Shirt", 30.0, 15, size="M", color="White", material="Linen"),
            Grocery("GR-10", "Milk", 4.5, 12, expiry_date="2027-02-01", weight_kg=1.0, perishable=True),
        ]
        for product in products:
            rebuilt = Product.from_dict(product.to_dict())
            assert type(rebuilt) is type(product)
            assert rebuilt == product

    def test_equality_with_non_product(self) -> None:
        item = Electronics("EL-1", "Mouse", 25.0, 10)
        assert (item == "not-a-product") is False


class TestProductValidationAndEncapsulation:
    def test_product_id_is_read_only(self) -> None:
        item = Electronics("EL-1", "Mouse", 25.0, 10)
        with pytest.raises(AttributeError):
            item.product_id = "EL-2"  # type: ignore[misc]

    @pytest.mark.parametrize("bad_id", ["", "   ", 123, None])
    def test_invalid_product_id(self, bad_id: object) -> None:
        with pytest.raises(InvalidProductDataError):
            Electronics(bad_id, "Mouse", 25.0, 10)  # type: ignore[arg-type]

    @pytest.mark.parametrize("bad_name", ["", "   ", 42])
    def test_invalid_name(self, bad_name: object) -> None:
        with pytest.raises(InvalidProductDataError):
            Electronics("EL-1", bad_name, 25.0, 10)  # type: ignore[arg-type]

    @pytest.mark.parametrize("bad_price", [0, -5.0, float("inf"), float("nan"), True, "10"])
    def test_invalid_price(self, bad_price: object) -> None:
        with pytest.raises(InvalidProductDataError):
            Electronics("EL-1", "Mouse", bad_price, 10)  # type: ignore[arg-type]

    @pytest.mark.parametrize("bad_qty", [-1, 1.5, True, "5"])
    def test_invalid_quantity(self, bad_qty: object) -> None:
        with pytest.raises(InvalidProductDataError):
            Electronics("EL-1", "Mouse", 25.0, bad_qty)  # type: ignore[arg-type]

    def test_invalid_reorder_level(self) -> None:
        with pytest.raises(InvalidProductDataError):
            Electronics("EL-1", "Mouse", 25.0, 10, reorder_level=-2)

    def test_electronics_validation(self) -> None:
        with pytest.raises(InvalidProductDataError):
            Electronics("EL-1", "Phone", 500.0, 2, brand=" ")
        with pytest.raises(InvalidProductDataError):
            Electronics("EL-1", "Phone", 500.0, 2, warranty_months=-6)

    def test_clothing_validation(self) -> None:
        with pytest.raises(InvalidProductDataError):
            Clothing("CL-1", "Cap", 15.0, 5, size="HUGE")
        with pytest.raises(InvalidProductDataError):
            Clothing("CL-1", "Cap", 15.0, 5, color="")
        with pytest.raises(InvalidProductDataError):
            Clothing("CL-1", "Cap", 15.0, 5, material=" ")

    def test_grocery_validation_and_expiry(self) -> None:
        with pytest.raises(InvalidProductDataError):
            Grocery("GR-1", "Yogurt", 3.5, 4, expiry_date="not-a-date")
        with pytest.raises(InvalidProductDataError):
            Grocery("GR-1", "Yogurt", 3.5, 4, expiry_date=20270101)  # type: ignore[arg-type]
        with pytest.raises(InvalidProductDataError):
            Grocery("GR-1", "Yogurt", 3.5, 4, weight_kg=-0.1)
        with pytest.raises(InvalidProductDataError):
            Grocery("GR-1", "Yogurt", 3.5, 4, weight_kg=float("nan"))
        with pytest.raises(InvalidProductDataError):
            Grocery("GR-1", "Yogurt", 3.5, 4, perishable="yes")  # type: ignore[arg-type]

        perishable = Grocery("GR-2", "Milk", 4.0, 5, expiry_date="2026-01-10", perishable=True)
        assert perishable.is_expired(as_of=date(2026, 1, 11)) is True
        assert perishable.is_expired(as_of=date(2026, 1, 10)) is False
        assert "Refrigerate" in perishable.get_handling_instructions()

        non_perishable = Grocery("GR-3", "Rice", 10.0, 5, expiry_date="", perishable=False)
        assert non_perishable.is_expired() is False
        assert "pantry" in non_perishable.get_handling_instructions()

    def test_from_dict_errors(self) -> None:
        with pytest.raises(InvalidProductDataError):
            Product.from_dict("bad")  # type: ignore[arg-type]
        with pytest.raises(InvalidProductDataError):
            Product.from_dict({"category": "Unknown", "product_id": "X"})
        with pytest.raises(InvalidProductDataError):
            Product.from_dict({"category": "Electronics", "product_id": "E1"})
        with pytest.raises(InvalidProductDataError):
            Product.from_dict({"category": "Clothing", "product_id": "C1"})
        with pytest.raises(InvalidProductDataError):
            Product.from_dict({"category": "Grocery", "product_id": "G1"})
        with pytest.raises(InvalidProductDataError):
            Product.from_dict(
                {
                    "category": "Grocery",
                    "product_id": "G1",
                    "name": "Bread",
                    "price": 3.0,
                    "quantity": 5,
                    "perishable": "invalid",
                }
            )


class TestInventoryCollection:
    def test_add_get_remove_and_dunders(self) -> None:
        e1 = Electronics("EL-1", "Tablet", 299.0, 5)
        c1 = Clothing("CL-1", "Scarf", 19.0, 12)
        inv = Inventory([e1, c1])

        assert len(inv) == 2
        assert "el-1" in inv
        assert "MISSING" not in inv
        assert 123 not in inv  # type: ignore[operator]
        assert inv.get("EL-1") is e1
        assert list(inv) == [e1, c1]

        removed = inv.remove("cl-1")
        assert removed is c1
        assert len(inv) == 1

        inv.clear()
        assert len(inv) == 0

    def test_duplicate_and_not_found_and_type_checks(self) -> None:
        inv = Inventory()
        inv.add(Electronics("EL-1", "Camera", 450.0, 2))

        with pytest.raises(DuplicateProductError):
            inv.add(Electronics("el-1", "Camera Duplicate", 450.0, 2))
        with pytest.raises(ProductNotFoundError):
            inv.get("NOPE")
        with pytest.raises(ProductNotFoundError):
            inv.remove("NOPE")
        with pytest.raises(InvalidProductDataError):
            inv.add("not-a-product")  # type: ignore[arg-type]
        with pytest.raises(InvalidProductDataError):
            inv.get(" ")

    def test_replace_all_is_atomic(self) -> None:
        orig = Electronics("EL-1", "Original", 100.0, 1)
        inv = Inventory([orig])

        with pytest.raises(DuplicateProductError):
            inv.replace_all(
                [
                    Electronics("EL-2", "New A", 50.0, 2),
                    Electronics("el-2", "New B", 60.0, 3),
                ]
            )
        assert inv.list_all() == [orig]

        with pytest.raises(InvalidProductDataError):
            inv.replace_all(["bad"])  # type: ignore[list-item]
        assert inv.list_all() == [orig]
