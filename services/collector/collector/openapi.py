"""Read an OpenAPI document and flatten it into declared field paths.

The output uses exactly the same path conventions as the observation engine in
Task 6 — dots for nested objects, `[*]` for arrays — and the same namespaces as
Task 7: `query.<name>` for query parameters, `body.<path>` for request bodies,
and unprefixed paths for response fields. Without that alignment, declared and
observed fields could never be compared.

Three things make spec parsing harder than it looks:
  - `$ref` indirection, which must be resolved
  - reference cycles, which must not hang the parser
  - `allOf` / `anyOf` / `oneOf`, where every branch must be collected, because
    a field missed here could later be deleted by mistake
"""

import hashlib
import json
from dataclasses import dataclass

import yaml

HTTP_METHODS = ("get", "post", "put", "patch", "delete", "head", "options")
JSON_CONTENT = "application/json"
MAX_SCHEMA_DEPTH = 8


@dataclass(frozen=True)
class SpecField:
    """One field the specification declares."""

    method: str
    route: str
    path: str
    deprecated: bool = False


def load_spec(raw: str | bytes | dict) -> dict:
    """Parse a specification from YAML, JSON, or an already-parsed dict.

    YAML is a superset of JSON, so one parser handles both formats.
    """
    if isinstance(raw, dict):
        return raw
    if isinstance(raw, bytes):
        raw = raw.decode("utf-8")
    parsed = yaml.safe_load(raw)
    if not isinstance(parsed, dict):
        raise ValueError("specification did not parse to an object")
    return parsed


def checksum(raw: str) -> str:
    """Fingerprint of the exact document text."""
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _resolve(node: dict, spec: dict) -> dict:
    """Follow a local $ref one level. Unknown or remote refs return {}."""
    reference = node.get("$ref")
    if not reference:
        return node
    if not reference.startswith("#/"):
        return {}  # remote references are not fetched
    target = spec
    for part in reference[2:].split("/"):
        if not isinstance(target, dict) or part not in target:
            return {}
        target = target[part]
    return target if isinstance(target, dict) else {}


def _schema_paths(
    schema: dict,
    spec: dict,
    prefix: str = "",
    depth: int = 0,
    visited: frozenset = frozenset(),
) -> set[str]:
    """Return every leaf path a schema declares."""
    if not isinstance(schema, dict) or depth > MAX_SCHEMA_DEPTH:
        return {prefix} if prefix else set()

    reference = schema.get("$ref")
    if reference:
        if reference in visited:
            return {prefix} if prefix else set()  # cycle: stop, record where
        return _schema_paths(
            _resolve(schema, spec), spec, prefix, depth + 1, visited | {reference}
        )

    paths: set[str] = set()

    # Combinators: collect every branch. Missing a field is worse than
    # listing one that only appears in some variants.
    for keyword in ("allOf", "anyOf", "oneOf"):
        for branch in schema.get(keyword, []) or []:
            paths |= _schema_paths(branch, spec, prefix, depth + 1, visited)

    properties = schema.get("properties")
    if isinstance(properties, dict) and properties:
        for name, child in properties.items():
            child_prefix = f"{prefix}.{name}" if prefix else str(name)
            paths |= _schema_paths(child, spec, child_prefix, depth + 1, visited)
        return paths

    items = schema.get("items")
    if isinstance(items, dict):
        array_prefix = f"{prefix}[*]" if prefix else "[*]"
        paths |= _schema_paths(items, spec, array_prefix, depth + 1, visited)
        return paths

    # A free-form map: its keys are not knowable from the spec.
    if schema.get("additionalProperties") and prefix:
        paths.add(prefix)
        return paths

    if paths:
        return paths
    return {prefix} if prefix else set()


def _json_schema(container: dict, spec: dict) -> dict | None:
    """Pull the application/json schema out of a requestBody or response."""
    container = _resolve(container, spec)
    content = container.get("content") or {}
    media = content.get(JSON_CONTENT)
    if not isinstance(media, dict):
        return None
    schema = media.get("schema")
    return schema if isinstance(schema, dict) else None


def flatten_spec(raw: str | bytes | dict) -> list[SpecField]:
    """Return every field the specification declares, as SpecField rows."""
    spec = load_spec(raw)
    declared: set[SpecField] = set()

    for route, path_item in (spec.get("paths") or {}).items():
        if not isinstance(path_item, dict):
            continue
        shared_parameters = path_item.get("parameters") or []

        for method in HTTP_METHODS:
            operation = path_item.get(method)
            if not isinstance(operation, dict):
                continue

            method_upper = method.upper()
            deprecated = bool(operation.get("deprecated", False))

            def record(path: str) -> None:
                declared.add(
                    SpecField(
                        method=method_upper,
                        route=route,
                        path=path,
                        deprecated=deprecated,
                    )
                )

            for parameter in list(shared_parameters) + list(
                operation.get("parameters") or []
            ):
                parameter = _resolve(parameter, spec)
                if parameter.get("in") == "query" and parameter.get("name"):
                    record(f"query.{parameter['name']}")

            request_schema = _json_schema(operation.get("requestBody") or {}, spec)
            if request_schema:
                for path in _schema_paths(request_schema, spec):
                    record(f"body.{path}")

            for status, response in (operation.get("responses") or {}).items():
                if not str(status).startswith("2"):
                    continue
                response_schema = _json_schema(response or {}, spec)
                if response_schema:
                    for path in _schema_paths(response_schema, spec):
                        record(path)

    return sorted(declared, key=lambda f: (f.route, f.method, f.path))


def store_spec(session, project_id: int, raw: str, source: str = "manual") -> dict:
    """Persist a specification and its declared fields.

    Loading the same document twice is a no-op: the checksum identifies it.
    """
    from sqlalchemy import select

    from collector.models import SpecField as SpecFieldRow
    from collector.models import SpecVersion

    digest = checksum(raw)

    existing = session.execute(
        select(SpecVersion.id).where(
            SpecVersion.project_id == project_id, SpecVersion.checksum == digest
        )
    ).scalar()
    if existing is not None:
        return {"status": "unchanged", "spec_version_id": existing, "fields": 0}

    version = SpecVersion(
        project_id=project_id, checksum=digest, source=source, raw=raw
    )
    session.add(version)
    session.flush()

    fields = flatten_spec(raw)
    session.add_all(
        [
            SpecFieldRow(
                spec_version_id=version.id,
                method=field.method,
                route=field.route,
                path=field.path,
                deprecated=field.deprecated,
            )
            for field in fields
        ]
    )

    return {"status": "stored", "spec_version_id": version.id, "fields": len(fields)}
