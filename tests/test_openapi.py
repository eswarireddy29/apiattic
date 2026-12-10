"""Tests for OpenAPI parsing. Most need no database."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "services" / "collector"))
sys.path.insert(0, str(ROOT / "apps" / "demo-api"))

from collector.openapi import checksum, flatten_spec, load_spec  # noqa: E402

JSON = "application/json"


def spec_with(schema, extra=None):
    doc = {
        "openapi": "3.1.0",
        "paths": {
            "/things": {
                "get": {"responses": {"200": {"content": {JSON: {"schema": schema}}}}}
            }
        },
    }
    if extra:
        doc.update(extra)
    return doc


def paths_of(doc):
    return {f.path for f in flatten_spec(doc)}


def obj(**props):
    return {"type": "object", "properties": props}


def test_load_spec_reads_yaml_and_json():
    assert load_spec('{"openapi": "3.1.0"}')["openapi"] == "3.1.0"
    assert load_spec("openapi: '3.1.0'")["openapi"] == "3.1.0"


def test_checksum_changes_with_one_character():
    assert checksum("a: 1") != checksum("a: 2")
    assert checksum("a: 1") == checksum("a: 1")


def test_flat_object_properties():
    assert paths_of(spec_with(obj(id={}, name={}))) == {"id", "name"}


def test_nested_objects_use_dots():
    assert paths_of(spec_with(obj(customer=obj(city={})))) == {"customer.city"}


def test_arrays_use_star():
    schema = obj(items={"type": "array", "items": obj(sku={})})
    assert paths_of(spec_with(schema)) == {"items[*].sku"}


def test_refs_are_resolved():
    extra = {"components": {"schemas": {"Thing": obj(id={})}}}
    doc = spec_with({"$ref": "#/components/schemas/Thing"}, extra)
    assert paths_of(doc) == {"id"}


def test_reference_cycles_do_not_hang():
    node = obj(
        name={},
        children={"type": "array", "items": {"$ref": "#/components/schemas/Node"}},
    )
    doc = spec_with(
        {"$ref": "#/components/schemas/Node"},
        {"components": {"schemas": {"Node": node}}},
    )
    found = paths_of(doc)
    assert "name" in found
    assert any(p.startswith("children") for p in found)


def test_all_branches_of_combinators_are_collected():
    doc = spec_with({"anyOf": [obj(a={}), obj(b={})]})
    assert paths_of(doc) == {"a", "b"}


def test_query_parameters_are_namespaced():
    doc = {
        "openapi": "3.1.0",
        "paths": {
            "/things": {
                "get": {
                    "parameters": [
                        {"name": "limit", "in": "query"},
                        {"name": "thing_id", "in": "path"},
                    ],
                    "responses": {"200": {}},
                }
            }
        },
    }
    assert paths_of(doc) == {"query.limit"}


def test_request_bodies_are_namespaced():
    doc = {
        "openapi": "3.1.0",
        "paths": {
            "/things": {
                "post": {
                    "requestBody": {"content": {JSON: {"schema": obj(sku={})}}},
                    "responses": {"201": {}},
                }
            }
        },
    }
    assert paths_of(doc) == {"body.sku"}


def test_error_responses_are_ignored():
    doc = {
        "openapi": "3.1.0",
        "paths": {
            "/things": {
                "get": {
                    "responses": {
                        "404": {"content": {JSON: {"schema": obj(detail={})}}}
                    }
                }
            }
        },
    }
    assert paths_of(doc) == set()


def test_deprecated_flag_is_carried_through():
    doc = {
        "openapi": "3.1.0",
        "paths": {
            "/old": {
                "get": {
                    "deprecated": True,
                    "responses": {"200": {"content": {JSON: {"schema": obj(id={})}}}},
                }
            }
        },
    }
    assert all(f.deprecated for f in flatten_spec(doc))


def test_against_the_real_demo_api_specification():
    from app.main import app

    by_route = {}
    for field in flatten_spec(app.openapi()):
        by_route.setdefault(field.route, set()).add(field.path)

    order = by_route["/orders/{order_id}"]
    assert "customer.address.city" in order
    assert "items[*].sku" in order
    assert "legacy_discount_code" in order
    assert "query.fields" in by_route["/orders"]
    # The list and customer endpoints are deliberately undeclared, so Task 18
    # has real drift to detect.
    assert "/customers/{customer_id}" not in by_route
