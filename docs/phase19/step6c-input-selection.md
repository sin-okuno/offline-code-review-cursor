# Phase 19 Step 6C path selection

Observed on 2026-11-23 against `fixtures/phase16/angular-ngrx`, `comparison=direct`, depth 2. The 3-file limit and the 2000-line limit were not changed. `analyze` output is unchanged. Selection runs only when `prepare-review` or `run-review` is given `--max-paths`.

## Rule

The selector reads the existing depth-2 context. It does not read case ids, ground truth, or expected findings.

1. Git changed TypeScript and HTML files come first.
2. Confirmed edges fill the remaining slots: a service imported by a changed file, a component template, a selector reference, an action reference, then a TypeScript import. A selector module that imports a changed file ranks above a plain import.
3. An effect that `ofType`s an action the changed text `dispatch`es ranks above a reducer handling a different action.
4. When the changed span uses a service and a changed line names an action a reducer handles with `on(`, that reducer and a selector module that imports it outrank the service.
5. Each unit holds at most 3 paths and 2000 lines. Changed files beyond 3 paths continue in the next unit. The model still receives `unit-1` only.
6. Paths that do not fit are listed in `path-selection.json` with `path_budget`, `line_budget`, or `no_confirmed_relation`.

## Ten defect cases

All ten use one unit. Changed-line coverage is 1.0, required-context coverage is 1.0, `case_context_sufficient` is true, the Git revisions match, and blocking warnings are empty. The prompt is ready.

| Case | Paths | Lines | Selected files |
|---|---|---|---|
| ANG-001 | 3 | 85 | effects, reducer, service |
| ANG-002 | 3 | 64 | actions, reducer, selectors |
| ANG-003 | 3 | 109 | component, reducer, selectors |
| ANG-004 | 3 | 76 | effects, reducer, service |
| ANG-005 | 3 | 90 | effects, reducer, service |
| ANG-006 | 3 | 175 | component HTML, component, effects |
| ANG-007 | 3 | 175 | component HTML, component, effects |
| ANG-008 | 3 | 89 | effects, reducer, selectors |
| ANG-009 | 3 | 106 | component HTML, component, selectors |
| ANG-010 | 3 | 175 | component HTML, component, effects |

Depth 2 still extracts 10 paths before this selection. The omitted confirmed relations are recorded as `path_budget`. For ANG-008 the service is the omitted relation; the reducer and selector stay because the changed line names `saveBeaconSuccess`.

## Twenty-two input checks

CLEAN-001 through CLEAN-012 keep changed-line coverage 1.0, revision match, empty blocking warnings, and a ready prompt. Required context is `N/A` and `case_context_sufficient` is true from the revision match. CLEAN-001 uses 2 paths and 3 lines. The other clean cases use 3 paths and 64 to 175 lines. No case exceeds 3 paths or 2000 lines. No case needed a second unit, because every fixture diff is one file.

`evaluate-context` pass conditions were not changed.
