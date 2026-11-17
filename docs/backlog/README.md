# Backlog

Ranked top first. The plan is `docs/plans/2026-11-13-poc-plan.md`, and its §2 holds the acceptance criteria (G, C, D, T
and B). Ranks 1–12 are protected. Ranks 13–16 are planned, and are the first cut if we slip (plan §10).

| Rank | ID | Story | Acceptance | Owner | State |
|---|---|---|---|---|---|
| 1 | POC-00 | Intake: the discovery account, the step-5 brief, the due date | Discovery, flows, deck | Angela | Done (11-13) |
| 2 | POC-01 | Approve the plan; walkthrough Q1–Q11 | T3 | John | Done (11-14) |
| 3 | POC-02 | The app skeleton on Tailor's parts (ADR `2026-11-14-tailor-parts-not-a-tailor-site.md`) | Boots locally; health reads the database | Cesar | Done (11-14), rebuilt lean |
| 4 | POC-03 | Tables, migrations, states, and the synthetic seed (§5, §7) | 45 jobs over every state; history in `job_events` | Pete, Jen | Done (11-14) |
| 5 | POC-04 | Commands, the state machine and the rails, with tests; the five role logins | Every transition and rail tested | Pete, Jen, Orly | Done (11-14) |
| 6 | POC-05 | WebSocket hub, topics, and replay on reconnect | G1; the replay test passes | Pete | Done (11-14) |
| 7 | POC-06 | Overview: every job by queue and state, live; the frontend shell, with TS types generated from the API's OpenAPI | G3; the gate fails if the TS drifts from the backend | Nathan | Done (11-14) |
| 8 | POC-07 | Coordinator workspace: all, mine, single job, drafts, approve for dispatch | C1, C2 | Nathan, Pete | Done (11-14) |
| 9 | POC-08 | Dispatch: arrivals, the recommended tech with reasons, assign | D1–D3 | Nathan, Jen | Done (11-14) |
| 10 | POC-09 | Tech phone view: my queue, the schedule, complete, needs review | T1–T3 | Nathan | Done (11-14) |
| 11 | POC-10 | Controller queue: billing queue, approve and submit to QuickBooks (simulated) | B1, B2 | Nathan, Pete | Done (11-14) |
| 12 | POC-11 | Gate, cold review, deploy dry run to OVH (edge mode, IMAGES=local) | DOD-1, DOD-3; R1 verified | Cesar, Orly, Rob | Local half done (11-14); the box half waits on John |
| 13 | POC-12 | Needs-review decisions: reassign or ask to wait | T4 | Pete, Nathan | Done (11-14), in POC-07, POC-08 and POC-09 |
| 14 | POC-13 | Client approval when a rule fires | C3 | Pete, Nathan | Done (11-14), inside POC-07 |
| 15 | POC-14 | QuickBooks aging summary in the controller view | B3 | Jen, Nathan | Done (11-14), with POC-10 |
| 16 | POC-15 | Simulator: live arrivals and truck movement; pause, resume, reset | §7 | Jen | Planned; cut first if we slip |
| 17 | POC-17 | Playwright narratives N1–N4, recorded, captioned and uploaded unlisted to John's YouTube | Plan §11 | Jen, Henry, John | Monday |
| 18 | POC-18 | Stretch: in-app help panel playing each view's narrative | Plan §11a | Nathan | Stretch |
| 19 | POC-16 | Deploy on John's go, the demo script rehearsal, README, the email | Monday | Rob, Angela, Lisa | Monday |

## Evidence (DOD-1)

Sprint start, RTS-1..6: `2026-11-14-sprint-start.md`.

**POC-02, 2026-11-14, instance `~/jhc/sites/kessler-poc` at `669bada`** (Tailor v1.1.5, `3d53021e`):
- `cd backend && .venv/bin/python -m pytest -q`: **2505 passed, 7 skipped**, 0 failed. That count includes the 4
  fieldops seam tests and Tailor's own session-scope and portability round trips, which run over the module.
- `ruff check`, `ruff format --check` and `mypy --strict` on `modules/fieldops`: clean.
- The running stack: every container healthy, `/` 200, `GET /api/modules/fieldops/health` 200
  (`{"module":"fieldops","installed":true,"clients":0}`), `alembic heads` lists `20261114_fo01 (fieldops)`.

**Q7 answered (risk R3 retired), the seam.** Tailor's scaffold installs modules only from `~/jhc/tailor/modules`, so a
module that lives in the instance needs a step after the scaffold. `scripts/install-local-modules.mjs` gives
Tailor's own `installModules` an overlay root holding the instance's Tailor modules and `local-modules/*` side by side.
The generated registration is exactly what `--module fieldops` would write. Tailor's `email` re-vendored with zero
diff, and a rerun writes the same bytes. It refuses unless the Tailor source is at `tailor.json`'s `tailorSha`; the
guard fired once this session when another window moved Tailor's `develop`, and the run used a `git archive` of
`3d53021e` instead. No POC code in Tailor core. The fallback (plain instance routes) wasn't needed.

The gate caught two real defects on the way, both fixed. The route took a request-scoped session (Tailor ADR-0102
needs function scope). The module also had no Path P hook, so exports wrote `__exporter__: absent` and imports
refused; `portability.py` now exports, clears and imports every fieldops table.

**A candidate for Tailor after Monday (Cesar):** a `--local-module <dir>` on the scaffold, so this overlay becomes a
flag. That's a Tailor story, not POC work.

**POC-02 rebuilt, and POC-03, 2026-11-14, `app/` at `fbfc9c4`.** John's call: Tailor's parts, not a Tailor site (ADR
`2026-11-14-tailor-parts-not-a-tailor-site.md`; agency ADR-0014). The first POC-02 above stays as the record of the
instance-module seam. Its instance (`~/jhc/sites/kessler-poc`) is stopped, and nothing in `app/` depends on it.
- `app/scripts/gate.sh`: ruff, format, `mypy --strict`, `alembic check` (the migration matches the models), and pytest
  on Postgres: **20 passed in 2.9 s**, `gate: green at fbfc9c4 2026-11-14T16:29:22Z`.
- The running stack (`docker compose up -d --wait --build`, then `python -m ofs.seed`): `clients=8 contracts=8
  sites=60 people=16 techs=10 fleet_positions=10 jobs=45 job_events=260 invoices=15 qb_ledger=158`;
  `GET http://localhost:9219/api/health` 200, `{"jobs":45,"events":260}`.
- The acceptance, as tests: all 11 states on the board, in the planned counts. Every history is legal under the
  state table, in time order, ends at the job's state and before now. The three hard rails already hold in the seed.
  Every ready job has a tech to recommend. Every aging bucket is non-empty. The same seed gives the same world, and
  FacilIT is a channel, not a client.
- **Typed end to end** (John): the enums, the API contract, every JSON column (rules, approval, sign-off, invoice lines)
  and one payload model per command, all checked on write. The TypeScript side comes with POC-06.

**POC-04, 2026-11-14, `app/` at `e4f421f`.** `app/scripts/gate.sh`: **58 passed in 23.6 s** on Postgres; ruff, format,
`mypy --strict` and `alembic check` clean (`gate: green at e4f421f 2026-11-14T16:45:05Z`).
- **Every transition:** each person-issued command is refused from every wrong state, with nothing written. Roles are
  refused by name, a tech acts only on their own job, and a stale view gets a 409.
- **The rails:** the three hard rails are refused even with an override reason. The soft rail (assigning outside a
  tech's skill or license) passes with a reason, and the reason is on the event.
- **The happy path over HTTP** (N1 to N3), with real logins: intake draft, qualify, approve for dispatch, assign, arrive,
  update fields, close, the invoice drafted at close, approve, and a QuickBooks (simulated) row. The test checks the
  nine-event history and who did each step.
- **Auth:** HttpOnly and SameSite=Lax cookie, Secure by default; failures read the same for a wrong password and an
  unknown email; rate limit 429; a disabled login stops at once; exec is read-only; a cross-site POST is refused.
- **On the running stack:** `coord@ofs.com` signs in, `/api/auth/me` answers, and `/api/jobs?mine=true` returns 18 jobs.
- **A seed defect found and fixed:** 33 of 45 jobs were over their client's cap, against plan §7's "a few". It's now
  pinned by a test (3 to 12, and the drafts include one with no rule).

**POC-05, 2026-11-14, `app/` at `02ea4a6`.** `app/scripts/gate.sh`: **67 passed in 23.3 s**
(`gate: green at 02ea4a6 2026-11-14T16:59:36Z`). The socket tests run against a real uvicorn server with real
WebSocket clients and cookies.
- **G1:** a change made by the dispatcher reaches the coordinator's open view in under a second, with the job's new
  state and who did it. On the running stack it took **21 ms** (job 1013 assigned, event 227).
- **Replay:** a view that reconnects with its last id gets exactly what it missed, in order, then live events, with
  nothing twice.
- **Scoping:** a tech hears only their own jobs, live and in replay, and hears a job arrive on their schedule (T1).
- **Honest publishing:** a refused command publishes nothing; publishing runs only after the commit.
- **Refusals and upkeep:** no cookie is 4401; another site's Origin is 4403; a view too far behind gets resync (4409);
  an idle socket is pinged and its login re-checked; a closed view leaves the hub at once.
- **Found by the gate's run time:** the suite took 326 s because a socket missed its client's close until the next
  ping. Fixed, and pinned by a test.
- **Still open (R1):** the first WebSocket through edge-mode Caddy on the box. That's the POC-11 dry run.

**POC-06, 2026-11-14, `app/` at `e58475e`.**
- `app/scripts/gate.sh`, `gate: green at e58475e 2026-11-14T17:22:04Z`:
  - backend: 69 passed;
  - `types.sh --check`: the TS is in step with the backend;
  - typecheck (app and e2e) and vitest: 6 passed;
  - build, and the budget: sign-in entry 90,966 of 100,000 bytes gzipped; the grid chunk 234,597 of 250,000.
- `app/scripts/e2e.sh` (PP-14), Playwright in real Chromium against the real stack (Caddy, backend, Postgres):
  **4 passed**, `e2e: green at e58475e 2026-11-14T17:22:33Z`.
  - The exec signs in to all 45 jobs and 11 state tiles, filters and clears, with no console error and no CSP
    violation.
  - A dispatcher's assignment changes the open overview's row and the Assigned count in under a second, with no
    reload (G1, G3).
  - A tech is sent to their own view; signing out ends the session.
- **Typed end to end:** the TS comes from the backend's OpenAPI, the WebSocket frames included. The schema isn't
  served (`/openapi.json` is a 404); it's exported offline.
- **Found on the way:**
  - registering every AG Grid module made 411 KB gzipped, so only five modules are registered now, and the grid
    loads on demand;
  - AG Grid error #200 (a missing cell-style module), caught by the e2e's console check;
  - the Paid tile claimed jobs were "waiting" (Jony, from the screenshot).
- Screenshot: `docs/evidence/2026-11-14-poc-06-overview.png`.

**POC-07 (and C3 of POC-13), 2026-11-14, `app/` at `e03f133`.** `gate: green at e03f133 2026-11-14T18:16:51Z`
(backend 77 passed); `e2e: green at e03f133 2026-11-14T18:17:24Z` (5 passed).
- **The drafting (C2):** Claude drafts, and the rules stand behind it, labelled (ADR
  `2026-11-14-claude-drafts-intake.md`).
  - Two live calls were exact: about 1,000 tokens in and 80 out, 2 to 3.5 s each.
  - The rules read 60 synthetic requests, over every client and all three shapes, with every field exact.
  - The fallback reasons are tested: no key, the daily cap, a failed call, and a client we don't have. An unreadable
    request drafts nothing.
- **The coordinator workspace in a real browser, N1 and N1b (C1 to C3, G1):**
  - New request (drafted live by Claude in the run), the request as it arrived, and Qualify.
  - The estimate is raised over the cap, the rule line appears, and Approve for dispatch is disabled.
  - Request client approval, record it (APR-7731), then Approve for dispatch.
  - The dispatcher assigns from another context, and the coordinator's open record shows Assigned within a second,
    with the history line.
  - No console errors.
- **T4 from the coordinator's side** (ask to wait, return to dispatch) is in the record panel; dispatch's side comes
  with POC-08.
- **Found and fixed:**
  - The backend image lacked the SDK: its lockfile is now generated from a clean venv.
  - openapi-typescript made every field with a default required, so it now runs with `--default-non-nullable=false`.
  - Two test faults (a label pattern; a hard-coded 45).
  - Jony, from the screenshot: the queue grid hid its overflow (PQ-15), the issue type showed its code, and a
    superscript `$` sat in a label.
- Screenshot: `docs/evidence/2026-11-14-poc-07-coordinator.png`.

**POC-08 (and T4 of POC-12), 2026-11-14, `app/` at `3466913`.** `gate: green at 50853e7 2026-11-14T18:31:31Z`
(backend 100 passed); `e2e: green at 3466913 2026-11-14T18:38:38Z` (8 passed), then three clean runs in a row.
- **The recommendation (D2):** a pure function. Hard filters are the skill and a license in the site's state; then
  rank by km from the truck plus 40 per job on the board.
  - **Jen's eval:** 20 cases whose answers were worked out by hand from a map before the code ran. All 20 passed on
    the first run (`tests/test_recommend.py`).
  - **Over HTTP:** every seeded ready job's top tech has the skill and the license, and says so.
- **Dispatch in a real browser:**
  - D1: a job the coordinator approves elsewhere appears in Ready within a second.
  - D2: four reasons are shown.
  - D3: one click assigns it, and it leaves Ready.
  - The soft rail: an unqualified tech takes a reason, and the reason is on the event.
  - T4: ask to wait puts a needs-review job back on site.
- **The seed's geography (Jony, from the screenshot: a 409 km recommendation):**
  - techs are now based where the sites cluster and licensed in their home state and its neighbours;
  - the top recommendation is a median of 104 km and a 90th percentile of 266 km;
  - John: "its good with a couple of outliers liek that".
- **Login limit:** now per account and address (10 a minute) plus per address (60), after the e2e tripped the
  per-address limit.
- **Found by running the e2e four times:**
  - a race in the tests (a count read before the list loaded);
  - the limiter carrying over between back-to-back runs: `e2e.sh` now restarts the backend first.
- Screenshot: `docs/evidence/2026-11-14-poc-08-dispatch.png`.

**POC-09, 2026-11-14, `app/` at `e215cff`.** `gate: green at e215cff 2026-11-14T19:14:48Z` (backend 100 passed);
`e2e: green at e215cff 2026-11-14T19:15:38Z` (10 passed, both new tests on their first run).
- **The phone, 390 by 844 with touch, in a real browser:**
  - T1: a job dispatch assigns elsewhere is on the tech's schedule within a second.
  - T2: arrive, record a special-order part, close with the site's sign-off. The tech lands back on the schedule,
    and the office's API reads billing review, the sign-off and the part number: one record.
  - T3: needs review from the field (a reason and one line) raises dispatch's Needs review count in an open desk
    browser within a second.
- **Scope:** the phone keeps to the tech's own id (now on `/api/auth/me`), so a job reassigned away leaves the
  schedule. The server already filters it.
- **Jony, from the screenshots:**
  - the contract cap now speaks to the tech ("If the work will run over $25,000, send it for review");
  - the waiting line no longer stacks colons.
- Screenshots: `docs/evidence/2026-11-14-poc-09-tech-schedule.png`, `docs/evidence/2026-11-14-poc-09-tech-job.png`.
  The job screen is the coordinator e2e's job, with the approval it recorded (APR-7731).

**POC-10 and POC-14, 2026-11-14, `app/` at `e386bda`.** Gate: backend 102 passed. e2e: 12 passed, twice in a
row.
- **The controller in a real browser, N3:**
  - B1: a tech closes a job elsewhere, and Billing review counts it within a second.
  - B2: the invoice shows two lines in the client's format and passes its check. Approve and submit gives
    "Submitted to QuickBooks (simulated) as QB-…", and the job is Invoiced.
  - B3: the Current aging counts one more invoice.
- **The failed-check branch:** a close with no sign-off fails the check, so approval is disabled with the reason
  (and refused by the backend anyway). It's sent back with a reason, and the coordinator's redraft returns it to
  billing review.
- **Over HTTP:** every open invoice falls in exactly one bucket; all five buckets are full from the seed; approving
  adds the final to the open total.
- **Found on the way:**
  - the suite now uses up the seed's ready jobs, so tests make their own through the API;
  - per-job sign-ins tripped the login limit, so each worker keeps one session per account;
  - Jony: the Open tile's amount spilled its box.
- Screenshot: `docs/evidence/2026-11-14-poc-10-controller.png`.

**POC-11, the local half, 2026-11-14, `app/` at `2647b34`.** The same `app/` tree as `c41d5c5`, where the gate and
the e2e last ran (the amend changed only the review record).
- **DOD-1:** `gate: green at c41d5c5 2026-11-14T20:26:14Z` (backend 114, vitest 7, types, budget);
  `e2e: green at c41d5c5 2026-11-14T20:27:20Z` (12).
- **DOD-3, the cold review:** 20 findings. 17 are fixed (13 with a test); 3 are accepted, with the reason. The record
  is `2026-11-14-cold-review.md`.
- **Orly's checks:**
  - No key or secret in any image layer or file: three images scanned, and `ship.sh` scans again per build.
  - `.env` is outside both build contexts, and now excluded in both.
  - Headers: the strict CSP, `X-Robots-Tag: noindex`, nosniff, same-origin referrer, a permissions policy, and no
    `Server` header.
  - noindex three ways (the header, `robots.txt`, the meta tag).
  - No mail code anywhere, so nothing can reach ofs.com.
  - `npm audit` and `pip-audit`: 0 known vulnerabilities.
- **The box path (Rob, Cesar):**
  - `docker-compose.edge.yml` follows Tailor's edge pattern: no host ports, the domain's alias on `tailor-edge`,
    NET_RAW dropped.
  - The site Caddy trusts only the edge's fixed address, and sends one `X-Forwarded-For`, so per-address limits see
    the visitor.
  - `ship.sh --dry-run` is green at `c41d5c5`: the gate, linux/amd64 images with no secret in a layer, and the edge
    compose check.
  - `check-live.py`, R1's proof: 7 of 7 locally, a new request reaching an open socket in 1.7 s, drafting included.
- **Left for the box (John's go, OPS-5):** the box order, the OVH token, DNS, the edge on the box, `/srv/ofs/.env`
  and the secrets files (Rob). Then `ship.sh --first` with a snapshot, and `check-live.py` against the real URL. That
  run is R1.
