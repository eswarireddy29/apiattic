"""Turn one observed request into usage signals.

A signal is one piece of evidence that a consumer touched a field, together
with how strong that evidence is:

    request  — the consumer named this field (query parameter, sparse fieldset,
               or request body). Strong evidence of intent.
    response — the API included this field in what it sent. Weak: it proves
               exposure, not consumption.

Keeping these apart is the whole point of APIAttic. A field exposed ten
thousand times and never requested is a deletion candidate; a tool that counts
only exposure would call it the most popular field in the system.
"""

import re
from dataclasses import dataclass, field

from apiattic_sdk.paths import extract_paths

REQUEST = "request"
RESPONSE = "response"

UNKNOWN_CLIENT = "unknown"
MAX_CLIENT_ID_LENGTH = 64
CLIENT_ID_PATTERN = re.compile(r"^[a-z0-9][a-z0-9._\-]*$")


@dataclass(frozen=True)
class Signal:
    """One piece of evidence about one field, from one request."""

    client_id: str
    method: str
    route: str
    path: str
    signal_type: str
    source: str


@dataclass
class SignalSet:
    """All signals from one request, plus whether anything was truncated."""

    signals: list[Signal] = field(default_factory=list)
    complete: bool = True


def normalise_client_id(raw: str | None) -> str:
    """Return a safe, bounded client id, or "unknown".

    The header is written by someone else's program, so it is untrusted:
    lowercase it, trim it, bound its length and allow only safe characters.
    """
    if raw is None:
        return UNKNOWN_CLIENT
    cleaned = raw.strip().lower()
    if not cleaned or len(cleaned) > MAX_CLIENT_ID_LENGTH:
        return UNKNOWN_CLIENT
    if not CLIENT_ID_PATTERN.match(cleaned):
        return UNKNOWN_CLIENT
    return cleaned


def parse_fields_parameter(value: str | None) -> list[str]:
    """Split a sparse-fieldset value into field names, in order, deduplicated.

    >>> parse_fields_parameter("id, total ,id,")
    ['id', 'total']
    """
    if not value:
        return []
    names: list[str] = []
    for raw_name in value.split(","):
        name = raw_name.strip()
        if name and name not in names:
            names.append(name)
    return names


def build_signals(
    client_id: str | None,
    method: str,
    route: str,
    query_params: dict | None = None,
    request_body=None,
    response_body=None,
    fields_parameter: str = "fields",
    blocked_keys: frozenset = frozenset(),
) -> SignalSet:
    """Produce every signal for one observed request."""
    client = normalise_client_id(client_id)
    result = SignalSet()
    already_added: set[tuple[str, str, str]] = set()

    def add(path: str, signal_type: str, source: str) -> None:
        key = (path, signal_type, source)
        if key in already_added:
            return
        already_added.add(key)
        result.signals.append(
            Signal(
                client_id=client,
                method=method.upper(),
                route=route,
                path=path,
                signal_type=signal_type,
                source=source,
            )
        )

    for name, value in (query_params or {}).items():
        add(f"query.{name}", REQUEST, "query")
        if name == fields_parameter:
            for requested_field in parse_fields_parameter(value):
                add(requested_field, REQUEST, "fields")

    if request_body is not None:
        extracted = extract_paths(request_body, blocked_keys=blocked_keys)
        result.complete = result.complete and extracted.complete
        for path in extracted.paths:
            add(f"body.{path}", REQUEST, "body")

    if response_body is not None:
        extracted = extract_paths(response_body, blocked_keys=blocked_keys)
        result.complete = result.complete and extracted.complete
        for path in extracted.paths:
            add(path, RESPONSE, "payload")

    return result
