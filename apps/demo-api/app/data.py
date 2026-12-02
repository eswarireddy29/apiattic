"""In-memory data for the demo API.

Deliberately messy: nested objects, arrays, nullable fields, and several
"legacy" fields that no consumer should still be using. Those legacy fields are
the ones APIAttic must eventually flag as safe to remove.

State lives in module-level dicts, so it resets every time the server restarts
and is not safe for concurrent writes. That is acceptable for a development
fixture and is replaced by PostgreSQL in Task 10.
"""

CUSTOMERS = {
    1001: {
        "id": 1001,
        "name": "Asha Rao",
        "email": "asha@example.com",
        "phone": "+91-9000000001",
        "fax": None,
        "loyalty_tier": "gold",
        "address": {
            "line1": "12 MG Road",
            "line2": None,
            "city": "Pune",
            "state": "MH",
            "pin": "411001",
        },
    },
    1002: {
        "id": 1002,
        "name": "Vikram Shah",
        "email": "vikram@example.com",
        "phone": "+91-9000000002",
        "fax": None,
        "loyalty_tier": "silver",
        "address": {
            "line1": "88 Residency Road",
            "line2": "Flat 4B",
            "city": "Bengaluru",
            "state": "KA",
            "pin": "560025",
        },
    },
}

ORDERS = {
    5001: {
        "id": 5001,
        "status": "delivered",
        "total": 499.50,
        "currency": "INR",
        "paid": True,
        "coupon": None,
        "legacy_discount_code": "SUMMER05",
        "customer": CUSTOMERS[1001],
        "items": [
            {
                "sku": "TSHIRT-M",
                "qty": 2,
                "unit_price": 199.75,
                "legacy_catalog_id": "C-9931",
            },
            {
                "sku": "CAP-ONE",
                "qty": 1,
                "unit_price": 100.00,
                "legacy_catalog_id": "C-4410",
            },
        ],
        "shipping": {
            "courier": "BlueDart",
            "tracking": "BD1234567",
            "courier_code_old": "BD",
        },
        "created_at": "2026-11-20T10:15:00Z",
    },
    5002: {
        "id": 5002,
        "status": "processing",
        "total": 1250.00,
        "currency": "INR",
        "paid": False,
        "coupon": "WELCOME10",
        "legacy_discount_code": None,
        "customer": CUSTOMERS[1002],
        "items": [
            {
                "sku": "SHOES-9",
                "qty": 1,
                "unit_price": 1250.00,
                "legacy_catalog_id": "C-7782",
            }
        ],
        "shipping": {
            "courier": "Delhivery",
            "tracking": None,
            "courier_code_old": "DL",
        },
        "created_at": "2026-11-28T08:02:00Z",
    },
    5003: {
        "id": 5003,
        "status": "cancelled",
        "total": 320.00,
        "currency": "INR",
        "paid": False,
        "coupon": None,
        "legacy_discount_code": "WINTER20",
        "customer": CUSTOMERS[1001],
        "items": [
            {
                "sku": "MUG-STD",
                "qty": 4,
                "unit_price": 80.00,
                "legacy_catalog_id": "C-1120",
            }
        ],
        "shipping": {
            "courier": "IndiaPost",
            "tracking": None,
            "courier_code_old": "IP",
        },
        "created_at": "2026-11-29T16:40:00Z",
    },
}

_last_order_id = 5003


def next_order_id() -> int:
    """Return a fresh order id. Not thread-safe; development fixture only."""
    global _last_order_id
    _last_order_id += 1
    return _last_order_id
