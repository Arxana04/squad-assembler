"""Validate the shipped JSON contracts using their restricted Draft 2020-12 vocabulary."""

from functools import lru_cache
import json
import os
from pathlib import Path
import tempfile


SCHEMAS = Path(__file__).resolve().parents[1] / "schemas"


class InputError(ValueError):
    """An input could not be interpreted as a supported contract."""


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise InputError(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def _reject_constant(value):
    raise InputError(f"unsupported number: {value}")


def decode_json(text):
    return json.loads(text, object_pairs_hook=_unique_object, parse_constant=_reject_constant)


def read_json(path):
    if path.stat().st_size > 32 * 1024 * 1024:
        raise InputError(f"JSON exceeds 32 MiB: {path.name}")
    with path.open(encoding="utf-8-sig") as stream:
        return decode_json(stream.read())


def write_json(path, data):
    """Atomically publish an output with permissions restricted to the current user."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(dir=path.parent, prefix=".squad-")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(data, stream, indent=2, ensure_ascii=False, allow_nan=False)
            stream.write("\n")
        os.replace(temporary, path)
    finally:
        Path(temporary).unlink(missing_ok=True)


@lru_cache(maxsize=16)
def _schema(contract):
    return read_json(SCHEMAS / f"{contract}.schema.json")


def validate(value, contract):
    import math
    import re

    schema = _schema(contract)
    types = {
        "object": lambda x: isinstance(x, dict),
        "array": lambda x: isinstance(x, list),
        "string": lambda x: isinstance(x, str),
        "integer": lambda x: type(x) is int,
        "number": lambda x: type(x) is int or (type(x) is float and math.isfinite(x)),
        "boolean": lambda x: type(x) is bool,
        "null": lambda x: x is None,
    }

    def check(item, rule, at):
        if "$ref" in rule:
            check(item, schema["$defs"][rule["$ref"].split("/")[-1]], at)
            return
        if "type" in rule:
            expected = rule["type"]
            expected = expected if isinstance(expected, list) else [expected]
            if not any(types[name](item) for name in expected):
                raise InputError(f"{at}: expected {' or '.join(expected)}")
        if "enum" in rule and item not in rule["enum"]:
            raise InputError(f"{at}: expected one of {rule['enum']}")
        if isinstance(item, dict):
            properties = rule.get("properties", {})
            missing = set(rule.get("required", [])) - item.keys()
            if missing:
                raise InputError(f"{at}: missing {', '.join(sorted(missing))}")
            for key, child in item.items():
                if key in properties:
                    check(child, properties[key], f"{at}.{key}")
                elif rule.get("additionalProperties") is False:
                    raise InputError(f"{at}: unknown field {key}")
                elif isinstance(rule.get("additionalProperties"), dict):
                    check(child, rule["additionalProperties"], f"{at}.{key}")
        elif isinstance(item, list):
            if not rule.get("minItems", 0) <= len(item) <= rule.get("maxItems", len(item)):
                raise InputError(f"{at}: invalid list size")
            if rule.get("uniqueItems"):
                fingerprints = {json.dumps(x, sort_keys=True) for x in item}
                if len(fingerprints) != len(item):
                    raise InputError(f"{at}: duplicate array items")
            if "items" in rule:
                for index, child in enumerate(item):
                    check(child, rule["items"], f"{at}[{index}]")
        elif isinstance(item, str):
            if not rule.get("minLength", 0) <= len(item) <= rule.get("maxLength", len(item)):
                raise InputError(f"{at}: invalid string length")
            if rule.get("pattern") and not re.search(rule["pattern"], item):
                raise InputError(f"{at}: string does not match required pattern")
        elif type(item) in (int, float):
            if item < rule.get("minimum", item) or item > rule.get("maximum", item):
                raise InputError(f"{at}: number outside permitted range")

    check(value, schema, contract)


def index_unique(items, key, name):
    indexed = {}
    for item in items:
        value = item[key]
        if value in indexed:
            raise InputError(f"duplicate {name}: {value}")
        indexed[value] = item
    return indexed
