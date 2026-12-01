"""Plot node CPU / RAM (results/<name>/resource.csv) and JMeter latency+throughput (<name>.jtl) per scenario."""
import csv, sys, pathlib, collections
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
root = pathlib.Path(__file__).resolve().parent.parent
out = root / "evidence" / "screenshots"; out.mkdir(parents=True, exist_ok=True)
for name in sys.argv[1:]:
    d = root / "results" / name
    r = list(csv.DictReader(open(d / "resource.csv")))
    t = [i * 2 for i in range(len(r))]
    cpu = [float(x["cpu_pct"]) for x in r]; mem = [float(x["working_set_mb"]) for x in r]
    b = collections.defaultdict(lambda: [0, 0, 0.0]); t0 = None
    for x in csv.DictReader(open(d / f"{name}.jtl", encoding="utf-8-sig")):
        if x["label"].startswith("Setup"): continue
        ts = int(x["timeStamp"]); t0 = ts if t0 is None else min(t0, ts)
    for x in csv.DictReader(open(d / f"{name}.jtl", encoding="utf-8-sig")):
        if x["label"].startswith("Setup"): continue
        k = (int(x["timeStamp"]) - t0) // 10000
        b[k][0] += 1; b[k][1] += x["success"] != "true"; b[k][2] += int(x["elapsed"])
    ks = sorted(b)
    fig, ax = plt.subplots(3, 1, figsize=(10, 8), sharex=False)
    ax[0].plot(t, cpu); ax[0].set_ylabel("node CPU % (of 4 logical)"); ax[0].set_title(f"{name}: backend (node) resource usage, sampled every 2 s")
    ax[1].plot(t, mem, color="tab:green"); ax[1].set_ylabel("node RAM (MB)")
    ax[2].plot([k * 10 for k in ks], [b[k][0] / 10 for k in ks], label="req/s")
    ax[2].plot([k * 10 for k in ks], [b[k][2] / max(b[k][0], 1) for k in ks], label="avg ms"); ax[2].legend(); ax[2].set_xlabel("seconds since start")
    fig.tight_layout(); fig.savefig(out / f"{name}_resources.png", dpi=110); plt.close(fig)
    print(name, "peak cpu", max(cpu), "peak mem", max(mem))
