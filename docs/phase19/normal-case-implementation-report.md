# Phase 19 normal-case implementation

Observed on 2026-11-23. The ten repair commits were created in `fixtures/phase16/angular-ngrx` only. This project stayed at `0c2445ed83beef5af26960170e2aeaa18a4855d3`. No `git push` was run.

## What changed

`build_fixture` still writes the original twelve commits first. It then checks out each defect head, writes that case's baseline file back, and commits the repair. The parent is the defect head. The diff is that one path. The repair tree matches the baseline tree because each defect edits one file.

`fixtures/phase16/cases/manifest.json` now appends `CLEAN-003` through `CLEAN-012`. The new JSON files are clean cases: empty locations, empty required context, empty match phrases, and `expected_finding` of `No defect is expected`. The paired ANG id is not stored in those files. `run-review` does not read them.

`tests/evaluation/test_repair_specs.py` rebuilds the fixture in a temporary directory and checks the parent, the single-file diff, the restored blob, changed-line coverage, the head excerpt, and the review prompt. The default unit has 10 files, so `build_review_input` blocks with an empty prompt. The changed-file excerpts are checked separately and contain no answer labels.

## What did not change

- ANG-001 through ANG-010 ground-truth files and their commit ids
- CLEAN-001 and CLEAN-002
- `score-review` behavior
- `reports/phase19/summary.json`, which still says the live measurement is unmeasured
- Previously uncommitted Phase 19 files, which were left in place

## Tests

```text
$env:PYTHONPATH = "src"
python -m unittest discover -s tests
```

Observed: `Ran 182 tests in 236.686s` and `OK`. Stderr lines about a missing JSON file, an invalid JSON file, and validation output are the expected CLI error tests. The fixture tests rebuild in a temporary directory. They do not commit this project.
