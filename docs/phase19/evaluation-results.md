# Phase 19 evaluation results

Observed on 2026-11-23. No live model was installed or executed. Ollama and Gemma 3 4B were absent on Windows and on WSL `Ubuntu-26.04`. This file does not contain precision, recall, or F1 from a mock.

| Item | Result |
|---|---|
| Live model quality | 未測定 |
| Precision | 未測定 |
| Recall | 未測定 |
| F1 | 未測定 |
| Repaired normal cases | 0 |
| Defect cases available | ANG-001 through ANG-010 |
| Unrelated clean edits | CLEAN-001, CLEAN-002 |

`reports/phase19/summary.json` records the same unmeasured summary. Mock findings used by the unit tests are not copied here. A mock true positive is a harness check, not a review result.

The sample, once a live model exists, would still be ten defect cases. That would not be evidence that the review is ready for production. `operational_proof` stays false.

Automatic cause matching is not a paraphrase judge. A finding that names the right place but does not carry the content words of `expected_finding` stays in human review. Those held cases are not counted as detections and not counted as misses.
