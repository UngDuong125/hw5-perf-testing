# HW05 – Performance Testing (EShop) – 23120034

## Self-assessment
| No. | Criteria | Grade | Self |
|---|---|---|---|
| 1 | Task 1 – Load | 30 | |
| 2 | Task 1 – Stress | 20 | |
| 3 | Task 1 – Spike | 20 | |
| 4 | Task 2 – AI analysis + misinterpretation hunt | 10 | |
| 5 | Task 3 – Continuous perf testing proposal | 10 | |
| 6 | Agent Skill | 10 | |

## Test summary
- Workflow: register → login → categories/products → cart → apply-coupon → checkout
- Scenarios run: Load (50 VU, 5 min), Stress (0→1000 VU, 8 min), Spike (20→320 VU), Endurance (100 VU, 12 min); all 0 % errors
- Endpoint groups: auth-heavy (register/login), read-heavy (categories/products), transactional (cart/apply-coupon/checkout)
- Endurance threshold: saturation plateau ≈ 1000 req/s (Stress), p95 ≤ 1000 ms up to ~690 threads; 12-min soak at ~100 req/s stable, node RAM ceiling 176.6 MB (see REPORT §7 for the caveat)
- Bugs / perf issues: B1–B6, P1 listed in REPORT §8; GitHub Issues: [#12](https://github.com/UngDuong125/eshop-sut/issues/12), [#13](https://github.com/UngDuong125/eshop-sut/issues/13), [#14](https://github.com/UngDuong125/eshop-sut/issues/14), [#15](https://github.com/UngDuong125/eshop-sut/issues/15), [#16](https://github.com/UngDuong125/eshop-sut/issues/16), [#17](https://github.com/UngDuong125/eshop-sut/issues/17), comment on [#5](https://github.com/UngDuong125/eshop-sut/issues/5)
- Demo video: TODO (unlisted YouTube)
- Skill demo video: TODO
- Repo: TODO

- Report: [REPORT.md](REPORT.md) · CI proposal: [docs/continuous-perf.md](docs/continuous-perf.md) · Demo script: [docs/demo-script.md](docs/demo-script.md)
