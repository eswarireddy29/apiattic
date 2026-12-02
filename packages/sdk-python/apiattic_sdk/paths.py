"""Turn a JSON payload into a list of field paths.

This is the core of APIAttic. Everything downstream — counting, verdicts,
deprecation advice — is built on what this function returns.

Two rules it never breaks:

1. Values are never recorded. Only the addresses of values.
2. When it stops early, it says so. A caller must be able to tell the
   difference between "this response had no deeper fields" and "I stopped
   looking".
"""

from dataclasses import dataclass, field

DEFAULT_MAX_DEPTH = 8
DEFAULT_MAX_PATHS = 500
DEFAULT_MAX_ARRAY_ITEMS = 10


@dataclass
class ExtractionResult:
    """What one extraction produced, plus what it had to skip."""

    paths: list[str] = field(default_factory=list)
    depth_truncated: bool = False
    count_truncated: bool = False
    array_sampled: bool = False
    blocked_count: int = 0

    @property
    def complete(self) -> bool:
        """True only if nothing was cut short."""
        return not (self.depth_truncated or self.count_truncated or self.array_sampled)


def extract_paths(
    payload,
    max_depth: int = DEFAULT_MAX_DEPTH,
    max_paths: int = DEFAULT_MAX_PATHS,
    max_array_items: int = DEFAULT_MAX_ARRAY_ITEMS,
    blocked_keys: frozenset = frozenset(),
) -> ExtractionResult:
    """Return every field path in `payload`, with truncation flags.

    >>> extract_paths({"id": 1, "customer": {"name": "A"}}).paths
    ['customer.name', 'id']
    >>> extract_paths({"items": [{"sku": "X"}, {"sku": "Y"}]}).paths
    ['items[*].sku']
    """
    result = ExtractionResult()
    seen: set[str] = set()

    _walk(
        value=payload,
        prefix="",
        depth=0,
        seen=seen,
        result=result,
        max_depth=max_depth,
        max_paths=max_paths,
        max_array_items=max_array_items,
        blocked_keys=blocked_keys,
    )

    result.paths = sorted(seen)
    return result


def _record(
    prefix: str, seen: set[str], result: ExtractionResult, max_paths: int
) -> None:
    """Record one leaf path, respecting the path cap."""
    if not prefix:
        return
    if prefix in seen:
        return
    if len(seen) >= max_paths:
        result.count_truncated = True
        return
    seen.add(prefix)


def _walk(
    value,
    prefix: str,
    depth: int,
    seen: set[str],
    result: ExtractionResult,
    max_depth: int,
    max_paths: int,
    max_array_items: int,
    blocked_keys: frozenset,
) -> None:
    """Recursive worker. Mutates `seen` and `result` rather than returning."""
    if len(seen) >= max_paths:
        result.count_truncated = True
        return

    if depth > max_depth:
        result.depth_truncated = True
        _record(prefix, seen, result, max_paths)
        return

    if isinstance(value, dict) and value:
        for key, child in value.items():
            if key in blocked_keys:
                result.blocked_count += 1
                continue
            child_prefix = f"{prefix}.{key}" if prefix else str(key)
            _walk(
                child,
                child_prefix,
                depth + 1,
                seen,
                result,
                max_depth,
                max_paths,
                max_array_items,
                blocked_keys,
            )
        return

    if isinstance(value, list) and value:
        array_prefix = f"{prefix}[*]" if prefix else "[*]"
        if len(value) > max_array_items:
            result.array_sampled = True
        for item in value[:max_array_items]:
            _walk(
                item,
                array_prefix,
                depth + 1,
                seen,
                result,
                max_depth,
                max_paths,
                max_array_items,
                blocked_keys,
            )
        return

    # Anything else is a leaf: a string, number, boolean, null,
    # an empty dict or an empty list.
    _record(prefix, seen, result, max_paths)
