# Phase 19 normal-case evaluation

Observed on 2026-11-23. Each repair was read from Git objects in `fixtures/phase16/angular-ngrx` with `comparison=direct`, from the defect head to the repair head. No model ran. Precision, recall, and F1 stay 未測定.

## Context

`angular_context.status` is `partial` for every case. That is the existing lexical extractor, not a claim of full Angular analysis. Changed-line coverage is 1 and omitted changed lines are 0. Blocking warnings are empty. The head blob equals the baseline file, so the reviewed head is the baseline copy of that file. The base excerpt still shows the defect, because the parent is the defect commit. For CLEAN-006 the removed call `ofType(saveBeacon)` is a prefix of the restored `ofType(saveBeaconSuccess)`, so that shorter token remains inside the head text. The head blob is still the baseline file.

The default context follows the small fixture graph and puts 10 source files in `unit-1`. `prepare-review` therefore blocks with `too_many_files` and writes an empty prompt. The 3-file limit was not raised, and the unit was not split. The changed-file excerpts alone form a prompt that contains the restored text and none of the case id, the paired ANG id, the ground-truth title, or `expected_finding`. That narrower prompt is a test of the diff text. The default command does not send it.

| Case | Head symbol | Changed lines | Unit lines | Files in unit-1 | Blocking warnings | Default prompt |
|---|---|---|---|---|---|---|
| CLEAN-003 | `loadBeaconsEffect` | 1/1 | 191 | 10 | none | blocked, `too_many_files` |
| CLEAN-004 | `beaconReducer` | 9/9 | 253 | 10 | none | blocked, `too_many_files` |
| CLEAN-005 | `selectBeaconName` | 3/3 | 244 | 10 | none | blocked, `too_many_files` |
| CLEAN-006 | `navigateAfterSaveEffect` | 2/2 | 194 | 10 | none | blocked, `too_many_files` |
| CLEAN-007 | `saveBeaconEffect` | 2/2 | 208 | 10 | none | blocked, `too_many_files` |
| CLEAN-008 | `BeaconLedgerComponent.save` | 2/2 | 283 | 10 | none | blocked, `too_many_files` |
| CLEAN-009 | `BeaconLedgerComponent.choose` | 2/2 | 283 | 10 | none | blocked, `too_many_files` |
| CLEAN-010 | `saveBeaconEffect` | 2/2 | 208 | 10 | none | blocked, `too_many_files` |
| CLEAN-011 | `BeaconLedgerComponent.ngOnDestroy` | 6/6 | 279 | 10 | none | blocked, `too_many_files` |
| CLEAN-012 | `BeaconLedgerComponent.save` | 2/2 | 283 | 10 | none | blocked, `too_many_files` |

`case_context_sufficient` is true for these clean cases once the revisions match. That flag was not the pass condition. The pass condition was the parent commit, the single-file diff, the restored blob, coverage, the head excerpt, and the empty blocked prompt.

## Why `evaluate-context` is not the gate

For `case_kind` `clean`, `case_context_sufficient` is true when the base and head revisions match. Required context is empty, so that flag does not show that the restored effect, reducer, selector, or component text is present. Each repair was checked from the defect head to the repair head with `comparison=direct`:

- `comparison.base_commit` is the defect head and `comparison.head_commit` is the repair head
- changed-line coverage is 1 and changed lines omitted are 0
- the head excerpt for the restored file contains the baseline text and does not contain the removed defect text
- the first review unit is within the 2000-line budget
- blocking warnings are empty
- `review-input.md` does not contain the repair id, the ANG id, the ground-truth title, or `expected_finding`

`CLEAN-001` and `CLEAN-002` are not included in that table. They are not the repair pairs.

## Scoring still open

The distinction between a repair explanation and a false positive is specified in `normal-cases.md` and is not implemented. An unevaluated model run will not be treated as a clean pass.
