"""Tests for validate_semantic.py: the CI check must fail on bad sidecars."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest
import yaml
from jsonschema import Draft202012Validator

sys.path.insert(0, str(Path(__file__).parent))
import validate_semantic as vs  # noqa: E402

PROFILES = yaml.safe_load(vs.PROFILES.read_text())["profiles"]
VALIDATOR = Draft202012Validator(json.loads(vs.SCHEMA.read_text()))
GOOD = vs.SEMANTIC / "oceanum_wave_gfs_nz_grid.yaml"


def _write(tmp_path: Path, data: dict, name: str | None = None) -> Path:
    path = tmp_path / f"{name or data['datasource_id']}.yaml"
    path.write_text(yaml.safe_dump(data, sort_keys=False))
    return path


def _good() -> dict:
    return yaml.safe_load(GOOD.read_text())


def test_repo_sidecars_pass():
    assert vs.main([]) == 0


def test_profiles_pass():
    assert vs.check_profiles(yaml.safe_load(vs.PROFILES.read_text())) == []


def test_unknown_variable_fails(tmp_path):
    data = _good()
    data["variables"].append({"name": "not_a_var", "long_name": "x", "units": "m", "kind": "state"})
    errors, _ = vs.check_sidecar(_write(tmp_path, data), VALIDATOR, PROFILES)
    assert any("not_a_var" in e for e in errors)


def test_missing_units_fails(tmp_path):
    data = _good()
    del data["variables"][0]["units"]
    errors, _ = vs.check_sidecar(_write(tmp_path, data), VALIDATOR, PROFILES)
    assert any("units" in e for e in errors)


def test_direction_needs_convention(tmp_path):
    data = _good()
    dpm = next(v for v in data["variables"] if v.get("name") == "dpm")
    del dpm["direction_convention"]
    errors, _ = vs.check_sidecar(_write(tmp_path, data), VALIDATOR, PROFILES)
    assert any("direction_convention" in e for e in errors)


def test_file_name_must_match_id(tmp_path):
    errors, _ = vs.check_sidecar(_write(tmp_path, _good(), name="other_id"), VALIDATOR, PROFILES)
    assert any("does not match" in e for e in errors)


def test_contradictory_override_fails(tmp_path):
    data = _good()
    data["variables"][0]["aggregation"] = {"time": {"allowed": ["sum"]}}
    errors, _ = vs.check_sidecar(_write(tmp_path, data), VALIDATOR, PROFILES)
    assert any("both allowed and forbidden" in e for e in errors)


def test_oversize_fails(tmp_path):
    data = _good()
    data["caveats"] = ["x" * 290] * 30
    errors, _ = vs.check_sidecar(_write(tmp_path, data), VALIDATOR, PROFILES)
    assert any("limit" in e for e in errors)


@pytest.mark.parametrize("var,dim,op", [("hs", "time", "sum"), ("dpm", "time", "mean"), ("dpm", "space", "mean")])
def test_forbidden_aggregations(var, dim, op):
    data = _good()
    v = next(x for x in data["variables"] if x.get("name") == var)
    assert op in vs.resolve_aggregation(v, PROFILES)[dim]["forbidden"]


def test_direction_allows_circular_mean_only_for_averaging():
    data = _good()
    v = next(x for x in data["variables"] if x.get("name") == "dpm")
    allowed = vs.resolve_aggregation(v, PROFILES)["time"]["allowed"]
    assert "circular_mean" in allowed and "mean" not in allowed
