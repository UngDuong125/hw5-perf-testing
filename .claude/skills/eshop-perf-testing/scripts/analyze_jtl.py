#!/usr/bin/env python3
"""analyze_jtl.py - deterministic metrics from JMeter .jtl (CSV) logs.

Stdlib only (Python 3.8+). The AI must quote numbers from this script's output,
never compute percentiles "by eye" from the raw log.

Usage
-----
  # summary for one run (Markdown to stdout, JSON next to it)
  python analyze_jtl.py results/load/23120034_Load_20261130.jtl

  # time series (10 s buckets) + SLA check + endurance threshold
  python analyze_jtl.py run.jtl --bucket 10 --sla-p95 1000 --sla-err 1

  # regression check (Task 3): current vs baseline, flag p95 +20%
  python analyze_jtl.py current.jtl --baseline baseline.jtl --regress-pct 20

  # exclude Transaction Controller parent samples (avoid double counting)
  python analyze_jtl.py run.jtl --exclude-tc

Exit code: 0 = OK, 2 = SLA violated or p95 regression detected (for CI gates).

Definitions (so the numbers can be defended at the oral exam)
----------------------------------------------------------
* elapsed           : JMeter `elapsed` column, ms (time to last byte).
* percentile        : nearest-rank on sorted elapsed values, same rule as the
                      JMeter HTML dashboard (ceil(p/100 * n)-th value).
* error             : `success` column == false (assertion failures count too,
                      not only HTTP >= 400).
* throughput (req/s): samples / (last end - first start) of that label,
                      where end = timeStamp + elapsed.
* active threads    : max `allThreads` seen (concurrent VUs across groups).
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import os
import sys
from collections import Counter, defaultdict

REQUIRED = ("timeStamp", "elapsed", "label", "success")


# ---------------------------------------------------------------- parsing
def load(path: str, exclude_tc: bool = False) -> list[dict]:
    rows = []
    with open(path, newline="", encoding="utf-8-sig") as f:
        sample = f.read(4096)
        f.seek(0)
        if sample.lstrip().startswith("<"):
            sys.exit(f"{path}: XML .jtl not supported - save as CSV "
                     "(jmeter.save.saveservice.output_format=csv)")
        reader = csv.DictReader(f)
        missing = [c for c in REQUIRED if c not in (reader.fieldnames or [])]
        if missing:
            sys.exit(f"{path}: missing columns {missing}. "
                     "Run JMeter with the default CSV header enabled.")
        for r in reader:
            try:
                ts = int(r["timeStamp"])
                el = int(r["elapsed"])
            except (TypeError, ValueError):
                continue  # broken / truncated line (e.g. JMeter killed)
            msg = r.get("responseMessage") or ""
            is_tc = msg.startswith("Number of samples in transaction")
            if exclude_tc and is_tc:
                continue
            rows.append({
                "ts": ts,
                "end": ts + el,
                "elapsed": el,
                "label": r["label"],
                "code": r.get("responseCode", ""),
                "ok": r["success"].strip().lower() == "true",
                "msg": msg,
                "bytes": int(r.get("bytes") or 0),
                "threads": int(r.get("allThreads") or 0),
                "latency": int(r.get("Latency") or 0),
                "connect": int(r.get("Connect") or 0),
                "tc": is_tc,
            })
    if not rows:
        sys.exit(f"{path}: no samples parsed")
    rows.sort(key=lambda x: x["ts"])
    return rows


# ---------------------------------------------------------------- metrics
def pct(sorted_vals: list[int], p: float) -> int:
    if not sorted_vals:
        return 0
    k = max(1, math.ceil(p / 100.0 * len(sorted_vals)))
    return sorted_vals[k - 1]


def stats(rows: list[dict]) -> dict:
    el = sorted(r["elapsed"] for r in rows)
    n = len(el)
    errs = sum(1 for r in rows if not r["ok"])
    t0 = min(r["ts"] for r in rows)
    t1 = max(r["end"] for r in rows)
    dur = max((t1 - t0) / 1000.0, 0.001)
    mean = sum(el) / n
    sd = math.sqrt(sum((x - mean) ** 2 for x in el) / n)
    return {
        "samples": n,
        "errors": errs,
        "error_pct": round(100.0 * errs / n, 2),
        "avg_ms": round(mean, 1),
        "min_ms": el[0],
        "p50_ms": pct(el, 50),
        "p90_ms": pct(el, 90),
        "p95_ms": pct(el, 95),
        "p99_ms": pct(el, 99),
        "max_ms": el[-1],
        "stdev_ms": round(sd, 1),
        "throughput_rps": round(n / dur, 2),
        "recv_kb_s": round(sum(r["bytes"] for r in rows) / 1024.0 / dur, 2),
        "duration_s": round(dur, 1),
        "max_threads": max(r["threads"] for r in rows),
    }


def by_label(rows: list[dict]) -> dict:
    groups = defaultdict(list)
    for r in rows:
        groups[r["label"]].append(r)
    return {k: stats(v) for k, v in groups.items()}


def error_breakdown(rows: list[dict], top: int = 15) -> list[dict]:
    c = Counter((r["label"], r["code"], r["msg"][:80])
                for r in rows if not r["ok"])
    return [{"label": l, "code": code, "message": m, "count": n}
            for (l, code, m), n in c.most_common(top)]


def timeseries(rows: list[dict], bucket_s: int) -> list[dict]:
    t0 = rows[0]["ts"]
    buckets = defaultdict(list)
    for r in rows:
        buckets[(r["ts"] - t0) // (bucket_s * 1000)].append(r)
    out = []
    for b in sorted(buckets):
        rs = buckets[b]
        el = sorted(r["elapsed"] for r in rs)
        errs = sum(1 for r in rs if not r["ok"])
        out.append({
            "t_s": b * bucket_s,
            "rps": round(len(rs) / bucket_s, 2),
            "p95_ms": pct(el, 95),
            "avg_ms": round(sum(el) / len(el), 1),
            "error_pct": round(100.0 * errs / len(rs), 2),
            "threads": max(r["threads"] for r in rs),
        })
    return out


def endurance_threshold(ts: list[dict], sla_p95: int, sla_err: float) -> dict:
    """Highest bucket RPS that still met the SLA, and the first bucket
    that broke it (the 'knee'). Ignores the first and last bucket
    (ramp-up / ramp-down are partial)."""
    core = ts[1:-1] if len(ts) > 2 else ts
    stable = [b for b in core if b["p95_ms"] <= sla_p95 and b["error_pct"] <= sla_err]
    broken = [b for b in core if not (b["p95_ms"] <= sla_p95 and b["error_pct"] <= sla_err)]
    return {
        "sla": {"p95_ms": sla_p95, "error_pct": sla_err},
        "stable_buckets": len(stable),
        "total_buckets": len(core),
        "max_stable_rps": max((b["rps"] for b in stable), default=0),
        "threads_at_max_stable": max(stable, key=lambda b: b["rps"])["threads"] if stable else 0,
        "first_breach": broken[0] if broken else None,
    }


def compare(cur: dict, base: dict, regress_pct: float) -> list[dict]:
    out = []
    for label, c in cur.items():
        b = base.get(label)
        if not b or b["p95_ms"] == 0:
            continue
        delta = 100.0 * (c["p95_ms"] - b["p95_ms"]) / b["p95_ms"]
        out.append({
            "label": label,
            "base_p95": b["p95_ms"],
            "cur_p95": c["p95_ms"],
            "delta_pct": round(delta, 1),
            "regression": delta > regress_pct,
        })
    return out


# ---------------------------------------------------------------- output
def md_table(headers: list[str], rows: list[list]) -> str:
    lines = ["| " + " | ".join(headers) + " |",
             "|" + "|".join("---" for _ in headers) + "|"]
    lines += ["| " + " | ".join(str(x) for x in r) + " |" for r in rows]
    return "\n".join(lines)


def render(report: dict) -> str:
    o = report["overall"]
    cols = ["samples", "errors", "error_pct", "avg_ms", "p50_ms", "p90_ms",
            "p95_ms", "p99_ms", "max_ms", "throughput_rps"]
    out = [f"# JTL analysis - `{report['file']}`", "",
           f"Duration {o['duration_s']} s, max active threads {o['max_threads']}, "
           f"TC parents excluded: {report['exclude_tc']}", "",
           "## Per label", "",
           md_table(["label"] + cols,
                    [[k] + [v[c] for c in cols] for k, v in report["labels"].items()]
                    + [["**TOTAL**"] + [o[c] for c in cols]]), ""]
    if report["errors"]:
        out += ["## Errors (top)", "",
                md_table(["label", "code", "message", "count"],
                         [[e["label"], e["code"], e["message"], e["count"]]
                          for e in report["errors"]]), ""]
    if report.get("timeseries"):
        out += [f"## Time series ({report['bucket_s']} s buckets)", "",
                md_table(["t_s", "threads", "rps", "avg_ms", "p95_ms", "error_pct"],
                         [[b[k] for k in ("t_s", "threads", "rps", "avg_ms", "p95_ms", "error_pct")]
                          for b in report["timeseries"]]), ""]
    if report.get("endurance"):
        e = report["endurance"]
        out += ["## Endurance threshold", "",
                f"- SLA: p95 <= {e['sla']['p95_ms']} ms and error <= {e['sla']['error_pct']} %",
                f"- Stable buckets: {e['stable_buckets']}/{e['total_buckets']}",
                f"- Max stable RPS: **{e['max_stable_rps']}** at {e['threads_at_max_stable']} threads",
                f"- First SLA breach: {e['first_breach']}", ""]
    if report.get("sla_violations") is not None:
        v = report["sla_violations"]
        out += ["## SLA check (per label)", "",
                "PASS" if not v else md_table(["label", "p95_ms", "error_pct"],
                                              [[x["label"], x["p95_ms"], x["error_pct"]] for x in v]), ""]
    if report.get("comparison"):
        out += [f"## p95 regression vs baseline (threshold +{report['regress_pct']} %)", "",
                md_table(["label", "base_p95", "cur_p95", "delta_pct", "regression"],
                         [[c[k] for k in ("label", "base_p95", "cur_p95", "delta_pct", "regression")]
                          for c in report["comparison"]]), ""]
    return "\n".join(out)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("jtl")
    ap.add_argument("--exclude-tc", action="store_true",
                    help="drop Transaction Controller parent samples")
    ap.add_argument("--bucket", type=int, default=0,
                    help="time-series bucket size in seconds (0 = off)")
    ap.add_argument("--sla-p95", type=int, help="SLA p95 in ms")
    ap.add_argument("--sla-err", type=float, default=1.0, help="SLA error %% (default 1)")
    ap.add_argument("--baseline", help="baseline .jtl for p95 regression check")
    ap.add_argument("--regress-pct", type=float, default=20.0)
    ap.add_argument("--json", help="write JSON here (default: <jtl>.analysis.json)")
    ap.add_argument("--md", help="write Markdown here (default: stdout only)")
    a = ap.parse_args()

    rows = load(a.jtl, a.exclude_tc)
    report = {
        "file": os.path.basename(a.jtl),
        "exclude_tc": a.exclude_tc,
        "overall": stats(rows),
        "labels": by_label(rows),
        "errors": error_breakdown(rows),
    }
    fail = False
    if a.bucket:
        report["bucket_s"] = a.bucket
        report["timeseries"] = timeseries(rows, a.bucket)
        if a.sla_p95:
            report["endurance"] = endurance_threshold(report["timeseries"], a.sla_p95, a.sla_err)
    if a.sla_p95:
        v = [{"label": k, **s} for k, s in report["labels"].items()
             if s["p95_ms"] > a.sla_p95 or s["error_pct"] > a.sla_err]
        report["sla_violations"] = v
        fail |= bool(v)
    if a.baseline:
        base = by_label(load(a.baseline, a.exclude_tc))
        report["regress_pct"] = a.regress_pct
        report["comparison"] = compare(report["labels"], base, a.regress_pct)
        fail |= any(c["regression"] for c in report["comparison"])

    md = render(report)
    print(md)
    if a.md:
        with open(a.md, "w", encoding="utf-8") as f:
            f.write(md + "\n")
    with open(a.json or a.jtl + ".analysis.json", "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    return 2 if fail else 0


if __name__ == "__main__":
    sys.exit(main())
