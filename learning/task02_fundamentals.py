"""Task 2 — Python, HTTP and JSON fundamentals.

Six small functions. Each one is a miniature of something the APIAttic SDK will
do for real in a later task. Replace every `raise NotImplementedError` with a
working implementation until `pytest -q` is fully green.
"""


def count_fields(data: dict) -> int:
    """Return how many keys exist at the TOP level of `data` only.

    Nested keys are not counted here.

    >>> count_fields({"id": 1, "customer": {"name": "A", "city": "B"}})
    2
    """
    raise NotImplementedError


def get_nested(data: dict, keys: list[str]):
    """Walk `data` following `keys` in order and return the value found.

    Return None if any key is missing, or if a value along the way is not a
    dict so the walk cannot continue.

    >>> get_nested({"customer": {"address": {"city": "Pune"}}},
    ...            ["customer", "address", "city"])
    'Pune'
    >>> get_nested({"customer": {}}, ["customer", "address"]) is None
    True
    """
    raise NotImplementedError


def describe_type(value) -> str:
    """Return the JSON type name of a Python value.

    One of: "object", "array", "string", "number", "boolean", "null".
    Anything else returns "unknown".

    Careful: in Python, bool is a subclass of int. Check bool BEFORE number.

    >>> describe_type({"a": 1})
    'object'
    >>> describe_type(True)
    'boolean'
    """
    raise NotImplementedError


def flatten_keys(data: dict, prefix: str = "") -> list[str]:
    """Return every leaf path in a nested dict, dot-separated.

    Rules for this exercise:
    - Recurse into dict values only. Lists are NOT handled yet (Task 6).
    - An empty dict counts as a leaf, so {"a": {}} gives ["a"].

    >>> sorted(flatten_keys({"id": 1, "customer": {"name": "A"}}))
    ['customer.name', 'id']
    """
    raise NotImplementedError


def parse_query_string(query: str) -> dict:
    """Turn a query string into a dict.

    - An empty string returns an empty dict.
    - Split each pair on the FIRST "=" only, so "a=b=c" gives {"a": "b=c"}.
    - A pair with no "=" is ignored.

    >>> parse_query_string("fields=id,total&page=2")
    {'fields': 'id,total', 'page': '2'}
    """
    raise NotImplementedError


def classify_status(code: int) -> str:
    """Return the HTTP status family for `code`.

    One of: "informational", "success", "redirect", "client_error",
    "server_error". Anything outside 100-599 returns "unknown".

    >>> classify_status(404)
    'client_error'
    """
    raise NotImplementedError
