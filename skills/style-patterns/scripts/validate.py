#!/usr/bin/env python3
"""Check the YAML files of this skill against their schema.

    python3 validate.py FILE.yaml [FILE.yaml ...]

A file with a `format` key is a format file, otherwise a style file.
Prints OK or each error with its place; exits 1 on any error.
"""
import json
import sys
from pathlib import Path

import jsonschema
import yaml
from referencing import Registry, Resource

here = Path(__file__).resolve().parent.parent / "schemas"
if len(sys.argv) < 2:
    sys.exit(__doc__)

schemas = {n: json.load(open(here / f"{n}.schema.json")) for n in ("style", "format")}
registry = Registry().with_resources(
    (f"{n}.schema.json", Resource.from_contents(s)) for n, s in schemas.items())

bad = 0
for f in sys.argv[1:]:
    # Dates read as date objects; the schema wants text.
    data = json.loads(json.dumps(yaml.safe_load(open(f)), default=str))
    kind = "format" if isinstance(data, dict) and "format" in data else "style"
    validator = jsonschema.Draft202012Validator(schemas[kind], registry=registry)
    errors = list(validator.iter_errors(data))
    if not errors:
        print(f"OK  {f} ({kind})")
    for e in errors:
        bad += 1
        place = "/".join(str(p) for p in e.absolute_path) or "(top)"
        print(f"ERR {f} ({kind}) {place}: {e.message}")
sys.exit(1 if bad else 0)
