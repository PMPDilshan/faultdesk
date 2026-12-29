# Evidence

Captured on 29 December 2026 from a live AWS deployment in `ap-south-1` (Mumbai). Text files in
[`aws/`](aws) are unedited command output. All personal details in them are fabricated.

| Rubric item | Evidence |
|---|---|
| Automated cloud ML pipeline (10) | [Training run #3](https://github.com/PMPDilshan/faultdesk/actions/runs/52568352579), [SageMaker step results](aws/8-pipeline-steps.txt) |
| Registration gate and failure test (10) | [Run #4: corrupted labels rejected on AWS](https://github.com/PMPDilshan/faultdesk/actions/runs/52569909472), [step results](aws/8-pipeline-steps.txt), [local test](local-gate-test.txt) |
| Registry, versioning, approval (10) | [Two approved versions](aws/7-registry.txt), [run #5 registered version 2](https://github.com/PMPDilshan/faultdesk/actions/runs/52569996106) |
| Separate deployment workflow (10) | [Version 1 deployed](https://github.com/PMPDilshan/faultdesk/actions/runs/52572902271), [version 2 deployed](https://github.com/PMPDilshan/faultdesk/actions/runs/52573948668), [unapproved version blocked](https://github.com/PMPDilshan/faultdesk/actions/runs/52571638468) |
| Authenticated inference (7) | [403 unsigned, 200 signed, with model version](aws/1-inference.txt) |
| Rollback strategy (3) | [Technical decision note](../technical-decision-note_268325X.pdf), "Rollback target" in the [version 2 run](https://github.com/PMPDilshan/faultdesk/actions/runs/52573948668) |
| Foundation model integration (10) | [Handover note from Amazon Nova Lite](aws/1-inference.txt) |
| Output validation (8) | [CI runs](https://github.com/PMPDilshan/faultdesk/actions/workflows/ci.yml) of [`tests/test_app.py`](../../tests/test_app.py) (`test_validator_rejects`, `test_invalid_output_is_retried_once_then_replaced`) |
| PII handling (8) | [Masked ticket](aws/2-pii.txt), [Lambda logs without ticket text](aws/6-lambda-logs.txt) |
| Output safety and guardrails (8) | [Prompt attack blocked](aws/3-prompt-attack.txt), guardrail output tests in [`tests/test_app.py`](../../tests/test_app.py) |
| Dependency failure (6) | [Bedrock error, ticket still routed](aws/4-dependency-failure.txt), [restored](aws/5-restored.txt) |
| Demonstration (4) | Submitted on Moodle |

## Expected red marks in GitHub Actions

- **Deploy approved model #1** failed on purpose. It shows that a pending model cannot be deployed.
- **Train and register #2** was stopped by hand. It used a GPU instance, the only training type my new
  account allowed, and AWS had no capacity. Training then moved to a CPU Processing job.
