# FaultDesk: ticket routing and engineer handover on AWS

A small prototype for a broadband provider's service desk. A custom ML model on SageMaker selects
the team for each ticket. A managed foundation model on Bedrock writes a short handover note for
the engineer. If Bedrock fails or its output is unsafe, the ticket is still routed.

Coursework for CS5804 Advanced Deep Learning, MSc in Data Science and AI, University of Moratuwa.

![Architecture](docs/architecture.png)

| Document | Purpose |
|---|---|
| [PROPOSAL.md](PROPOSAL.md) | Use case, users, data and failure scenario |
| [Technical decision note](docs/technical-decision-note_268325X.pdf) | Decisions, release criteria, safety, rollback |
| [Evidence](docs/evidence/README.md) | Results for each rubric item |
| [Demo script](docs/demo-script.md) | Recording plan |
| [Model selection](docs/evidence/model-selection.md) | How the model was chosen |

## Test locally

Needs Python 3.13. No AWS account is used.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt -r requirements-dev.txt
pytest -q                          # safety, failure and release rules
bash scripts/local-gate-test.sh    # good model passes, corrupted model is rejected
bash scripts/container-test.sh     # optional, needs Docker
```

## Deploy

Use one Region throughout (developed in `ap-south-1`, Mumbai) and an account where you may create IAM roles.
The endpoint is billed for every hour it exists, so finish with [Clean up](#clean-up).

**1. Check access.** In Service Quotas, SageMaker, check that these are at least 1: `ml.t3.medium for
processing job usage` (training and evaluation) and `ml.t2.medium for endpoint usage`. To use another
type, set the repository variable `TRAINING_INSTANCE`, `EVALUATION_INSTANCE` or `SERVING_INSTANCE`.
Training runs as a SageMaker Processing job because new accounts have no quota for CPU training jobs.
The default Bedrock model, Amazon Nova Lite, uses the `apac.` inference profile, so choose a matching
profile if you deploy outside Asia Pacific.

**2. Push this repository to GitHub** with `main` as the default branch.

**3. Set up AWS once.** Open AWS CloudShell in your Region:

```bash
git clone https://github.com/OWNER/REPO && cd REPO
export AWS_REGION=ap-south-1
bash scripts/setup.sh OWNER/REPO
```

For a private repository, first set the subject yourself. Repositories created after 15 July 2026 use
`export OIDC_SUBJECT='repo:OWNER@OWNER_ID/REPO@REPO_ID:ref:refs/heads/main'`. Older ones use
`repo:OWNER/REPO:ref:refs/heads/main`.

**4. Add the three printed values** as GitHub repository *variables*. No secrets are needed.

**5. Train.** Run the **Train and register** workflow. Later pushes that change the model, data or
criteria start it automatically. Run it again with `corrupt_labels` ticked to see the cloud gate
reject a bad model. That run is green when the rejection happens as expected.

**6. Approve.**

```bash
bash scripts/registry.sh list
bash scripts/registry.sh approve MODEL_PACKAGE_ARN "Meets release criteria"
```

**7. Deploy.** Run **Deploy approved model** with that ARN. A pending ARN is refused.

**8. Send tickets** from CloudShell. Requests are signed with your AWS credentials.

```bash
python3 -c 'import boto3' || pip install --user boto3
python3 scripts/submit_ticket.py events/line-fault.json
python3 scripts/submit_ticket.py events/line-fault.json --unsigned     # HTTP 403
python3 scripts/submit_ticket.py events/security-with-pii.json
python3 scripts/submit_ticket.py events/prompt-attack.json
```

To use another Bedrock model, run `bash scripts/deploy-app.sh MODEL_ID`. The Lambda role allows
Claude Haiku and Amazon Nova models.

## Roll back

Run **Deploy approved model** with the earlier approved ARN. Each deployment prints it as "Rollback
target". The workflow checks approval again, updates the endpoint and confirms that the response
carries the earlier `modelVersion`.

## Clean up

Capture your evidence first, then run in CloudShell:

```bash
bash scripts/teardown.sh
```

The GitHub OIDC provider stays because other projects in the account may use it.

## Status values

| `handoverStatus` | Meaning |
|---|---|
| `OK` | Note passed validation and the output guardrail |
| `BLOCKED_INPUT`, `BLOCKED_OUTPUT` | Guardrail blocked the text; template note returned |
| `INVALID_OUTPUT` | Model output failed validation; template note returned |
| `UNAVAILABLE` | Bedrock error or timeout; template note returned |

Except for `OK`, `needsHumanReview` is always true. It is also true for low-confidence tickets.

## Reused code and contributions

This project starts from two MIT-licensed workshop repositories by Ravindu Fernando:
[sagemaker-ai-signal-to-action-workshop](https://github.com/rav94/sagemaker-ai-signal-to-action-workshop) and
[ai-signal-insight-action-workshop](https://github.com/rav94/ai-signal-insight-action-workshop).

| Part | Origin |
|---|---|
| `src/ml/serve.py`, `requirements.txt` | Reused, names changed |
| `Dockerfile`, `infra/endpoint.yaml`, most roles in `infra/platform.yaml` | Adapted |
| `scripts/pipeline_definition.py`, `src/ml/evaluate.py`, `src/ml/train.py`, `src/ml/dataset.py` | Adapted: new data and features, training as a Processing job, two-metric gate, shared criteria file, failure switch |
| `scripts/publish-images.sh` | Image build settings adapted |
| `data/tickets.csv`, `config/`, `scripts/gate.py`, `scripts/local-gate-test.sh` | New |
| `train.yml` and its own AWS role, `run_pipeline.py`, `deploy_approved.py` | New |
| `src/app/` (masking, guardrail handling, validation, fallback), `infra/app.yaml` | New; the Converse and guardrail approach follows the workshop |
| `tests/` | New |

AI assistance: Claude (Anthropic) was used to write code, tests, synthetic data and documentation.
<!-- Edit this statement so it is accurate for you and follows your module's AI-use policy. -->

## Limits

The dataset is small, synthetic and in English. The scores do not predict performance on real
tickets. Pattern-based masking can miss unusual formats, so the guardrail is a second layer, not a
guarantee. Sinhala, Tamil and code-mixed tickets are out of scope.
