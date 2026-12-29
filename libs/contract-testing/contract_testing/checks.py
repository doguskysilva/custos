"""Tolerant-reader checks of one provider operation against a consumer.

Each check returns a list of problems. An empty list means compatible.
Anything the checker does not recognise is a problem, never a pass.
"""

from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator, FormatChecker

from contract_testing.provider import load_openapi

REF_PREFIX = "#/components/schemas/"
JSON = "application/json"

# Keywords understood on a property. Anything else is a problem.
PROPERTY_KEYWORDS = {"type", "format", "enum", "title", "description"}
# Keywords understood on an object schema. The consumer's must not use
# additionalProperties, which would make it reject extra fields.
OBJECT_KEYWORDS = {"type", "properties", "required", "title", "description"}
PROVIDER_OBJECT_KEYWORDS = OBJECT_KEYWORDS | {"additionalProperties"}


class ContractError(Exception):
    """The provider document has a shape this checker cannot judge."""


def resolve(schema: Any, components: dict, seen: tuple = ()) -> Any:
    """Replace local $ref entries with the components they point to."""
    if isinstance(schema, list):
        return [resolve(item, components, seen) for item in schema]
    if not isinstance(schema, dict):
        return schema
    if "$ref" in schema:
        ref = schema["$ref"]
        if set(schema) != {"$ref"} or not ref.startswith(REF_PREFIX):
            raise ContractError(f"unsupported $ref {schema}")
        name = ref[len(REF_PREFIX) :]
        if name in seen or name not in components:
            raise ContractError(f"cannot resolve {ref}")
        return resolve(components[name], components, seen + (name,))
    return {key: resolve(value, components, seen) for key, value in schema.items()}


def _document(provider_dir: Path, document: dict | None) -> dict:
    return document if document is not None else load_openapi(Path(provider_dir))


def _media_schema(operation: dict, status: str | None) -> dict:
    """The resolved JSON schema of a request body or a response."""
    try:
        if status is None:
            media = operation["requestBody"]["content"][JSON]
        else:
            media = operation["responses"][status]["content"][JSON]
    except KeyError:
        where = "request body" if status is None else f"{status} response"
        raise ContractError(f"no JSON {where} for this operation")
    return media["schema"]


def _operation(document: dict, method: str, path: str) -> tuple[dict, dict]:
    try:
        operation = document["paths"][path][method.lower()]
    except (KeyError, TypeError):
        raise ContractError(f"{method.upper()} {path} is not in the provider's API")
    components = document.get("components", {}).get("schemas", {})
    return operation, components


def request_problems(
    provider_dir: Path,
    method: str,
    path: str,
    body: dict,
    *,
    document: dict | None = None,
) -> list[str]:
    """Problems that stop the provider accepting this request body."""
    try:
        operation, components = _operation(
            _document(provider_dir, document), method, path
        )
        schema = resolve(_media_schema(operation, None), components)
    except ContractError as exc:
        return [str(exc)]

    validator = Draft202012Validator(schema, format_checker=FormatChecker())
    return [
        f"{'/'.join(str(p) for p in error.path) or 'body'}: {error.message}"
        for error in validator.iter_errors(body)
    ]


def _field_problems(name: str, consumer: dict, provider: dict) -> list[str]:
    unknown = set(provider) - PROPERTY_KEYWORDS
    if unknown:
        return [f"{name}: unsupported keywords in provider schema {sorted(unknown)}"]

    problems = []
    if provider.get("type") != consumer.get("type"):
        problems.append(
            f"{name}: type is {provider.get('type')!r}, "
            f"consumer needs {consumer.get('type')!r}"
        )
    if provider.get("format") != consumer.get("format"):
        problems.append(
            f"{name}: format is {provider.get('format')!r}, "
            f"consumer needs {consumer.get('format')!r}"
        )
    if "enum" in consumer:
        if "enum" not in provider:
            problems.append(f"{name}: provider does not limit values to an enum")
        else:
            extra = set(provider["enum"]) - set(consumer["enum"])
            if extra:
                problems.append(
                    f"{name}: provider can send unknown values {sorted(extra)}"
                )
    return problems


def response_problems(
    provider_dir: Path,
    method: str,
    path: str,
    consumer: dict,
    status: str = "200",
    *,
    document: dict | None = None,
) -> list[str]:
    """Problems that stop the consumer reading the provider's response.

    `consumer` is the JSON Schema of the consumer's response model, e.g.
    Model.model_json_schema(). Every field it requires must be required by the
    provider too, with the same type and format, and the provider's enum values
    must be a subset of the consumer's. Extra provider fields are fine.
    """
    try:
        operation, components = _operation(
            _document(provider_dir, document), method, path
        )
        provider = resolve(_media_schema(operation, status), components)
    except ContractError as exc:
        return [str(exc)]

    unknown = set(provider) - PROVIDER_OBJECT_KEYWORDS
    if unknown or provider.get("type") != "object":
        return [f"response is not a plain object: keywords {sorted(unknown)}"]

    unknown = set(consumer) - OBJECT_KEYWORDS
    if unknown or consumer.get("type") != "object":
        return [f"consumer schema is not a plain object: keywords {sorted(unknown)}"]

    properties = provider.get("properties", {})
    required = set(provider.get("required", []))
    problems = []
    for name in consumer.get("required", []):
        if name not in properties:
            problems.append(f"response field {name!r} is missing")
            continue
        if name not in required:
            problems.append(f"response field {name!r} is optional")
        problems.extend(
            _field_problems(name, consumer["properties"][name], properties[name])
        )
    return problems
