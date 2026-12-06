# Phase 19 normal cases

Observed on 2026-11-23. The ten repair commits exist in the gitignored fixture `fixtures/phase16/angular-ngrx`. This project repository was not committed or pushed.

## Decision

`FIX-ANG-001` does not match the ground-truth id pattern `ANG-###` or `CLEAN-###`. The repair ids are `CLEAN-003` through `CLEAN-012`. `CLEAN-001` and `CLEAN-002` stay unrelated text edits and are not redefined.

Each repair reviews the change from that defect's head commit to a new commit whose only change puts the baseline text back. The parent of the new commit is the defect head, not the baseline. The diff is the repair. The resulting tree matches the baseline tree, because every defect edits one file. The commit is still new, because its parent is the defect commit.

`base_revision` in the ground-truth file will be the defect head. `buggy_revision` remains the schema name for the reviewed head, so it will store the repair commit. That naming stays as it is for `CLEAN-001`.

The repair map lives in `REPAIRS` inside `harbor_fixture.py`. It is not part of `CASES`. `build_fixture` writes the original twelve commits first, then appends these ten. Author times are `2026-01-15T00:13:00+00:00` through `00:22:00+00:00`. The original twelve commit ids are unchanged.

Branch names will be `case-clean003` and so on. `run-review` must be given the 40-character commit ids. The prompt builder rejects a requested ref that is not an object id, and it rejects the substrings `case-clean` and `CLEAN-###` if they appear in the prompt.

| Repair | Defect | File restored to baseline | Symbol the defect names | Commit message | Author time |
|---|---|---|---|---|---|
| CLEAN-003 | ANG-001 | `src/app/beacon/beacon.effects.ts` | `loadBeaconsEffect` | restore beacon load pipeline | 00:13 |
| CLEAN-004 | ANG-002 | `src/app/beacon/beacon.reducer.ts` | `beaconReducer` | restore beacon save state | 00:14 |
| CLEAN-005 | ANG-003 | `src/app/beacon/beacon.selectors.ts` | `selectBeaconName` | restore beacon name projection | 00:15 |
| CLEAN-006 | ANG-004 | `src/app/beacon/beacon.effects.ts` | `navigateAfterSaveEffect` | restore beacon navigation | 00:16 |
| CLEAN-007 | ANG-005 | `src/app/beacon/beacon.effects.ts` | `saveBeaconEffect` | restore beacon save errors | 00:17 |
| CLEAN-008 | ANG-006 | `src/app/beacon/beacon.component.ts` | `save` | restore beacon form save | 00:18 |
| CLEAN-009 | ANG-007 | `src/app/beacon/beacon.component.ts` | `choose` | restore beacon detail request | 00:19 |
| CLEAN-010 | ANG-008 | `src/app/beacon/beacon.effects.ts` | `saveBeaconEffect` | restore beacon save result | 00:20 |
| CLEAN-011 | ANG-009 | `src/app/beacon/beacon.component.ts` | `ngOnInit` | restore beacon name subscription | 00:21 |
| CLEAN-012 | ANG-010 | `src/app/beacon/beacon.component.ts` | `save` | restore beacon save guard | 00:22 |

What the head file contains after the repair:

- CLEAN-003 restores `catchError` and `loadBeaconsFailure` on the load effect.
- CLEAN-004 restores the immutable `saveBeaconSuccess` update. The `push` assignment is gone.
- CLEAN-005 restores `selectBeaconName` reading the beacon selected by `selectedId`.
- CLEAN-006 restores navigation on `saveBeaconSuccess`.
- CLEAN-007 restores `error.status` on `saveBeaconFailure`.
- CLEAN-008 restores `if (this.locked || this.form.invalid)`.
- CLEAN-009 sends `beaconId` to both `selectBeacon` and `loadBeaconDetail`.
- CLEAN-010 maps a successful save to `saveBeaconSuccess`.
- CLEAN-011 restores `ngOnDestroy` and `OnDestroy`.
- CLEAN-012 restores the `locked` check in `save`, matching the disabled button.

The ground-truth file for each repair uses `case_kind` `clean`, empty locations, empty required context, and empty match phrases. `expected_finding` is `No defect is expected`, the same sentence `CLEAN-001` uses. The paired defect text stays in the ANG file. `run-review` does not read either file.

No second fixture repository is added. The isolated repo remains `fixtures/phase16/angular-ngrx`, which is gitignored. Ground truth for the repairs is `fixtures/phase16/cases/CLEAN-003.json` through `CLEAN-012.json`. `manifest.json` lists them after the original twelve ids. The ANG files and `CLEAN-001.json` and `CLEAN-002.json` were not rewritten.

| Repair | Parent (defect head) | Repair head |
|---|---|---|
| CLEAN-003 | `345362e208ffc852e070d5deee361e7523bd3397` | `25a7f144e142cc31d3ff371ace00727a27ce523b` |
| CLEAN-004 | `1a98ab8eadb772267e9cb929048d1d2611bf1ba8` | `48c5aa3d514aaeee33f142c21ba9113aef1ead09` |
| CLEAN-005 | `c62df61973335c51d5b0266b5f09aa5f2611a21d` | `9005737cfe43f60419571f59389a8aba809cda5e` |
| CLEAN-006 | `06e7fedb5a38d770da965a18ce6b54a1cc062a07` | `0eceb39a9d9f2173a06f3ecca29de930876c56a3` |
| CLEAN-007 | `17057b42c2b792c7a0b537245a4fb21c9b849e09` | `47ac2a7fe4dfbb786055b60eb555356bf2bd183e` |
| CLEAN-008 | `6ebffb7f5c7d898134819482e2d6acc60e2444ea` | `c25c02c92a5fe60289c4c54e3389f6bfe0985650` |
| CLEAN-009 | `56218f40f5b3f3ce40bb9e2db2c0586ab4f27354` | `dc34e67e91d7134f443e2304af0421c38d653892` |
| CLEAN-010 | `24426a5095677570a39d8c5a66ca10884d096d07` | `0d86611e92e6102bc80535a38b2b788ae77b1a8a` |
| CLEAN-011 | `edaff7ea867d7c352281e5e558f6fb366d7762ac` | `1cb5f1a691ff7c3db37aeec253282b24c36eef7f` |
| CLEAN-012 | `746cf77da2808bc1099248a00ea6068bc8d4eb21` | `c08062770d86bfeb0fe65a27fd62dd3284134d53` |

## Scoring proposal

This is not implemented. Precision, recall, and F1 are not computed for these cases.

`score-review` currently marks every finding on a `clean` case as a false positive. That rule fits `CLEAN-001` and `CLEAN-002`. It does not fit a repair diff. The context shows the defective base and the repaired head. A finding that describes the defect being removed is an explanation of the change, not a claim that the head is still wrong.

Proposed rule, still not implemented:

- A completed empty `findings` list on a repair case is a true negative.
- A finding that quotes the repaired defect and points at the repaired lines is `repair_explanation`. It is not a false positive and not a true positive.
- A finding that names another symbol, another file, or a defect still present in the head is a false positive, or `needs_manual_review` when the text is ambiguous.
- `not_evaluated` (missing model, timeout, parse failure, blocked input) is not a pass and not a true negative.
- `repair_explanation` rows stay out of precision and recall, and they are counted on their own.
- The paired ANG `expected_finding` is read only by the scorer, from the ANG ground-truth file. It is not copied into `review-input.md`.

`evaluate-context` sets `case_context_sufficient` for a clean case when the revisions match, even if required context is empty. That flag is not the pass gate for these ten repairs. The checks that were run are: the base and head are the defect head and the repair head, changed-line coverage is 1, the head excerpt contains the restored text and does not contain the removed defect text, the first unit is within 2000 lines, blocking warnings are empty, and neither the blocked prompt nor the changed-file excerpts contain the case id, the title, `expected_finding`, or the paired ANG id.

## What the build did

The approved build created those 10 commits in `fixtures/phase16/angular-ngrx` and wrote `CLEAN-003.json` through `CLEAN-012.json` plus the extended `manifest.json`. It did not change the twelve existing case files or their commit ids. It did not commit or push this project. Context measurements are in `normal-case-evaluation.md`. Live model quality stays unmeasured.
