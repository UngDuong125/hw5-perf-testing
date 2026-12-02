# HW05 Performance Testing Report – EShop (MSSV 23120034)

All numbers in this report come from files in this repository (`results/<scenario>/*.jtl`, `analysis.md`, `resource.csv`). Where a number is my own inference rather than a measurement, it is marked **(inference)**.

## 1. SUT & environment

SUT: EShop backend (`ttbhanh/eshop-sut`, Express 5 + sqlite3, port 3000). The database is dropped and re-seeded every time the server starts. Runs used a clean copy of the SUT code started by `scripts/run_scenario.ps1`.

| Item | Value |
|---|---|
| Hostname | `Binh` |
| Machine | ASUS VivoBook X515EA |
| CPU | Intel Core i3-1115G4 @ 3.00 GHz, 2 cores / 4 logical |
| RAM | 15.7 GB |
| Disk | Toshiba KXG60ZNV512G NVMe, 477 GB |
| OS | Windows 11 Pro 10.0.26300 |
| Node.js (SUT) | v24.20.0 |
| JMeter | 5.6.3, non-GUI, OpenJDK 21.0.12 |

Limitation: **JMeter and the SUT run on the same laptop**, so they compete for the same 4 logical cores. Capacity numbers below are lower than a dedicated server would give. See `docs/hardware.md`. dxdiag screenshots: `evidence/hardware/dxdiag_system.png`, `evidence/hardware/dxdiag_display.png` (computer name `BINH`).

## 2. Workflow & endpoint-group coverage

One virtual user runs the same sequence in all three plans (JMeter sampler names in brackets):

`login (01) → categories (02) → products (03) → product detail (04) → add to cart (05) → apply coupon (06) → checkout (07)`

| Endpoint group | Endpoints | Why it counts as this group |
|---|---|---|
| Auth-heavy | `POST /api/login` (and `POST /api/register` in the setUp group) | Reads a user row, builds a JWT, writes `login_attempts`; this is where the lockout logic lives |
| Read-heavy | `GET /api/categories`, `GET /api/products`, `GET /api/products/{id}` | Pure SELECTs, no write, the most frequent calls in a real shop |
| Transactional | `POST /api/cart`, `POST /api/apply-coupon`, `POST /api/checkout` | Write state (cart, order INSERT) and depend on earlier steps through extracted values (`token`, `userId`, `final_amount`) |

Data-driven (CSV Data Set Config, `shareMode.all`, recycle on):

| File | Columns | Used for |
|---|---|---|
| `data/users.csv` (1000 rows) | email, name, password, address | login credentials, shipping address |
| `data/products.csv` | productId, price | product detail path, cart body |
| `data/coupons.csv` | code | apply-coupon body (`BIGBUY`, `VIP100`; `SAVE10` excluded because of bug B2 below) |

Correlation: JSON Extractors take `token` and `userId` from the login response and `final_amount` from apply-coupon; checkout posts `final_amount`. Assertions on every sampler: HTTP 200, a JSON Path assertion on the body (for example `$.token`, `$.orderId`, `$.success == true`) and a Duration assertion (SLA 3000 ms).

## 3. Test design (AI-assisted, step by step)

AI workflow (full prompts and outputs in `ai-audit/AI_AUDIT_REPORT.md`):

1. Spec reading → task list and endpoint-group mapping (Interaction 1).
2. Repo scaffold and skill guidance (Interaction 2).
3. Skill `eshop-perf-testing` + `analyze_jtl.py`, grounded in the SUT source (Interaction 3).
4. CSV data + Load plan (Interaction 4).
5. Stress and Spike plans generated from the Load plan by `tools_gen_plans.py` (same workflow, only the thread group and listener change).
6. Execution scripts and resource monitoring (`scripts/`).
7. AI analysis of the `.jtl` files and review (section 9).

Plan names follow `{StudentID}_{ScenarioType}_{YYYYMMDD}`: `23120034_Load_20261130.jmx`, `23120034_Stress_20261130.jmx`, `23120034_Spike_20261130.jmx`.

| Plan | Load shape | Think time | Listener | Justification |
|---|---|---|---|---|
| 3.1 Load | 50 threads, ramp-up 60 s, hold to 300 s | uniform random 0.5–1.5 s | **Aggregate Report** | "Normal" shopping behaviour; 50 users with ~1 s think time is a realistic small-shop peak. |
| 3.2 Stress | ramp 0 → 1000 threads over 300 s, run 480 s | 50–150 ms | **Summary Report** | Short think time and many threads push beyond the Load level to find the knee; ramp is slow (300 s) so each level is observable. |
| 3.3 Spike | 20 baseline threads, +300 threads in 5 s at t = 90 s, held 60 s | 0.5–1.5 s | **Graph Results** | Sudden 16× jump (20 → 320 active threads) tests behaviour and recovery. |

Three listener types, none repeated. The setUp group in every plan registers the 1000 users from `users.csv` once so that login uses CSV credentials (see section 4, finding 1).

## 4. Review of the AI-generated plans (what the AI got wrong or missed, and why)

| # | What the AI got wrong or missed | Evidence | Why it happened | Fix |
|---|---|---|---|---|
| 1 | First Load plan **registered a new user with a generated email in every iteration** and then logged in with that email. The CSV only supplied name/password/address (100 rows, no email), so the "data-driven" credentials were not the identity used to log in. It also made each iteration write a user row. | `git show 99ca7d3:testplans/23120034_Load_20261130.jmx` (samplers `01 POST /api/register`, `Generate unique email`); original `users.csv` header `name,password,address` | Prompt asked for "CSV and a Load plan" without saying login must use CSV credentials; the AI optimised for avoiding duplicate-email errors instead of the stated requirement | setUp thread group registers each CSV user once; login reads email/password from the CSV; `users.csv` extended to 1000 rows with an email column |
| 2 | Skill defaults were **too low for this hardware**: Stress "50 → 300 threads", Spike "20 → 200–300". My own Spike run with 320 threads produced only ~320 req/s and p95 10 ms, far below the ~1000 req/s plateau found in Stress, so a 300-thread stress would never have found the knee. | `results/spike/analysis.md` (320 threads, 0 % errors) vs `results/stress/analysis.md` (plateau ≈ 1000 rps, p95 > 1 s at 719 threads) | Generic defaults; the AI had no measured baseline of the machine. A limit of the model's knowledge, not of the endpoint | Stress raised to 1000 threads with a shorter think time (50–150 ms) |
| 3 | The skill suggested **View Results Tree** for Spike. It is heavy and meaningless in a non-GUI run, which writes a `.jtl` anyway. | `SKILL.md` step on listeners | The AI followed the "distinct listener types" rule literally and ignored that listeners cost memory under load | Spike uses Graph Results; heavy GUI listeners are not used for load runs |
| 4 | In the skill, the AI first wrote a **wrong statement about coupon `max_uses_per_user`** (usage is only recorded by `POST /api/coupon-usage`, not by apply-coupon). It also **assumed the student ID** `23120034` from a zip filename. | `ai-audit/AI_AUDIT_REPORT.md` Interactions 2 and 3 ("Known limitation") | The AI wrote from a quick read of `server.js` and corrected itself only after re-reading; the ID was an inference, not a given | Coupon sentence corrected in the same session; ID `23120034` confirmed by the student in the plan file names. Note the AI **did** read the `+2` lockout correctly from the code, which differs from the assignment's "3-fail" wording (see B1) |
| 5 | AI-generated analysis helper reports **"Max stable RPS"** for the endurance run as 101.5. That is the load 100 threads generate with 0.5–1.5 s think time, not what the machine can sustain (Stress sustained ~1000 rps). | `results/endurance/analysis.md` vs `results/stress/analysis.md` | The script picks the best 10 s bucket that met the SLA; it cannot know the load was offered-load-limited | Both numbers are reported in section 7 with this caveat |
| 6 | The plans were **never opened or smoke-tested in JMeter by the AI** (stated in the audit log). The generator output was only checked as well-formed XML. | `ai-audit/AI_AUDIT_REPORT.md` Interaction 4 | The environment had no JMeter at the time | First real executions were done in non-GUI mode and all 0 % errors; the GUI view of each plan is still to be checked for the video |

## 5. Results (per scenario)

Source: `results/<scenario>/analysis.md` (computed by `skill/eshop-perf-testing/scripts/analyze_jtl.py` from the raw `.jtl`). The TOTAL row includes the 1000 setUp `register` samples (~65 ms p95); the workflow-only figures are in the per-label tables of each `analysis.md`.

| Scenario | Threads | Duration | Samples (incl. 1000 setUp) | Errors | Avg / p95 / p99 / max (ms, TOTAL) | Node CPU max (of 4 logical) | Node RAM (working set) |
|---|---|---|---|---|---|---|---|
| Load | 50 | 305 s | 14,497 | 0 % | 5.9 / 39 / 59 / 86 | 14.1 % | 54 → 174.6 MB |
| Stress | 1000 | 487 s | 467,802 | 0 % | 607.8 / 1409 / 1723 / 2299 | 24.6 % | 59 → 233 MB |
| Spike | 20 → 320 | 245 s | 22,754 | 0 % | 5.0 / 16 / 54 / 83 | 15.3 % | 58 → 179.6 MB |
| Endurance | 100 | 727 s | 69,421 | 0 % | 5.1 / 13 / 58 / 344 | 14.4 % | 54 → 176.6 MB |

Observations:

- **Load:** every workflow label has p95 ≤ 12 ms; the TOTAL p95 of 39 ms is pulled up by the setUp register calls.
- **Stress:** throughput climbs to ~1000 req/s by about 280 threads and then stays flat while average latency keeps growing from 3.9 ms (50 threads) to ~900 ms (1000 threads). This is the signature of saturation, not of failure: **no request failed**. The slowest steps are `apply-coupon` (avg 981 ms) and `checkout` (679 ms). Node uses about one of four logical cores (max 24.6 %), so the single-threaded Node event loop is the bottleneck **(inference from CPU ≈ 25 % = 1 core of 4)**.
- **Spike:** at t ≈ 90 s active threads jump from 20 to 315–320 and throughput from ~20 to ~320 req/s; p95 stays 9–10 ms during the spike and drops to 6 ms right after. The SUT absorbs this spike with no degradation, because 320 threads with ~1 s think time is well under the saturation point.
- **Resource charts** (`evidence/screenshots/*_resources.png`, from `resource.csv`): RAM shows a saw-tooth (e.g. 200 → 100 MB at t ≈ 130 s and 257 s in Stress), which is V8 garbage collection, not a leak.

Evidence files per scenario: raw `.jtl` (`results/<scenario>/<scenario>.jtl`), HTML dashboard (`results/<scenario>/report/index.html`), `jmeter.console.txt`, `resource.csv`, `analysis.md/json`, screenshots `evidence/screenshots/<scenario>_live*.png` (JMeter console + Task Manager in one frame) and `<scenario>_resources.png`.

Report views: the JMeter HTML dashboard (all four runs) plus the three listener types saved in the plans. Screenshots of the listener windows themselves would need a GUI run; the non-GUI console summary is what is captured in `*_live*.png`.

## 6. Lockout reset procedure

See `docs/lockout-reset.md`. In short: the SUT locks an account for 180 s after repeated wrong passwords (+2 per failure). All plans log in with the correct password, so the lockout did not trigger in any of the four runs, and no reset was needed during the runs. `scripts/run_scenario.ps1` restarts the SUT before every scenario, which drops and re-seeds the database and therefore clears `login_attempts` and `locked_until`. A deliberate lockout demonstration (two wrong logins, then a correct one returning 403) is part of the video script (`docs/demo-script.md`).

## 7. Endurance threshold (10–15 min)

Run: `23120034_Load_20261130.jmx` with `-Jthreads=100 -Jrampup=60 -Jduration=720` (12 min).

| Metric | Value |
|---|---|
| Samples / errors | 69,421 / 0 |
| Sustained throughput after ramp-up | ~97–101 req/s (10 s buckets) |
| p95 per 10 s bucket | 7–14 ms typical; a short bump of 21–45 ms at t = 180–210 s and one bucket of 58 ms at t = 320 s, each back to normal in the next bucket |
| Memory ceiling (node working set) | 176.6 MB max, plateau ~175 MB then GC drops to ~70 MB, no upward trend over the run |
| Handles | 211 → 312, flat for the remaining run |

Threshold numbers for this laptop:

| Threshold | Value | Source |
|---|---|---|
| Max sustained throughput (saturation plateau) | **≈ 1000–1050 req/s** (best 10 s bucket 1073) | Stress |
| Highest load that still met SLA p95 ≤ 1000 ms | **≈ 1020 req/s at ~650–690 threads** (p95 884 ms at 653 threads, 988 ms at 687, 1060 ms at 719) | Stress time series |
| Comfortable operating point | ~610 req/s at ~84 threads, p95 23 ms **(inference: about 60 % of the plateau)** | Stress time series |
| Soak result at 100 threads / 1 s think time | stable, 0 errors, memory flat at ~175 MB | Endurance |

**Caveat:** the endurance run proves stability at ~100 req/s, which is only about 10 % of the machine's plateau. It does not prove the machine can hold ~1000 req/s for 12 minutes. A stricter soak at about 60–70 % of the plateau (shorter think time, around 80–100 threads with 50–150 ms think) has not been run. I report the 12-minute result as measured and list this as an open item rather than claiming a "max stable RPS" of 101.5.

## 8. Bugs / performance issues

Findings from the SUT source and the runs. B1–B6 were **reproduced on 2026-12-02** with `curl` on a fresh copy of the SUT (real output in `docs/github-issues-draft.md`). B2 already exists as issue #5 in the repository (HW04). Issues were filed on 2026-12-02 in https://github.com/UngDuong125/eshop-sut/issues (#12–#17, plus a comment on the existing #5). Screenshots (terminal captures taken 2026-12-02 on a clean copy of the SUT, port 3100; for #17 the Stress evidence) are embedded in each issue and stored on the `issue-evidence` branch of the fork, not on `main`.

| ID | Type | Description | How found | Issue |
|---|---|---|---|---|
| B1 | Functional | Account locks after the **2nd** wrong password, not the 3rd (`login_attempts + 2`, lock when ≥ 3) | reproduced (curl) | [#12](https://github.com/UngDuong125/eshop-sut/issues/12) |
| B2 | Functional | Coupon `SAVE10` (type percent, value 10) computes `floor(total × (1 − 10))`, a negative discount, so the final amount is **larger** than the total | reproduced: `SAVE10` on 1,000,000 → discount −9,000,000, final 10,000,000; coupon excluded from CSV; already issue #5 | existing [#5](https://github.com/UngDuong125/eshop-sut/issues/5) (comment added) |
| B3 | Functional | `GET /api/products/{id}` returns **200 with `{}`** for an unknown id instead of 404; for even ids the price is returned as a string | code reading; JMeter assertion added | [#13](https://github.com/UngDuong125/eshop-sut/issues/13) |
| B4 | Security | Login response returns the whole `user` row including the **plain-text password**; passwords are stored in plain text; JWT has no expiry | reproduced (curl) | [#14](https://github.com/UngDuong125/eshop-sut/issues/14) |
| B5 | Security | `GET /api/products?search=` builds SQL by string concatenation; a `UNION SELECT` returns the `users` table (emails and passwords) | reproduced (curl) | [#15](https://github.com/UngDuong125/eshop-sut/issues/15) |
| B6 | Functional | `POST /api/checkout` trusts `total_amount` from the client and does not read or clear the cart; carts live in an in-memory object that is never freed | reproduced (curl) | [#16](https://github.com/UngDuong125/eshop-sut/issues/16) |
| P1 | Performance | Under 1000 threads latency grows to ~900 ms avg with ~1000 req/s flat; node uses ≈ 1 of 4 logical cores. `apply-coupon` is the slowest step (avg 981 ms) | Stress run | [#17](https://github.com/UngDuong125/eshop-sut/issues/17) |

## 9. Task 2 – AI analysis & misinterpretation hunt

### 9.1 Analyse with AI

An independent AI sub-agent (Claude, fresh context) was given the four `.jtl` files, `resource.csv`, the plan parameters and the SUT source, and asked for a scenario summary, proposed thresholds, a resource/leak assessment and 6–8 optimisations. The prompt and the full, unedited answer are in `ai-audit/ai_analysis_raw.md` (claims are numbered C0–C13 and T1–T8). I then re-checked every number against the raw files with my own scripts (percentiles recomputed from the `elapsed` column of the `.jtl`, resource figures from `resource.csv`, code references from `server.js` / `database.js`).

Result of the check: most latency numbers, error counts, throughput plateaus and the TOTAL-row warning (C0.1) are **correct**. Verified examples: 0 failures in 14,497 / 467,802 / 22,754 / 69,421 samples; Stress p95 first above 1000 ms at t = 210 s (1060 ms, 719 threads); workflow-only p95 in Load 9 ms; the 3 read endpoints are 200,442 of 467,802 Stress samples. The misreadings found are below.

### 9.2 Misinterpretations found

| # | AI claim | Correct value from the raw log | Why it is wrong |
|---|---|---|---|
| M1 | C7: Stress RAM "goes 191 → 233 MB over 7 minutes (~0.1 MB/s) and grows with the number of connections" (a steady climb) | `resource.csv` of Stress shows two collapses: **200.2 → 99.3 MB at 12:25:56** and **211.8 → 99.5 MB at 12:28:01**, while load stays at ~1000 req/s. Final 229.5 MB, max 233.0 MB | A steady-growth reading drops the sawtooth. The heap refills after each V8 garbage collection, so the slope is not a leak rate; ~99 MB is the reclaimable floor |
| M2 | C10: Endurance RAM "fell to ~68 MB at 18:25:06" and "reached 176 MB in ~4 minutes" | The drop is **175.0 → 65.4 MB between 18:24:17 and 18:24:19** (−109.6 MB). 173.8 MB was already reached at 18:22:34 (about 2.5 min) | Wrong timestamp and wrong ramp time: the AI did not locate the row where the change happened. Its conclusion (no leak seen) still stands |
| M3 | C6 / T5: node uses 1 core of 4, so "the rest of the CPU is unused" and a cluster gives **+50–80 %** req/s | Node max 24.6 %, avg 17.5 % of 4 logical cores, but the whole machine was at **46 %** in the Task Manager screenshot (`evidence/screenshots/stress_live2.png`) with 1000 JMeter threads on the same CPU. The CPU has 2 physical cores | The remaining CPU is partly JMeter, so the headroom is much smaller than "3 free cores". The +50–80 % figure has no measurement behind it |
| M4 | T1: checkout is the slow step (avg 9.8 vs cart 1.9 ms), the ~6–7 ms gap is `fsync`, so WAL will fix it | At saturation (Stress) the slowest step is `06 apply-coupon`, **avg 980.7 ms / p95 1765 ms**, which only **reads** the DB (2 SELECTs); `07 checkout` is 679.1 ms. In Load checkout is 8.4 ms avg | The "fsync" reason is an assumption (no experiment). It is built from the low-load numbers and does not explain the saturation ranking, where the write endpoint is not the worst |
| M5 | C2.4: "read endpoints avg 553–679 ms" | The three read endpoints are **569.5 / 630.4 / 628.0 ms**; 553.6 is `login` (it also runs `UPDATE users`) and 679.1 is `checkout` (INSERT) | Read and write endpoints were mixed into one group, which blurs the read-heavy vs auth/transactional comparison the assignment asks for |

Smaller points not counted as AI errors: the AI did not use endurance "97–101.5 req/s" as a capacity (it used the Stress plateau), but the helper script prints it as "Max stable RPS 101.5", which would mislead anyone reading `results/endurance/analysis.md` alone (see section 7);  the "29/29 buckets" for Load comes from the script (31 ten-second buckets exist; the script leaves out edge buckets); the error-rate threshold "≤ 0.1 %" has no data behind it, since the runs had 0 errors and so cannot show where errors begin.

### 9.3 Optimisation proposals: feasible or hallucinated

I checked each proposal against the code. The "gain" figures the AI gave are all **unmeasured estimates** and I treat them as unsupported.

| # | Proposal | Verdict | Reasoning |
|---|---|---|---|
| T1 | `PRAGMA journal_mode=WAL` + `synchronous=NORMAL` | **Feasible**, gain unverified | `database.js:1-11` sets no PRAGMA, so sqlite3 uses its rollback journal. Valid for the INSERT/UPDATE paths; it would not speed up the read-only `apply-coupon`, so "checkout 2–4 ms" is a guess (M4) |
| T2 | Indexes on `users(email)`, `coupon_usage(coupon_id,user_id)`, `orders(user_id)` | **Feasible**, low gain today | In code `users.email` has no index (`CREATE TABLE users`, no UNIQUE), `coupon_usage` is queried by both columns, `orders` by `user_id`. With 1000 users the scan is cheap, so the benefit only appears with more data. Use a plain index, not UNIQUE, because the schema does not enforce unique emails today |
| T3 | Merge the two sequential queries in `apply-coupon`; cache the `coupons` table | **Feasible** | The handler runs `SELECT … FROM coupons` then `SELECT COUNT(*) FROM coupon_usage` in series (`server.js:369`, `387`). Caching needs invalidation when an admin edits coupons. "−30 %" is an estimate |
| T4 | Cache categories / products / detail with TTL and `Cache-Control` | **Feasible** | Data is near-static; these 3 endpoints are 42.8 % of Stress traffic. "+20–40 % saturation RPS" is unmeasured |
| T5 | Cluster with 2 workers | **Hallucinated as stated** (prerequisite omitted) | `database.js:117` calls `initDatabase()` on every `require`, and it begins with `DROP TABLE`. Each worker would drop and re-seed the shared SQLite file at start-up and wipe data under load. The AI listed WAL and the in-memory cart as prerequisites but missed this. It becomes feasible only after init is made idempotent (run once in the primary) and `userCarts` is moved out of process memory; the +50–80 % is unsupported anyway (M3) |
| T6 | Switch to `better-sqlite3` / reuse prepared statements | **Feasible**, high effort | Every `db.get/all/run` callback would be rewritten; a CPU saving is plausible but unmeasured |
| T7 | Clear the cart after checkout, cap its size, or store it outside process memory | **Feasible** | `userCarts` (`server.js:15`) only grows; checkout (`server.js:297-308`) neither reads nor clears it. It is the one unbounded memory source I can see in the code |
| T8 | Login: skip `UPDATE users SET login_attempts=0` when there is nothing to reset; stop returning `password` | **Feasible** | The UPDATE runs on every successful login (`server.js:47-50`); returning the whole `user` row leaks the password (bug B4) |

None of the optimisations was implemented or measured. The next step would be to apply T1, T2, T8 and re-run the four scenarios against the same baselines (Stress plateau ≈ 1000 req/s, p95 1409 ms, node RAM max 233 MB, `apply-coupon` p95 1765 ms).

### 9.4 Thresholds I adopt (after review)

| Item | Value | Note |
|---|---|---|
| SLA | p95 ≤ 1000 ms, errors ≤ 1 % | as used by `analyze_jtl.py`; Stress breaks it at ~700 threads |
| Capacity | ≈ 1000–1050 req/s (this laptop, shared with JMeter) | Stress plateau |
| Recommended operating point | ≤ ~700 req/s | p95 23–57 ms at 612–832 req/s; p95 already 224–310 ms at ~975 req/s |
| Node RAM | 233 MB max seen; reclaimable floor ~65–100 MB | only 12 minutes observed in Endurance, so slow leaks are not excluded |

## 10. Task 3 – Continuous performance testing proposal

Full proposal with Mermaid flow chart, trigger rules, p95 regression rule and trade-offs: [`docs/continuous-perf.md`](docs/continuous-perf.md).

Summary: a path filter decides whether a push touches the backend; a 2-minute smoke tier runs on those PRs and compares **per-label p95** with a baseline (median of the last 5 `main` runs) using `analyze_jtl.py --baseline`. A regression is flagged only if p95 grows by more than 25 % **and** more than 15 ms, and only after a confirming re-run. Longer Load runs happen only when the smoke tier is suspicious or on merge; Stress, Spike and Endurance run nightly and weekly. The main trade-off is run cost against detection delay; the main risk is false alarms from a noisy shared runner. Thresholds are reasoned from within-run variation, since I have one run per scenario, and need calibration with repeated runs.

## 11. Agent Skill & demo

- Skill: `.claude/skills/eshop-perf-testing/` (`SKILL.md` + `scripts/analyze_jtl.py`). The same files are mirrored in `skill/eshop-perf-testing/` and must be kept identical.
- What it covers: reading the SUT context, the pitfalls found in the code (DB reset on start, lockout `+2`, plain-text passwords), CSV data design, plan parameters per scenario, non-GUI execution, analysis with SLA and baseline regression checks, feasible-vs-hallucinated classification of optimisations.
- Known limits: default thread counts are generic and were too low for this laptop (finding 2); `analyze_jtl.py` was first tested on synthetic data and later on the four real runs, which is how finding 5 was noticed.
- Demo video script: [`docs/demo-script.md`](docs/demo-script.md). Demo video (unlisted YouTube): https://youtu.be/Lu0KoKPWOS0 · Repo: https://github.com/UngDuong125/eshop-sut

## 12. AI Critique (200–300 words)

See `ai-audit/AI_CRITIQUE.md`.
