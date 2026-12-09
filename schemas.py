from decimal import Decimal
from typing import Annotated

from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    StringConstraints,
    field_validator,
)

# ---------- Reusable field types ----------
Name200 = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Name100 = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Text100 = Annotated[str, StringConstraints(strip_whitespace=True, max_length=100)]
Url500 = Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)]
Phone = Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^\+?[0-9]{7,15}$")]
Price = Annotated[Decimal, Field(gt=0, max_digits=10, decimal_places=2)]
Quantity = Annotated[int, Field(ge=1, le=99)]


def clean_email(value):
    """Trim spaces and lowercase, so Asha@X.com and asha@x.com are the same person."""
    if isinstance(value, str):
        return value.strip().lower()
    return value


# ---------- Products ----------
class ProductCreate(BaseModel):
    name: Name200
    description: str | None = None
    price: Price
    image_url: Url500 | None = None
    category: Text100 | None = None


class ProductPatch(BaseModel):
    name: Name200 | None = None
    description: str | None = None
    price: Price | None = None
    image_url: Url500 | None = None
    category: Text100 | None = None

    @field_validator("name", "price")
    @classmethod
    def required_fields_cannot_be_null(cls, value):
        if value is None:
            raise ValueError("cannot be null")
        return value


class ProductOut(BaseModel):
    product_id: int
    name: str
    description: str | None
    price: Decimal
    image_url: str | None
    category: str | None

    model_config = ConfigDict(from_attributes=True)


# ---------- Customers ----------
class CustomerCreate(BaseModel):
    name: Name100
    email: EmailStr
    phone: Phone | None = None

    @field_validator("email", mode="before")
    @classmethod
    def normalize_email(cls, value):
        return clean_email(value)


class CustomerPatch(BaseModel):
    name: Name100 | None = None
    email: EmailStr | None = None
    phone: Phone | None = None

    @field_validator("email", mode="before")
    @classmethod
    def normalize_email(cls, value):
        return clean_email(value)

    @field_validator("name", "email")
    @classmethod
    def required_fields_cannot_be_null(cls, value):
        if value is None:
            raise ValueError("cannot be null")
        return value


class CustomerOut(BaseModel):
    customer_id: int
    name: str
    email: str
    phone: str | None

    model_config = ConfigDict(from_attributes=True)


# ---------- Cart ----------
class CartAdd(BaseModel):
    customer_id: int = Field(gt=0)
    product_id: int = Field(gt=0)
    quantity: Quantity = 1


class CartQuantityUpdate(BaseModel):
    quantity: Quantity


class CartItemOut(BaseModel):
    customer_id: int
    product_id: int
    quantity: int

    model_config = ConfigDict(from_attributes=True)


class CartLine(BaseModel):
    """One line of the readable cart view (built from a JOIN later)."""
    product_id: int
    product_name: str
    price: Decimal
    image_url: str | None
    quantity: int
    line_total: Decimal


class CartView(BaseModel):
    customer_id: int
    customer_name: str
    items: list[CartLine]
    item_count: int
    cart_total: Decimal