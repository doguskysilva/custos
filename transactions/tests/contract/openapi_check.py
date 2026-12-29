"""Tolerant-reader checks of fraud-analyzer's OpenAPI document.

Every check returns a list of problems. An empty list means compatible.
Anything the checker does not recognise is a problem, never a pass.
"""

from typing import Any

from jsonschema import Draft202012Validator, FormatChecker

ANALYSES = "/analyses"
REF_PREFIX = "#/components/schemas/"

# Keywords the checker understands on a property. Anything else fails.
PROPERTY_KEYWORDS = {"type", "format", "enum", "title", "description"}
# Keywords the checker understands on a response object schema.
OBJECT_KEYWORDS = {"type", "properties", "required", "title", "description"}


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


def _operation(openapi: dict, path: str, method: str) -> dict:
    try:
        return openapi["paths"][path][method]
    except (KeyError, TypeError):
        raise ContractError(f"{method.upper()} {path} is not in the provider's API")


def _request_schema(openapi: dict) -> dict:
    operation = _operation(openapi, ANALYSES, "post")
    try:
        schema = operation["requestBody"]["content"]["application/json"]["schema"]
    except KeyError:
        raise ContractError("POST /analyses has no JSON request body")
    return resolve(schema, openapi.get("components", {}).get("schemas", {}))


def _response_schema(openapi: dict) -> dict:
    operation = _operation(openapi, ANALYSES, "post")
    try:
        schema = operation["responses"]["200"]["content"]["application/json"]["schema"]
    except KeyError:
        raise ContractError("POST /analyses has no 200 JSON response")
    return resolve(schema, openapi.get("components", {}).get("schemas", {}))


def request_problems(body: dict, openapi: dict) -> list[str]:
    """Problems that stop the provider from accepting this request body."""
    try:
        schema = _request_schema(openapi)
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


def response_problems(consumer: dict, openapi: dict) -> list[str]:
    """Problems that stop the consumer's response model reading the provider's answer.

    `consumer` is the consumer's JSON Schema, e.g. FraudAnalysisResponse.model_json_schema().
    """
    try:
        provider = _response_schema(openapi)
    except ContractError as exc:
        return [str(exc)]

    unknown = set(provider) - OBJECT_KEYWORDS - {"additionalProperties"}
    if unknown or provider.get("type") != "object":
        return [f"response schema is not a plain object: keywords {sorted(unknown)}"]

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
