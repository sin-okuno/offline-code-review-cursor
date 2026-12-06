# Phase 19 input limit

Observed on 2026-11-23. The 3-file limit was not changed.

## What `too_many_files` counts

`build_review_input` blocks unit `unit-1` when the number of distinct excerpt paths is greater than `MAX_INPUT_FILES` (3). The check is in `review_input.py`. It counts paths, not Markdown sections and not Git's changed-file count.

A base excerpt and a head excerpt of the same path are two Markdown sections and one source file. `source_files` in the block record is that unique path set. The physical diff for every ANG-001 through CLEAN-012 case is one path.

## Measured contexts

The fixture was read locally with `comparison=direct`. Depth 2 is the `analyze` default. Depth 0 keeps changed files only.

| Setting | Physical diff | Unique excerpt paths | Markdown sections | Prompt | Changed-line coverage | ANG required-context coverage |
|---|---|---|---|---|---|---|
| depth 2 | 1 | 10 | 11, or 10 for CLEAN-003 | `too_many_files` | 1.0, omitted 0 | 1.0 |
| depth 0 | 1 | 1 | 2, or 1 for CLEAN-003 | ready | 1.0, omitted 0 | 0.333 to 0.5 |

Depth 0 still contains the changed lines. It drops the other required symbols:

| Case | Missing at depth 0 |
|---|---|
| ANG-001 | `loadBeacons`, `beaconReducer` |
| ANG-002 | `selectBeacons` |
| ANG-003 | `selectedId`, `selectBeaconName` on the component |
| ANG-004 | `saveBeacon` |
| ANG-005 | `saveBeacon` |
| ANG-006 | `required` |
| ANG-007 | `loadBeaconDetailEffect` |
| ANG-008 | `saveBeaconSuccess`, `selectBeacons` |
| ANG-009 | `selectBeaconName` |
| ANG-010 | `disabled` |

CLEAN-001 through CLEAN-012 have no required context. Depth 0 keeps their changed lines and fits the prompt limit. That does not make depth 0 sufficient for the ten defect cases.

## Recommendation

Leave the limit at 3. Do not adopt depth 0 as the setting for a 22-case quality run, because every defect case loses required context.

Do not raise the limit to 10 in order to admit the depth-2 unit. That would send the whole fixture and would change the published 3-file contract. The required context itself is two or three paths. Step 6C adds an explicit `--max-paths 3` selector over this depth-2 context. The 3-file limit and the depth-2 output stay as measured here. The prompt builder still does not read ground truth.
