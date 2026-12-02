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
