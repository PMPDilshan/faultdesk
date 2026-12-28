# Demonstration script (target 4:30, limit 5:00)

Before recording: a model is approved and deployed, `docs/evidence` is open, AWS CloudShell is in
the repo folder at a large font size, and account IDs or emails you do not want to show are hidden.
Run every command once beforehand so Lambda is warm. Say it in your own words.

| Time | Show | Say |
|---|---|---|
| 0:00 | `docs/architecture.png` | FaultDesk routes broadband tickets. My ML model picks the queue. A foundation model writes the engineer's note and cannot change the queue. |
| 0:30 | **Train and register** run, then SageMaker steps | A push builds the images and runs train, evaluate and gate. A model needs macro F1 of 0.70 and security recall of 0.80 to be registered. |
| 1:00 | The `corrupt_labels` run | This candidate had shuffled labels. The gate rejected it, so it never reached the registry. |
| 1:20 | `bash scripts/registry.sh list` | A person reads the report and approves. Deployment is a separate workflow with a separate AWS role. |
| 1:40 | **Deploy approved model** run summary | It refuses unapproved versions, then checks that the endpoint answers with the approved version. |
| 2:00 | `python3 scripts/submit_ticket.py events/line-fault.json --unsigned` | Without AWS credentials the API returns 403. |
| 2:15 | `python3 scripts/submit_ticket.py events/line-fault.json` | Signed, I get the queue, score, model version and a validated handover note. |
| 2:50 | `python3 scripts/submit_ticket.py events/security-with-pii.json` | These details are fabricated. Email, phone and NIC are masked in Lambda, and the guardrail masks the name and address, before the model sees the text. |
| 3:20 | `python3 scripts/submit_ticket.py events/prompt-attack.json` | The guardrail blocks the prompt attack. The ticket is still routed, with a template note and a review flag. |
| 3:45 | Failure demo, below | Bedrock now returns an error. The ticket still reaches the right queue and the agent sees a safe template. |
| 4:15 | `docs/evidence/README.md` | To roll back, I run the deploy workflow with the earlier approved ARN. It checks the version again. The remaining evidence is linked here. |

**Failure demo.** Before recording this part, point the app at a model that does not exist:

```bash
bash scripts/deploy-app.sh demo.model-does-not-exist-v1:0
python3 scripts/submit_ticket.py events/line-fault.json
bash scripts/deploy-app.sh        # restore afterwards
```

The error is real and comes from Bedrock. The app contains no demo switch. The change takes about a
minute, so pause the recording or cut the wait.
