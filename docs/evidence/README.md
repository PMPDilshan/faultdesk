# Evidence

Add screenshots to this folder and link them here. Hide your account ID if you prefer.
A row is complete only when its link opens a real result from your own AWS account.

| Rubric item | What to capture | Link |
|---|---|---|
| Automated cloud ML pipeline (10) | Green **Train and register** run and its SageMaker execution steps | TODO |
| Registration gate and failure test (10) | [Local test output](local-gate-test.txt). Also a **Train and register** run with `corrupt_labels` ticked | Local: done. Cloud: TODO |
| Registry, versioning, approval (10) | `registry.sh list` showing two versions, before and after approval | TODO |
| Separate deployment workflow (10) | **Deploy approved model** run, plus one blocked run using a pending ARN | TODO |
| Authenticated inference (7) | `submit_ticket.py` signed (200) and `--unsigned` (403), showing `modelVersion` | TODO |
| Rollback strategy (3) | [Technical decision note](../technical-decision-note.pdf) and the "Rollback target" line in a deploy run | Note: done. Run: TODO |
| Foundation model integration (10) | Response with `handoverStatus: OK` | TODO |
| Output validation (8) | CI test run (`test_validator_rejects`, `test_invalid_output...`) | TODO |
| PII handling (8) | `security-with-pii.json` response with `maskedBeforeProcessing`, and the CloudWatch log line | TODO |
| Output safety and guardrails (8) | `prompt-attack.json` response with `BLOCKED_INPUT`, and the guardrail page in the console | TODO |
| Dependency failure (6) | Response with `handoverStatus: UNAVAILABLE` and a correct queue | TODO |
| Clean-up | `teardown.sh` output ending in an empty endpoint list | TODO |
