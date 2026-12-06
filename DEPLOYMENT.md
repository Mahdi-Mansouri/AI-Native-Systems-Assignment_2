# Deploy Touchline on Hamravesh Darkube

Touchline runs from the repository’s root Dockerfile. It serves the frontend and API on one HTTP port and reads the bundled SQLite snapshot. The build needs no application credentials. The running app needs outbound HTTPS access to `api.gapgpt.app`.

## 1. Prepare the Git repository

1. Create an empty repository on GitHub or Hamgit and copy its SSH clone URL. Configure an SSH key with that provider, or use its HTTPS clone URL with your usual Git credential manager.
2. Open a terminal in the folder containing `Dockerfile` and `football.db`. Review the changes, stage the files you intend to publish and commit them. The application files, schema, semantic model and database must be in the pushed commit. Keep the evaluator and fixture available in your local checkout for the post-deployment checks. The Docker context excludes them.
3. Check the current branch and remote before pushing. If `origin` already points to the intended repository, skip the remote command. If it points somewhere else, review that destination before changing it.

```bash
git status --short
git diff --check
git add -u
git add DEPLOYMENT.md SUBMISSION_CHECKLIST.md
git diff --cached --stat
git commit -m "Prepare Touchline for Darkube"
git branch --show-current
git remote -v
```

If you want the checked local evidence available from the repository, review the files under `evidence/` and stage the reports you intend to share before committing. Keep keys, private files and exported environment files out of the commit.

Run only the remote command for the provider you chose. Replace `OWNER`, `REPO` and `BRANCH` with your own values. `BRANCH` is the output of `git branch --show-current`.

```bash
# GitHub
git remote add origin git@github.com:OWNER/REPO.git

# Hamgit
git remote add origin git@hamgit.ir:OWNER/REPO.git

# Push the chosen branch
git push -u origin BRANCH
```

## 2. Create the Darkube app

1. Sign in to the [Hamravesh console](https://console.hamravesh.com). Open Darkube, create an app and choose **Git source** (منبع گیت).
2. Choose GitHub or Hamgit. Follow the installer link if prompted, grant access to this repository, then return to Darkube. Select the repository and the branch you just pushed.
3. Enter Dockerfile path `./Dockerfile` and build context `.`. Choose Dockerfile build if the console offers a build-method choice. Choose whether pushes to the selected branch should trigger automatic deployment.
4. Name the app, for example `touchline-football`. Set **Service Port** to `8000` and **Readiness Probe HTTP** to `/health`. Leave Command and Args empty to use the image command `python app.py`. The app listens on `0.0.0.0`.
5. Enter the runtime variables below in **Environment Variables**, using the console’s secret option for the API key if offered. Leave build arguments empty.
6. Select a cluster, namespace and plan you are authorized to use. Start with one replica and no attached volume. The SQLite database is in the image. Save the settings to start the build and rollout. Watch the build and deployment status in the app dashboard.

[GitHub setup](https://docs.hamravesh.com/products/darkube/create/git-repo/github/) · [Hamgit setup](https://docs.hamravesh.com/products/darkube/create/git-repo/hamgit/) · [General settings and readiness probe](https://docs.hamravesh.com/products/darkube/create/git-repo/settings/general/)

| Runtime variable | Value |
|---|---|
| `GAPGPT_API_KEY` | Actual GapGPT API key, entered only as a runtime secret |
| `PLANNER_MODE` | `llm` |
| `LLM_PROVIDER` | `gapgpt` |
| `LLM_BASE_URL` | `https://api.gapgpt.app/v1` |
| `LLM_MODEL` | `gapgpt-deepseek-v4.1-flash` |
| `PORT` | `8000` |
| `LLM_REQUESTS_PER_HOUR` | `120` |

## 3. Set the public address and verify it

1. Open **Domain Address** (آدرس دامنه) in the app dashboard. Choose a Darkube subdomain ending in `.darkube.app` and route it to service port `8000`. Keep the internal service port and `PORT` aligned.
2. For a custom subdomain, add it in the same section and create the CNAME at your DNS provider using the target shown by Darkube. Allow time for DNS propagation and certificate provisioning if applicable. Confirm the URL works over HTTPS before sharing it with evaluators. [Hamravesh quickstart and domain setup](https://docs.hamravesh.com/products/darkube/getting-started#مرحله-۸-تنظیم-دامنه)
3. Open the public frontend. Run `curl --fail https://YOUR-DOMAIN/health`. Expect HTTP 200 and `"status": "configured"`. The readiness probe checks local configuration, and `provider_verified: false` is expected.
4. Ask a real question, such as “How many teams are recorded in the football database?” Expand **Diagnostic details** and check for `planner_source: llm`, provider response metadata, `execution: passed`, and the returned rows. The expected count for this snapshot is 18. Verify an attempted write is refused and a question such as “Who is the best player?” asks for clarification.
5. Generate the public evaluation results and three traces from your local checkout using [SUBMISSION_CHECKLIST.md](SUBMISSION_CHECKLIST.md).

## 4. Control provider spending

Use a dedicated GapGPT key and monitor its usage. Limit the account or project’s available credit where supported. The app allows four concurrent question requests and 120 outbound chat attempts per rolling hour per process by default, including retries. Health checks and questions resolved by preflight use no provider credit. The public evaluator needs 30 data completions for both languages, plus one for the multi-table trace. The default budget leaves room for retries and smoke checks.

The app returns HTTP 429 with `Retry-After` when the shared budget is exhausted. This limit resets on restart and applies separately to each replica. It limits attempts rather than money and provides no per-visitor allocation. One replica and a dedicated credit balance keep the public assignment usable while bounding exposure.

## Troubleshooting

| Symptom | Check |
|---|---|
| Repository missing | Verify installation of the GitHub or Hamgit integration and access to this repository and branch. |
| Dockerfile or runtime file missing at build | Check that the selected commit contains the root Dockerfile and runtime inputs, and that build context is `.`. |
| Domain returns 502 or app stays unready | Check rollout logs, match Service Port and `PORT`, confirm `/health` as the readiness path and confirm the domain routes to that port. |
| `/health` returns 503 | Read its error code. Verify runtime environment names and values, including the key and a positive integer request budget. |
| Health works but data questions fail | Read the provider error in the trace. `authentication_failed` or `access_denied` calls for checking the key and its permissions. `insufficient_credit` calls for checking the GapGPT balance. `network_unavailable` calls for checking DNS and outbound HTTPS from the deployed app. |
| HTTP 429 | Check the response and `Retry-After`. The process budget, concurrency cap or upstream provider can limit requests. Avoid repeatedly rerunning both suites while the service is throttled. |
| Custom domain fails | Confirm the CNAME value from the dashboard, certificate status, DNS propagation and service port. |
