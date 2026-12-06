# Assignment submission checklist

The original assignment brief was unavailable in the checkout. This checklist covers the requirements reflected in the repository’s evaluator, trace tool and local evaluation. Compare it with the original handout before submitting.

## Application and source

- [ ] Provide the public HTTPS address and confirm it is reachable without an account or API key.
- [ ] Provide the source repository and deployed branch or commit as required by the handout. The commit includes the Dockerfile, runtime files, schema, semantic model and SQLite snapshot.
- [ ] Confirm the UI accepts English and Persian football questions and shows returned rows and diagnostic traces.
- [ ] Confirm data answers use genuine GapGPT-generated SQL with provider metadata and successful SQLite execution. Expected answers stay in the local evaluator.
- [ ] Confirm the read-only safeguards, refused write and unsupported requests, clarification, row cap, and execution deadline. Retain the local safety evidence.

## Evidence after deployment

Run from the root of your local checkout, after the public domain serves the deployed version. Replace the URL with the real hostname.

```bash
APP_URL=https://YOUR-DARKUBE-DOMAIN
curl --fail --show-error --silent "$APP_URL/health"
python evaluate.py --url "$APP_URL" --language en --require-llm --output evidence/live_en.json
python evaluate.py --url "$APP_URL" --language fa --require-llm --output evidence/live_fa.json
python capture_traces.py --url "$APP_URL" --output-dir evidence/live
```

- [ ] Review `evidence/live_en.json` for all 17 English results and `evidence/live_fa.json` for all 17 Persian results. The target is 17/17 each. Report actual results and failures.
- [ ] Include `evidence/live/trace_good_answer.json` with a successful multi-table model-generated answer, `trace_refusal.json` with a refusal and no SQL, and `trace_clarification.json` with a clarification and no SQL.
- [ ] Record the deployed URL, commit, test date, model and token usage where present. Include the evaluation report and any limitations.
- [ ] Check the files you plan to submit for credentials. Submit public deployment evidence alongside any requested local evidence, and keep the public app reachable through the evaluation period.
