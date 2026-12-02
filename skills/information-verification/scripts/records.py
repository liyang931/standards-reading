"""Strict UTF-8 decoding and validation for the bundled JSON Schema keywords."""

from datetime import date
import json
from pathlib import Path
import re

SCHEMA_PATH = Path(__file__).resolve().parents[1] / 'schema' / 'evidence.schema.json'
from verification_core import read_json, validate


def validate_record(data, kind):
    definitions = read_json(SCHEMA_PATH.read_bytes())['$defs']
    errors = validate(data, definitions[kind], definitions)
    if errors:
        raise ValueError(f"{kind}: " + " | ".join(errors))
    return data
