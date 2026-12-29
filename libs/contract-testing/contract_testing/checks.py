"""Tolerant-reader checks of a provider against a consumer.

Each check returns a list of problems. An empty list means compatible.
Anything the checker does not recognise is a problem, never a pass.
"""

from collections.abc import Callable
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator, FormatChecker

from contract_testing.provider import load_asyncapi, load_openapi

JSON = "application/json"

# Keywords understood on a property. Anything else is a problem.
PROPERTY_KEYWORDS = {"type", "format", "enum", "title", "description"}
# Keywords understood on an object schema. The consumer's must not use
# additionalProperties, which would make it reject extra fields.
OBJECT_KEYWORDS = {"type", "properties", "required", "title", "description"}
PROVIDER_OBJECT_KEYWORDS = OBJECT_KEYWORDS | {"additionalProperties"}


class ContractError(Exception):
    """The provider document has a shape this checker cannot judge."""


def _pointer(document: dict, ref: str) -> Any:
    """Follow a local JSON pointer such as #/components/schemas/Name."""
    if not ref.startswith("#/"):
        raise ContractError(f"unsupported $ref {ref}")
    node: Any = document
    for part in ref[2:].split("/"):
        part = part.replace("~1", "/").replace("~0", "~")
        if not isinstance(node, dict) or part not in node:
            raise ContractError(f"cannot resolve {ref}")
        node = node[part]
    return node


def resolve(schema: Any, document: dict, seen: tuple = ()) -> Any:
    """Replace local $ref entries with what they point to, recursively."""
    if isinstance(schema, list):
        return [resolve(item, document, seen) for item in schema]
    if not isinstance(schema, dict):
        return schema
    if "$ref" in schema:
        ref = schema["$ref"]
        if set(schema) != {"$ref"}:
            raise ContractError(f"$ref with other keywords: {schema}")
        if ref in seen:
            raise ContractError(f"cyclic $ref {ref}")
        return resolve(_pointer(document, ref), document, seen + (ref,))
    return {key: resolve(value, document, seen) for key, value in schema.items()}


def _document(
    provider_dir: Path,
    document: dict | None,
    load: Callable[[Path], dict],
) -> dict:
    return document if document is not None else load(Path(provider_dir))


def object_problems(provider: dict, consumer: dict) -> list[str]:
    """Problems that stop a consumer object schema reading a provider object.

    Every field the consumer requires must be required by the provider too,
    with the same type and format. The provider's enum values must be a subset
    of the consumer's. Extra provider fields are fine.
    """
    unknown = set(provider) - PROVIDER_OBJECT_KEYWORDS
    if unknown or provider.get("type") != "object":
        return [f"schema is not a plain object: keywords {sorted(unknown)}"]

    unknown = set(consumer) - OBJECT_KEYWORDS
    if unknown or consumer.get("type") != "object":
        return [f"consumer schema is not a plain object: keywords {sorted(unknown)}"]

    properties = provider.get("properties", {})
    required = set(provider.get("required", []))
    problems = []
    for name in consumer.get("required", []):
        if name not in properties:
            problems.append(f"field {name!r} is missing")
            continue
        if name not in required:
            problems.append(f"field {name!r} is optional")
        problems.extend(
            _field_problems(name, consumer["properties"][name], properties[name])
        )
    return problems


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


def _operation(document: dict, method: str, path: str) -> dict:
    try:
        return document["paths"][path][method.lower()]
    except (KeyError, TypeError):
        raise ContractError(f"{method.upper()} {path} is not in the provider's API")


def _media_schema(document: dict, operation: dict, status: str | None) -> dict:
    """The resolved JSON schema of a request body or a response."""
    try:
        if status is None:
            media = operation["requestBody"]["content"][JSON]
        else:
            media = operation["responses"][status]["content"][JSON]
    except KeyError:
        where = "request body" if status is None else f"{status} response"
        raise ContractError(f"no JSON {where} for this operation")
    return resolve(media["schema"], document)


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
        doc = _document(provider_dir, document, load_openapi)
        schema = _media_schema(doc, _operation(doc, method, path), None)
    except ContractError as exc:
        return [str(exc)]

    validator = Draft202012Validator(schema, format_checker=FormatChecker())
    return [
        f"{'/'.join(str(p) for p in error.path) or 'body'}: {error.message}"
        for error in validator.iter_errors(body)
    ]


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
    Model.model_json_schema().
    """
    try:
        doc = _document(provider_dir, document, load_openapi)
        provider = _media_schema(doc, _operation(doc, method, path), status)
    except ContractError as exc:
        return [str(exc)]
    return object_problems(provider, consumer)


def message_problems(
    provider_dir: Path,
    channel: str,
    consumer: dict,
    *,
    document: dict | None = None,
) -> list[str]:
    """Problems that stop the consumer reading messages the provider publishes.

    The channel must have exactly one message, whose payload is checked like a
    response. `consumer` is the JSON Schema of the consumer's message model.
    """
    try:
        doc = _document(provider_dir, document, load_asyncapi)
        channels = doc.get("channels", {})
        if channel not in channels:
            raise ContractError(
                f"channel {channel!r} is not in the provider's AsyncAPI"
            )
        messages = channels[channel].get("messages", {})
        if len(messages) != 1:
            raise ContractError(f"channel {channel!r} must have exactly one message")
        message = resolve(next(iter(messages.values())), doc)
        if "payload" not in message:
            raise ContractError(f"channel {channel!r} message has no payload")
        provider = resolve(message["payload"], doc)
    except ContractError as exc:
        return [str(exc)]
    return object_problems(provider, consumer)
