"""Generate Stress and Spike plans from the Load plan (same workflow, different load shape/listener)."""
import re, pathlib
d = pathlib.Path(__file__).parent / "testplans"
s = (d / "23120034_Load_20261130.jmx").read_text(encoding="utf8")

# split out the thread group + its hashTree
a = s.index("<ThreadGroup ")
tg_end = s.index("</ThreadGroup>") + len("</ThreadGroup>")
ht_start = tg_end
# find the matching </hashTree> of the thread group's hashTree
depth, i = 0, ht_start
for m in re.finditer(r"<hashTree/>|<hashTree>|</hashTree>", s[ht_start:]):
    t = m.group()
    if t == "<hashTree>": depth += 1
    elif t == "</hashTree>":
        depth -= 1
        if depth == 0:
            ht_end = ht_start + m.end(); break
tg_block = s[a:ht_end]
body = s[ht_end:]
pre = s[:a]

def tg(name, threads, ramp, dur, delay):
    t = tg_block.replace("Load - e2e shopper", name)
    t = re.sub(r'(ThreadGroup.num_threads">)[^<]*', r'\g<1>' + threads, t)
    t = re.sub(r'(ThreadGroup.ramp_time">)[^<]*', r'\g<1>' + ramp, t)
    t = re.sub(r'(ThreadGroup.duration">)[^<]*', r'\g<1>' + dur, t)
    t = re.sub(r'(ThreadGroup.delay">)[^<]*', r'\g<1>' + delay, t)
    return t

def listener(body, guiclass, testclass, name):
    return (body.replace('guiclass="StatVisualizer" testclass="ResultCollector" testname="Aggregate Report"',
                         f'guiclass="{guiclass}" testclass="{testclass}" testname="{name}"'))

def plan(name, comment, groups, gui, tclass, lname):
    p = pre.replace("23120034_Load_20261130", name)
    p = re.sub(r'(TestPlan.comments">)[^<]*', r'\g<1>' + comment, p, count=1)
    return p + groups + listener(body, gui, tclass, lname)

stress = plan("23120034_Stress_20261130",
  "Stress: ramp users far beyond Load to find breaking point (error rate / p95 knee). Override -Jthreads(default 1000) -Jrampup(300) -Jduration(480) -Jthink_min_ms(50) -Jthink_range_ms(100) -Jhost -Jport -Jsla_ms. Listener: Summary Report.",
  tg("Stress - ramping shoppers", "${__P(threads,1000)}", "${__P(rampup,300)}", "${__P(duration,480)}", "0"),
  "SummaryReport", "ResultCollector", "Summary Report")
stress = stress.replace('${__P(think_min_ms,500)}', '${__P(think_min_ms,50)}').replace('${__P(think_range_ms,1000)}', '${__P(think_range_ms,100)}')

spike_groups = (tg("Spike - baseline", "${__P(base_threads,20)}", "${__P(base_rampup,10)}", "${__P(duration,240)}", "0")
              + tg("Spike - burst", "${__P(spike_threads,300)}", "${__P(spike_rampup,5)}", "${__P(spike_duration,60)}", "${__P(spike_delay,90)}"))
spike = plan("23120034_Spike_20261130",
  "Spike: baseline load plus a sudden burst. Override -Jbase_threads(20) -Jspike_threads(300) -Jspike_rampup(5) -Jspike_delay(90) -Jspike_duration(60 s, total incl. delay is delay+duration) -Jduration(240) -Jhost -Jport -Jsla_ms. Listener: Graph Results.",
  spike_groups, "GraphVisualizer", "ResultCollector", "Graph Results")
(d / "23120034_Stress_20261130.jmx").write_text(stress, encoding="utf8")
(d / "23120034_Spike_20261130.jmx").write_text(spike, encoding="utf8")
