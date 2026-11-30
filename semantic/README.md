# Semantic sidecars

Machine-readable meaning for Datamesh datasources, one file per datasource:
`semantic/<datasource_id>.yaml`. The prose descriptions in this repo tell
people what a dataset is; a sidecar tells an agent what it may compute with
it. Served to agents by the Datamesh MCP (oceanum-io/oceanum-mcp#43).

| File | Purpose |
|---|---|
| `schema.json` | JSON Schema (draft 2020-12) every sidecar validates against |
| `aggregation_profiles.yaml` | Permitted and forbidden aggregations per variable `kind`, per dimension. **Single source of truth**: consumers load it, never copy it |
| `<datasource_id>.yaml` | One sidecar |

## What a sidecar holds

Per datasource: `time_kind` (forecast, nowcast, hindcast, prediction, static),
`update_cadence`, forecast `cycles_utc` and `forecast_horizon`, `coverage`
(bbox, period or rolling archive), `caveats` the agent must surface, and a
`todo` list of anything that could not be confirmed.

Per variable (or per family, with `names`, for partitions such as
`phs0`..`phs3`): `long_name`, `units` (UDUNITS, required), CF `standard_name`,
`synonyms`, `valid_min`/`valid_max`, `direction_convention` (required for
directions), `vertical_datum`, and `kind`, which picks an aggregation profile.
A variable may override its profile with an `aggregation` block; an override
replaces that dimension's `allowed` or `forbidden` list.

Profiles:

| kind | Example | Time | Notes |
|---|---|---|---|
| `state` | hs, tps, depth | mean, min, max, std, median, quantile | `sum` forbidden: summed Hs is meaningless |
| `direction` | dpm, pdir1 | `circular_mean` only for averaging | arithmetic mean, extremes, linear interpolation forbidden |
| `vector_component` | xwnd, u_ts | as state | derive speed/direction from components |
| `static` | botl, dep | trivial | no time variation |
| `mask` | landmask | min/max (all/any), mean (fraction) | |

## Rules for writing one

- Take every value from the doc's tables or live Datamesh metadata
  (`get_datasource_info` or `oceanum.datamesh.Connector`). **Never invent a
  value.** If something can't be confirmed, leave it out and add a `todo`.
- `standard_name` only when it is a real CF standard name. Some Datamesh
  attributes carry non-CF names; omit those or use the doc's CF name and note
  the mismatch in `todo`.
- Units as Datamesh serves them (`m s-1`, not `m/s`; `1` for dimensionless).
- Every variable must appear in a parameter table of the doc named in `doc`.
- Aim for about 4 KB; the check fails above 6 KB. Group partition families
  with `names` and keep synonyms to the headline variables.

Validate locally:

```bash
pip install jsonschema pyyaml
python scripts/validate_semantic.py
```

CI (`.github/workflows/semantic.yml`) runs the same check on every push.

## Mapping onto Apache Ossie (formerly Open Semantic Interchange)

Checked at design time, not a dependency. Ossie/OSI targets BI semantic
models: datasets, fields, metrics and relationships, with room for vendor
extensions and AI-facing context. A sidecar maps onto it as one dataset whose
fields are the variables (`name`, `long_name` as description, `synonyms`).
What has no OSI equivalent today, and would travel as an extension block:
`units`, `standard_name`, `direction_convention`, `vertical_datum`, the
aggregation profiles (OSI has no notion of physical non-additivity), and the
forecast fields (`cycles_utc`, `forecast_horizon`). So an export is possible
and lossless only with an extension; nothing in this schema blocks it. Revisit
once the OSI spec settles.
