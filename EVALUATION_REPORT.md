# Verification report — audited GapGPT-only edition

## Results of this audit

- Fresh extraction of the previous release: 21/21 automated tests passed; the previous local rule-based planner returned matching rows for 17/17 English and 17/17 Persian cases. This is historical diagnostic evidence, not a live LLM result. That planner has been removed from the deployment version to avoid ambiguity about the assignment's prohibition on hard-coded answers.
- Revised LLM-only release: 27/27 tests passed, including six real local HTTP tests (external provider mocked), plus Python bytecode compilation and JavaScript syntax validation.
- Original and audited database SHA-256: `308887c29abc3b94ba00b164844755e2d504bc2a34b7bae978adf2ad4164dcc4`.
- Database write attempts, non-schema identifiers, unauthorized functions, multiple statements, row limits and timeout behavior are covered by tests. Traps and ambiguity checks execute no SQL.
- Both documented GapGPT hostnames failed DNS resolution in the execution environment. No authenticated HTTP response was received; live model availability, accuracy and API key validity are unknown. See `evidence/network_check.json`.
- Browser navigation was blocked by the environment, including attempts at interception. Static assets were served successfully by HTTP and JavaScript syntax passed, but the revised UI was not fully browser-verified. See `evidence/browser_check.txt`.
- No Docker or Podman executable was available, so the Docker image build/run and public Hamravesh deployment remain unverified. Local Python was 3.13.5; the Dockerfile specifies 3.12.

## Corrections made

Removed the local SQL generator; disallowed local mode; defaulted the evaluator to require LLM metadata and return nonzero for failures; strengthened trace-capture criteria; fixed health checks to reject missing keys/invalid planner configuration while distinguishing configuration from live connectivity; surfaced safe provider error codes in the UI; added real HTTP contract tests. No key is included in this package.

## Required live checks still pending

Run `verify_gapgpt.py` with the real environment credentials, then deploy the Docker image on Darkube. Execute the full evaluator and three-trace script against the public address. Neither a mock response nor a prior local rule-based result can establish genuine model accuracy or satisfy the assignment's live deployment requirement.
