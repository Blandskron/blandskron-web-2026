import json
from pathlib import Path

from jsonschema import Draft202012Validator


_SCHEMA = json.loads((Path(__file__).parent / "schemas" / "drafts.v1.schema.json").read_text(encoding="utf-8"))


def _definition_refs(schema):
    if isinstance(schema, dict):
        if "$ref" in schema:
            yield schema["$ref"].removeprefix("#/$defs/")
        for value in schema.values():
            yield from _definition_refs(value)
    elif isinstance(schema, list):
        for value in schema:
            yield from _definition_refs(value)


def schema_for(name):
    root = _SCHEMA["$defs"][name]
    definitions = {}
    pending = list(_definition_refs(root))
    while pending:
        reference = pending.pop()
        if reference not in definitions:
            definition = _SCHEMA["$defs"][reference]
            definitions[reference] = definition
            pending.extend(_definition_refs(definition))
    return {"$schema": _SCHEMA["$schema"], **root, "$defs": definitions}


def validator_for(name):
    return Draft202012Validator(schema_for(name), format_checker=Draft202012Validator.FORMAT_CHECKER)
