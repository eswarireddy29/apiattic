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
    return len(data)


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
    current = data
    for key in keys:
        if not isinstance(current, dict) or key not in current:
            return None
        current = current[key]
    return current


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
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, (int, float)):
        return "number"
    if isinstance(value, str):
        return "string"
    if isinstance(value, dict):
        return "object"
    if isinstance(value, list):
        return "array"
    return "unknown"


def flatten_keys(data: dict, prefix: str = "") -> list[str]:
    """Return every leaf path in a nested dict, dot-separated.

    Rules for this exercise:
    - Recurse into dict values only. Lists are NOT handled yet (Task 6).
    - An empty dict counts as a leaf, so {"a": {}} gives ["a"].

    >>> sorted(flatten_keys({"id": 1, "customer": {"name": "A"}}))
    ['customer.name', 'id']
    """
    paths = []
    for key, value in data.items():
        path = f"{prefix}.{key}" if prefix else key
        if isinstance(value, dict) and value:
            paths.extend(flatten_keys(value, path))
        else:
            paths.append(path)
    return paths


def parse_query_string(query: str) -> dict:
    """Turn a query string into a dict.

    - An empty string returns an empty dict.
    - Split each pair on the FIRST "=" only, so "a=b=c" gives {"a": "b=c"}.
    - A pair with no "=" is ignored.

    >>> parse_query_string("fields=id,total&page=2")
    {'fields': 'id,total', 'page': '2'}
    """
    if not query:
        return {}
    result = {}
    for pair in query.split("&"):
        parts = pair.split("=", 1)
        if len(parts) < 2:
            continue
        key, value = parts
        result[key] = value
    return result


def classify_status(code: int) -> str:
    """Return the HTTP status family for `code`.

    One of: "informational", "success", "redirect", "client_error",
    "server_error". Anything outside 100-599 returns "unknown".

    >>> classify_status(404)
    'client_error'
    """
    family = code // 100
    if family == 1:
        return "informational"
    if family == 2:
        return "success"
    if family == 3:
        return "redirect"
    if family == 4:
        return "client_error"
    if family == 5:
        return "server_error"
    return "unknown"
