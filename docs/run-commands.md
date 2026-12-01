# Run commands (run from repo root; SUT must be running on :3000)

Results go in `results/<scenario>/` (created empty already). Delete the old `.jtl`/`report` before re-running.

## Stress (Summary Report listener)
jmeter -n -t testplans/23120034_Stress_20261130.jmx -l results/stress/stress.jtl -e -o results/stress/report -j results/stress/jmeter.log

## Spike (Graph Results listener)
jmeter -n -t testplans/23120034_Spike_20261130.jmx -l results/spike/spike.jtl -e -o results/spike/report -j results/spike/jmeter.log

## Analyze
python skill/eshop-perf-testing/scripts/analyze_jtl.py results/stress/stress.jtl
python skill/eshop-perf-testing/scripts/analyze_jtl.py results/spike/spike.jtl

Reset the login lockout / DB between runs (see docs/lockout-reset.md).
Tune with -J props, e.g. `-Jthreads=500 -Jspike_threads=500`.
