# Task 3 – Continuous Performance Testing proposal

Goal: watch the commits of the SUT (`ttbhanh/eshop-sut`), decide whether a commit needs a performance run, and flag **p95 regressions** automatically, without paying for a 15-minute soak on every push.

The numbers below come from my own runs on the ASUS VivoBook (i3-1115G4, JMeter and SUT on the same machine, see `docs/hardware.md`). They are used to set realistic thresholds, not copied from a generic template.

## 1. Flow chart

```mermaid
flowchart TD
    A[Push / PR to eshop-sut] --> B{Files changed?}
    B -- "docs, README, frontend only" --> Z1[Skip perf job<br/>post 'perf skipped' status]
    B -- "backend/**, package.json,<br/>database.js, server.js" --> C[Tier 1 – Smoke perf<br/>20 VU, 60 s, ~2 min]
    C --> D{Functional errors?<br/>error% > 0 or assertion fails}
    D -- yes --> F1[FAIL: functional regression<br/>block merge, not a perf alarm]
    D -- no --> E[analyze_jtl.py --baseline main.json<br/>compare p95 per label]
    E --> G{p95 > baseline x 1.25<br/>AND delta > 15 ms?}
    G -- no --> H[PASS: store result as artifact]
    G -- yes --> I[Re-run once on a fresh SUT<br/>same runner, same commit]
    I --> J{Regression confirmed<br/>in 2 of 2 runs?}
    J -- no --> K[Mark FLAKY, warn only<br/>log noise sample]
    J -- yes --> L[Tier 2 – Load 50 VU, 5 min<br/>on the PR]
    L --> M{p95 > baseline x 1.25<br/>or error > 1%?}
    M -- yes --> N[FAIL the PR check<br/>comment: label, old vs new p95,<br/>link to HTML report + .jtl]
    M -- no --> H
    H --> O{Merged into main?}
    O -- yes --> P[Update baseline.json<br/>median of the last 5 main runs]
    P --> Q[Nightly: Stress + Spike<br/>Weekly: Endurance 12 min]
    Q --> R{Capacity dropped > 15%?<br/>stable RPS or knee thread count}
    R -- yes --> S[Open issue automatically]
    R -- no --> T[Done]
```

## 2. How the pipeline decides whether to run

| Trigger | What runs | Cost | Why |
|---|---|---|---|
| Any push / PR | Path filter only (a few seconds) | ~0 | Do not start JMeter for a README edit |
| PR touching `backend/**` | **Tier 1 smoke** (20 VU, 60 s) | ~2 min | Catches obvious regressions, e.g. a new full-table query in `GET /api/products` |
| Tier 1 suspicious | Re-run once, then **Tier 2 Load** (50 VU, 5 min) | ~6 min | Only pay for the longer run when there is a signal |
| Merge to `main` | Load, then refresh the baseline | ~6 min | Baseline must come from `main`, never from a PR branch |
| Nightly | Stress (ramp to 1000 VU) + Spike | ~15 min | Capacity checks are too slow and noisy for PRs |
| Weekly | Endurance 12 min at a fixed load | ~15 min | Memory growth shows only over time |

Implementation: one GitHub Actions workflow that checks out `eshop-sut`, starts `node server.js` (the DB is re-seeded on every start, so every run begins clean), runs `jmeter -n` with the three `.jmx` plans from this repo and calls `skill/eshop-perf-testing/scripts/analyze_jtl.py --baseline`. The script exits with code 2 on an SLA or regression violation, and the job turns that into a failed check.

## 3. Regression rule (how a p95 regression is flagged)

A regression is flagged for **a label** (not for the TOTAL row) when both conditions hold:

1. `p95_new > 1.25 × p95_baseline`, and
2. `p95_new − p95_baseline > 15 ms`.

Reasons, taken from my data:

- **Per label, not TOTAL.** In `results/load/analysis.md` the TOTAL p95 is 39 ms while every workflow label has p95 ≤ 12 ms. The TOTAL row is polluted by the 1000 setUp `register` calls (p95 65 ms). A gate on TOTAL would react to the setup group, not to the workflow.
- **Absolute floor.** Most labels sit at 2–12 ms p95 under Load. A relative rule alone would fire on 3 ms → 4 ms (+33 %), which is scheduler noise on a shared laptop. The 15 ms floor ignores that.
- **Confirm by re-run.** A single spike must not block a merge. In the endurance run the p95 of the 10 s buckets jumped from about 12 ms to 58 ms for one bucket (t = 320 s), after a smaller 21–45 ms bump at t = 180–210 s, and returned to normal each time, with 0 % errors. A rule that fires on one bucket would raise a false alarm. The gate uses the whole-run p95 per label and requires 2 of 2 runs.
- **Baseline = median of the last 5 `main` runs**, so one lucky or unlucky run does not move it.
- **Same-load comparison only.** Baseline and candidate use the same thread count and think time. Comparing a 50-VU run with a 100-VU run measures the load, not the code (login p95 went from 4 ms at 50 VU to 11 ms at 100 VU in my own runs).

Capacity gate (nightly): the stress run on this machine reached a plateau of about 1000 req/s from about 280 threads, and p95 passed 1000 ms around t = 210 s (719 threads). The nightly job compares the plateau RPS and the thread count where p95 first exceeds the SLA; a drop of more than 15 % opens an issue.

## 4. Trade-offs

| Topic | Choice | Cost / risk | Mitigation |
|---|---|---|---|
| **Run cost** | Tiered: smoke on PRs, heavy tests nightly/weekly | A slow regression that only shows at 1000 VU is found a day later, not on the PR | Nightly job bisects to the commit range; PRs touching DB code (`database.js`) go straight to Tier 2 |
| **False alarms** | Per-label rule, 25 % + 15 ms, confirmed by re-run | Higher thresholds miss small regressions (< 25 %) | Track a slow trend across baseline history; alert if the baseline drifts up 3 runs in a row |
| **Noisy runner** | Hosted CI runners share CPU; my laptop already showed single-bucket spikes | Absolute numbers differ from a dedicated machine | Compare only against baselines from the same runner type; ideally one self-hosted runner for perf |
| **Load generator on the same machine** | Needed for cost reasons | JMeter competes with the SUT for CPU, so capacity numbers are lower than reality | Use capacity numbers as a relative trend, never as an SLA promise |
| **Test data** | Fresh DB each run (SUT re-seeds on start) | Does not show behaviour with a large, aged database | Weekly run with a pre-filled DB (e.g. 100k orders) |
| **Maintenance** | Plans are code in the repo, parameters via `-J` | Plans rot when the API changes | The smoke tier has assertions on response bodies, so a changed API fails loudly as a functional error |
| **Blocking vs advisory** | Tier 1 is advisory for the first 2 weeks, then blocking | Slower initial adoption | Use the first weeks to collect real noise numbers and tune the 25 % / 15 ms thresholds |

## 5. Honest limits of this proposal

- I only have **one run per scenario**, so the 25 % / 15 ms thresholds are reasoned from within-run bucket variation, not from measured run-to-run variance. The first step after adopting the pipeline is to run Tier 1 about 20 times on `main` and set the thresholds from the observed spread.
- The pipeline is a design. It was not executed in a real CI system in this homework.
