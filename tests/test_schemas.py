from decimal import Decimal

import pytest
from pydantic import ValidationError

from schemas import CartAdd, CustomerCreate, ProductCreate, ProductPatch


def test_product_name_is_trimmed():
    assert ProductCreate(name="  Mug ", price="199.50").name == "Mug"


@pytest.mark.parametrize("price", [0, -5, "10.999"])
def test_bad_prices_are_rejected(price):
    with pytest.raises(ValidationError):
        ProductCreate(name="Mug", price=price)


def test_blank_name_is_rejected():
    with pytest.raises(ValidationError):
        ProductCreate(name="   ", price=10)


def test_email_is_trimmed_and_lowercased():
    c = CustomerCreate(name="Asha", email="  ASHA@Example.COM ")
    assert c.email == "asha@example.com"


def test_invalid_email_and_phone_are_rejected():
    with pytest.raises(ValidationError):
        CustomerCreate(name="Asha", email="not-an-email")
    with pytest.raises(ValidationError):
        CustomerCreate(name="Asha", email="a@x.com", phone="abc")


@pytest.mark.parametrize("qty", [0, 100])
def test_quantity_out_of_range_is_rejected(qty):
    with pytest.raises(ValidationError):
        CartAdd(customer_id=1, product_id=1, quantity=qty)


def test_quantity_defaults_to_one():
    assert CartAdd(customer_id=1, product_id=1).quantity == 1


def test_patch_keeps_only_sent_fields():
    patch = ProductPatch(price="300")
    assert patch.model_dump(exclude_unset=True) == {"price": Decimal("300")}


def test_patch_rejects_null_name():
    with pytest.raises(ValidationError):
        ProductPatch(name=None)