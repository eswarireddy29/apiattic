"""Request body shapes for the demo API.

Pydantic validates incoming JSON against these classes. Anything that does not
fit is rejected with HTTP 422 before our code runs, so no endpoint has to
hand-write validation.
"""

from pydantic import BaseModel, Field


class ItemIn(BaseModel):
    """One line item in a new order."""

    sku: str = Field(min_length=1, max_length=40)
    qty: int = Field(ge=1, le=100)
    unit_price: float = Field(gt=0)


class OrderCreate(BaseModel):
    """Body of POST /orders."""

    customer_id: int
    items: list[ItemIn] = Field(min_length=1)


class AddressOut(BaseModel):
    line1: str
    line2: str | None = None
    city: str
    state: str
    pin: str


class CustomerOut(BaseModel):
    id: int
    name: str
    email: str
    phone: str
    fax: str | None = None
    loyalty_tier: str
    address: AddressOut


class ItemOut(BaseModel):
    sku: str
    qty: int
    unit_price: float
    legacy_catalog_id: str | None = None


class ShippingOut(BaseModel):
    courier: str | None = None
    tracking: str | None = None
    courier_code_old: str | None = None


class OrderOut(BaseModel):
    id: int
    status: str
    total: float
    currency: str
    paid: bool
    coupon: str | None = None
    legacy_discount_code: str | None = None
    customer: CustomerOut
    items: list[ItemOut]
    shipping: ShippingOut
    created_at: str
