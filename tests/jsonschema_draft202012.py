"""Stdlib-only JSON Schema Draft 2020-12 checker for keywords used by the hygiene package.

Static fixture / schema verification only. This module does not assert or prove
live host enforcement or live runtime activation.

Supported keywords: type, required, additionalProperties, properties, items,
const, enum. Annotation keywords $schema and title are ignored. Unknown
keywords fail closed. Boolean and integer stay distinct: isinstance(True, int)
is True in Python, so a bool is never accepted as an integer.
"""

from __future__ import annotations

from typing import Any

ANNOTATION_KEYWORDS = frozenset({"$schema", "title"})
VALIDATION_KEYWORDS = frozenset(
    {
        "type",
        "required",
        "additionalProperties",
        "properties",
        "items",
        "const",
        "enum",
    }
)
KNOWN_KEYWORDS = ANNOTATION_KEYWORDS | VALIDATION_KEYWORDS
JSON_TYPES = frozenset(
    {"object", "array", "string", "integer", "boolean", "null", "number"}
)


def json_equal(left: object, right: object) -> bool:
    """JSON equality. True is not 1, and False is not 0."""
    if isinstance(left, bool) or isinstance(right, bool):
        return type(left) is bool and type(right) is bool and left is right
    if left is None or right is None:
        return left is None and right is None
    if isinstance(left, (int, float)) and isinstance(right, (int, float)):
        return left == right
    if type(left) is not type(right):
        return False
    if isinstance(left, dict):
        if set(left) != set(right):
            return False
        return all(json_equal(left[key], right[key]) for key in left)
    if isinstance(left, list):
        if len(left) != len(right):
            return False
        return all(json_equal(a, b) for a, b in zip(left, right))
    return left == right


def _is_integer(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _is_number(value: object) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def instance_matches_type(value: object, type_name: str) -> bool:
    if type_name == "object":
        return isinstance(value, dict)
    if type_name == "array":
        return isinstance(value, list)
    if type_name == "string":
        return isinstance(value, str)
    if type_name == "integer":
        return _is_integer(value)
    if type_name == "boolean":
        return isinstance(value, bool)
    if type_name == "null":
        return value is None
    if type_name == "number":
        return _is_number(value)
    return False


def schema_keyword_errors(schema: object, path: str = "$") -> list[str]:
    """Fail closed when the schema uses a keyword this checker does not cover."""
    errors: list[str] = []
    if not isinstance(schema, dict):
        return [f"{path}: schema must be an object"]
    unknown = sorted(set(schema) - KNOWN_KEYWORDS)
    for key in unknown:
        errors.append(f"{path}: unsupported schema keyword {key}")
    type_decl = schema.get("type")
    if type_decl is not None:
        names = type_decl if isinstance(type_decl, list) else [type_decl]
        if not names or not all(isinstance(name, str) for name in names):
            errors.append(f"{path}: type must be a string or a list of strings")
        else:
            for name in names:
                if name not in JSON_TYPES:
                    errors.append(f"{path}: unknown type {name}")
    required = schema.get("required")
    if required is not None and (
        not isinstance(required, list) or not all(isinstance(item, str) for item in required)
    ):
        errors.append(f"{path}: required must be a list of strings")
    additional = schema.get("additionalProperties", True)
    if additional is not True and additional is not False:
        errors.append(f"{path}: additionalProperties must be a boolean in this checker")
    properties = schema.get("properties")
    if properties is not None:
        if not isinstance(properties, dict):
            errors.append(f"{path}: properties must be an object")
        else:
            for key, child in properties.items():
                errors.extend(schema_keyword_errors(child, f"{path}.properties.{key}"))
    items = schema.get("items")
    if items is not None:
        errors.extend(schema_keyword_errors(items, f"{path}.items"))
    enum = schema.get("enum")
    if enum is not None and not isinstance(enum, list):
        errors.append(f"{path}: enum must be a list")
    return errors


def validate(instance: object, schema: object, path: str = "$") -> list[str]:
    """Return fail-closed errors for one instance against one schema node."""
    errors = schema_keyword_errors(schema, path)
    if errors:
        return errors
    assert isinstance(schema, dict)
    type_decl = schema.get("type")
    if type_decl is not None:
        names = type_decl if isinstance(type_decl, list) else [type_decl]
        if not any(instance_matches_type(instance, name) for name in names):
            errors.append(f"{path}: expected type {type_decl!r}, got {type(instance).__name__}")
            return errors
    if "const" in schema and not json_equal(instance, schema["const"]):
        errors.append(f"{path}: value does not match const")
    if "enum" in schema:
        allowed = schema["enum"]
        if not any(json_equal(instance, item) for item in allowed):
            errors.append(f"{path}: value is not in enum")
    if isinstance(instance, dict) and (
        schema.get("type") == "object"
        or (isinstance(schema.get("type"), list) and "object" in schema["type"])
        or "properties" in schema
        or "required" in schema
        or "additionalProperties" in schema
    ):
        required = schema.get("required", [])
        for key in required:
            if key not in instance:
                errors.append(f"{path}: missing required field {key}")
        properties = schema.get("properties", {})
        additional = schema.get("additionalProperties", True)
        for key, value in instance.items():
            if key in properties:
                errors.extend(validate(value, properties[key], f"{path}.{key}"))
            elif additional is False:
                errors.append(f"{path}: unexpected extra property {key}")
    if isinstance(instance, list) and "items" in schema:
        item_schema = schema["items"]
        for index, item in enumerate(instance):
            errors.extend(validate(item, item_schema, f"{path}[{index}]"))
    return errors


def validate_or_raise(instance: object, schema: object) -> None:
    errors = validate(instance, schema)
    if errors:
        raise AssertionError(errors)
