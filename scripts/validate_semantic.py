#!/usr/bin/env python
"""Validate the semantic sidecars in semantic/ (datasource-description#1).

Checks, for every semantic/<datasource_id>.yaml:
  1. It validates against semantic/schema.json.
  2. datasource_id matches the file name, and the referenced doc exists.
  3. Every variable name appears in a parameter table of that doc (first
     column of a markdown table, with any link markup stripped).
  4. Variable names are unique within the file.
  5. The resolved aggregation rules (profile from aggregation_profiles.yaml
     plus any per-variable override) never both allow and forbid an op.
  6. The file stays small enough to paste into agent context: a warning above
     4 KB, an error above 6 KB.

Usage: python scripts/validate_semantic.py [sidecar.yaml ...]
Exit status is non-zero if any check fails.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import yaml
from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parent.parent
SEMANTIC = ROOT / "semantic"
SCHEMA = SEMANTIC / "schema.json"
PROFILES = SEMANTIC / "aggregation_profiles.yaml"
NON_SIDECARS = {"aggregation_profiles.yaml"}

SOFT_LIMIT = 4096
HARD_LIMIT = 6144

_TAG = re.compile(r"<[^>]+>")
_TABLE_ROW = re.compile(r"^\|\s*(.+?)\s*\|")


def doc_table_names(doc: Path) -> set[str]:
    """Names in the first column of every markdown table in a doc."""
    names = set()
    for line in doc.read_text(encoding="utf-8").splitlines():
        m = _TABLE_ROW.match(line.strip())
        if not m:
            continue
        cell = _TAG.sub("", m.group(1)).strip().strip("`*")
        if cell and not set(cell) <= set("-: "):
            names.add(cell)
    return names


def variable_names(var: dict) -> list[str]:
    return [var["name"]] if "name" in var else list(var["names"])


def resolve_aggregation(var: dict, profiles: dict) -> dict[str, dict[str, set]]:
    """Profile rules for the variable's kind, with its overrides applied.

    Shared with consumers by contract: an override replaces a dimension's
    `allowed` and/or `forbidden` list wholesale; it does not merge.
    """
    profile = profiles[var["kind"]]
    out = {}
    for dim in ("time", "space"):
        rule = {k: set(v) for k, v in profile[dim].items()}
        for key, ops in (var.get("aggregation", {}).get(dim) or {}).items():
            rule[key] = set(ops)
        out[dim] = rule
    return out


def check_sidecar(path: Path, validator, profiles: dict) -> tuple[list, list]:
    errors: list[str] = []
    warnings: list[str] = []
    raw = path.read_bytes()
    size = len(raw)
    if size > HARD_LIMIT:
        errors.append(f"{size} bytes, over the {HARD_LIMIT}-byte limit")
    elif size > SOFT_LIMIT:
        warnings.append(f"{size} bytes, over the {SOFT_LIMIT}-byte target")

    try:
        data = yaml.safe_load(raw)
    except yaml.YAMLError as exc:
        return [f"invalid YAML: {exc}"], warnings

    for err in sorted(validator.iter_errors(data), key=lambda e: list(e.path)):
        where = "/".join(str(p) for p in err.path) or "(root)"
        errors.append(f"schema: {where}: {err.message}")
    if errors:
        return errors, warnings

    if data["datasource_id"] != path.stem:
        errors.append(
            f"datasource_id {data['datasource_id']!r} does not match file name"
        )

    doc = ROOT / data["doc"]
    table_names = doc_table_names(doc) if doc.exists() else None
    if table_names is None:
        errors.append(f"doc {data['doc']} not found")

    seen: set[str] = set()
    for var in data["variables"]:
        for name in variable_names(var):
            if name in seen:
                errors.append(f"variable {name!r} listed twice")
            seen.add(name)
            if table_names is not None and name not in table_names:
                errors.append(
                    f"variable {name!r} is not in a parameter table of {data['doc']}"
                )
        try:
            rules = resolve_aggregation(var, profiles)
        except KeyError:
            errors.append(f"unknown kind {var['kind']!r}")
            continue
        for dim, rule in rules.items():
            both = rule.get("allowed", set()) & rule.get("forbidden", set())
            if both:
                errors.append(
                    f"{variable_names(var)}: {dim} ops both allowed and forbidden: "
                    f"{sorted(both)}"
                )
    return errors, warnings


def check_profiles(profiles_doc: dict) -> list[str]:
    errors = []
    vocab = set(profiles_doc["ops"])
    schema_ops = set(
        json.loads(SCHEMA.read_text())["$defs"]["op"]["enum"]
    )
    if vocab != schema_ops:
        errors.append(
            f"op vocabulary differs from schema.json: {sorted(vocab ^ schema_ops)}"
        )
    for kind, profile in profiles_doc["profiles"].items():
        for dim in ("time", "space"):
            rule = profile.get(dim)
            if rule is None:
                errors.append(f"profile {kind}: missing {dim}")
                continue
            allowed, forbidden = set(rule["allowed"]), set(rule["forbidden"])
            if allowed & forbidden:
                errors.append(f"profile {kind}.{dim}: {sorted(allowed & forbidden)} in both")
            if (allowed | forbidden) - vocab:
                errors.append(f"profile {kind}.{dim}: unknown ops {sorted((allowed | forbidden) - vocab)}")
            if (allowed | forbidden) != vocab:
                errors.append(
                    f"profile {kind}.{dim}: unclassified ops {sorted(vocab - allowed - forbidden)}"
                )
    kinds = set(json.loads(SCHEMA.read_text())["$defs"]["variable"]["properties"]["kind"]["enum"])
    if kinds != set(profiles_doc["profiles"]):
        errors.append(f"profile names differ from schema kinds: {sorted(kinds ^ set(profiles_doc['profiles']))}")
    return errors


def main(argv: list[str]) -> int:
    schema = json.loads(SCHEMA.read_text())
    Draft202012Validator.check_schema(schema)
    validator = Draft202012Validator(schema)
    profiles_doc = yaml.safe_load(PROFILES.read_text())

    failed = False
    for err in check_profiles(profiles_doc):
        print(f"ERROR aggregation_profiles.yaml: {err}")
        failed = True

    paths = [Path(a) for a in argv] or sorted(
        p for p in SEMANTIC.glob("*.yaml") if p.name not in NON_SIDECARS
    )
    if not paths:
        print("No sidecars found.")
        return 1
    for path in paths:
        errors, warnings = check_sidecar(path, validator, profiles_doc["profiles"])
        for w in warnings:
            print(f"WARN  {path.name}: {w}")
        for e in errors:
            print(f"ERROR {path.name}: {e}")
        if errors:
            failed = True
        else:
            print(f"ok    {path.name}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
