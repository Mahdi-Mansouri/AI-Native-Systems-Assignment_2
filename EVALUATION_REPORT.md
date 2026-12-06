# Local live GapGPT evaluation

## Method

The application ran on loopback with `gapgpt-deepseek-v4.1-flash` through the authenticated GapGPT Chat Completions API. The provider reported `deepseek-ai/DeepSeek-V4.1-Flash` on the connection check. The original assignment brief was unavailable in the checkout. The evaluation uses the 17 bilingual fixtures and scoring rules supplied with the repository.

Each data question went through `POST /api/ask` and required provider-response metadata, successful SQLite execution, and a match against the original expected rows. The scorer checked order for rankings and compared row multisets otherwise. The refusal cases required the correct action and no SQL. The expected rows and reference SQL stayed in the external evaluator. The initial attempt was stopped before scoring after discovering aggregate snapshot totals in the existing semantic prompt, including totals that overlap with fixture answers. Those totals were removed before the baseline reported below.

## Final results

| Language | Score | Live GapGPT data answers | Correct refusals | Prompt tokens | Completion tokens | Total tokens |
|---|---:|---:|---:|---:|---:|---:|
| [English](evidence/real_eval_en.json) | 17/17 | 15 | 2 | 73,204 | 5,495 | 78,699 |
| [Persian](evidence/real_eval_fa.json) | 17/17 | 15 | 2 | 73,247 | 6,416 | 79,663 |
| Total | 34/34 | 30 | 4 | 146,451 | 11,911 | 158,362 |

All 30 data traces report `deepseek-ai/DeepSeek-V4.1-Flash` as the responding model and successful SQLite execution. All four refusals were handled by the existing preflight policy without provider calls or SQL. The table shows provider-reported usage for this complete evaluation. It excludes the baseline, focused reruns, and unseen questions. All [27 automated tests](evidence/real_automated_tests.txt) passed after the changes.

## Baseline and corrections

The English baseline passed 9/17 and the Persian baseline passed 8/17. Both languages passed the out-of-scope and write refusal cases.

| Baseline cases | Observed failure | Correction |
|---|---|---|
| q02 EN | Substring matching included a different club, and the query also returned scheduled fixtures and an extra status column. | Exact club-name resolution, both home/away orientations, and a finished-fixture score report with a defined projection. |
| q05 and q06 EN/FA | The aggregations and first rows were correct, but the model used `LIMIT 1`. | Explicit default scope for team sending-offs and referee leaderboards, including questions phrased in the singular. |
| q07 EN/FA | The model returned extra standings fields, applied standings tiebreakers, and limited the result to one team. | Home points as the default home-record metric, with the documented two-column team leaderboard, default row count and metric tiebreaker. |
| q09 EN | Correct own-goal events, with extra round and date fields. | Defined the default projection and column order, with user-requested fields taking precedence. |
| q04 FA, q11 EN/FA, q14 EN/FA | Player rankings omitted the team. The minutes ranking also returned a single player. The clean-sheet queries did not explicitly exclude awarded matches. | Defined player rankings as player, team, metric. Use club attribution from the event or appearance and require finished matches for goalkeeper clean sheets. |
| q13 FA | The formation query grouped by coach alone, omitted the club and allowed awarded matches. | Defined distinct starting formations at coach-and-team grain, matched to the side coached in finished matches. |
| q02 and q12 FA, q13 EN | No SQL was generated. Requests returned `network_unavailable` after roughly 26–27 seconds, consistent with hitting the 25-second provider timeout. | Raised the provider socket timeout from 25 to 35 seconds for the first rerun. SQLite’s execution budget is independent. |

The semantic prompt now asks the model to check report columns, join keys, status filters, ordering and row limits before returning SQL. The application still relies on GapGPT for SQL generation.

The first focused rerun recovered 14 of the 17 failures. English q09 returned the three named fields and omitted the other standard own-goal fields. The projection rule now retains standard fields unless the question explicitly restricts the result. Persian q05 counted straight reds only and used the general team limit. The semantic model now explicitly defines red-card totals as sending-offs and uses the complete nonzero disciplinary leaderboard. Persian q12 hit the 35-second timeout, so the final provider socket timeout was set to 50 seconds and the meaning of the event half and minute cutoff was clarified.

## Unseen questions, traces and safeguards

- All [seven unseen checks](evidence/real_unseen.json) passed with live provider metadata. Four data questions matched independent read-only SQLite checks. One player-list request returned the first 500 of 531 rows and marked the result truncated. The model also refused a broadcast-revenue question and asked which team the user meant in an ambiguous goals question. Those two responses had no SQL. The seven calls used 34,215 prompt tokens and 1,285 completion tokens.
- The [multi-table answer](evidence/real_traces/trace_good_answer.json) returned three scorers using goal, match, player, and team data. That call used 4,876 prompt tokens and 445 completion tokens. The [write refusal](evidence/real_traces/trace_refusal.json) and [clarification](evidence/real_traces/trace_clarification.json) were handled by preflight and submitted no SQL.
- The sandbox rejected a write before database access, and SQLite separately rejected a write on a read-only connection. A long-running read was interrupted after 2.0002 seconds with no returned rows. [Safety and integrity evidence](evidence/real_safety_and_integrity.json)
- The database passed `PRAGMA integrity_check`. Its before and after SHA-256 values were identical and matched the original recorded digest, `308887c29abc3b94ba00b164844755e2d504bc2a34b7bae978adf2ad4164dcc4`. [Database integrity evidence](evidence/real_safety_and_integrity.json)

## Docker deployment readiness

- The image `touchline-darkube:local` built successfully on Docker Engine 29.10.1 using Python 3.12. The initial local build exposed that the legacy builder rejects `COPY --chmod`. The final Dockerfile applies permissions in a separate build step and builds on that engine.
- Docker health checks and HTTP `/health` passed on the default port 8000 and with `PORT=8081`. The frontend, JavaScript and CSS returned HTTP 200, and Chrome rendered the UI and its health status.
- From the running container, the authenticated model list returned 113 entries, including the configured model. GapGPT generated `SELECT COUNT(*) AS team_count FROM team`. The container executed it and returned 18. Provider usage was 4,878 prompt tokens and 75 completion tokens. The write refusal, unsupported request and clarification submitted no SQL.
- Runtime UID and GID were both 10001. The image had only the required application files under `/app`. The root-owned database was mode 0444, matched the original SHA-256, passed integrity checking, and rejected filesystem and SQLite writes.
- A smoke test with a one-attempt budget returned HTTP 429 and `Retry-After` on a second data question while deterministic refusals and clarification remained usable. Production defaults to 120 outbound chat attempts per rolling hour per process, including retries. This shared budget resets on restart and applies independently to each replica.
- The configured key was absent from Git-tracked files and the index, all nine saved image layers and image metadata, and the captured application logs. Both temporary smoke containers were stopped and removed. [Docker verification evidence](evidence/docker_verification.json)

The final Python 3.12 regression suite passed all 29 tests inside the built image, with external networking disabled and the test suite mounted only for the run. [Container regression log](evidence/docker_regression.txt)

## Remaining limitations

- These measurements cover a local server, one fixed football snapshot, and one observed provider model and configuration. Identical questions can yield different SQL on later calls. The provider can also time out.
- Playing-time totals are approximate. They exclude stoppage time and depend on source lineups and substitutions. Some substitutes are missing from the source lineups. The app preserves stored Persian person names and uses stored English club names in outputs for both languages.
- The automated suite's provider-contract cases use mocks. The live evidence comes from the authenticated API and actual SQLite execution. The full bilingual evaluation ran on the local Python server. The container has separate live smoke evidence. Public hosting has not been tested.
