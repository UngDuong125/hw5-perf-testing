# HW05 – Performance Testing (EShop) – 23120034

## Self-assessment
| No. | Criteria | Grade | Self |
|---|---|---|---|
| 1 | Task 1 – Load | 30 | 27 |
| 2 | Task 1 – Stress | 20 | 18 |
| 3 | Task 1 – Spike | 20 | 17 |
| 4 | Task 2 – AI analysis + misinterpretation hunt | 10 | 9 |
| 5 | Task 3 – Continuous perf testing proposal | 10 | 9 |
| 6 | Agent Skill | 10 | 5 |
| | **Total** | 100 | **85** |

## Test summary
- Workflow: register → login → categories/products → cart → apply-coupon → checkout
- Scenarios run: Load (50 VU, 5 min), Stress (0→1000 VU, 8 min), Spike (20→320 VU), Endurance (100 VU, 12 min); all 0 % errors
- Endpoint groups: auth-heavy (register/login), read-heavy (categories/products), transactional (cart/apply-coupon/checkout)
- Endurance threshold: saturation plateau ≈ 1000 req/s (Stress), p95 ≤ 1000 ms up to ~690 threads; 12-min soak at ~100 req/s stable, node RAM ceiling 176.6 MB (see REPORT §7 for the caveat)
- Bugs / perf issues: B1–B6, P1 listed in REPORT §8; GitHub Issues: [#12](https://github.com/UngDuong125/eshop-sut/issues/12), [#13](https://github.com/UngDuong125/eshop-sut/issues/13), [#14](https://github.com/UngDuong125/eshop-sut/issues/14), [#15](https://github.com/UngDuong125/eshop-sut/issues/15), [#16](https://github.com/UngDuong125/eshop-sut/issues/16), [#17](https://github.com/UngDuong125/eshop-sut/issues/17), comment on [#5](https://github.com/UngDuong125/eshop-sut/issues/5)
- Screenshots of the GitHub Issues page: `evidence/issues/github_issues_list.png`, `github_issue_{12..17,5}.png` (curl reproductions: `bug12..16_*.png`)
- PDFs: `pdf/REPORT.pdf`, `pdf/AI_AUDIT_REPORT.pdf` (with prompt log), `pdf/AI_CRITIQUE.pdf`
- Demo video: https://youtu.be/Lu0KoKPWOS0 (unlisted YouTube)
- Skill demo video: 
- Repo: https://github.com/UngDuong125/eshop-sut

- AI Audit: [report](ai-audit/AI_AUDIT_REPORT.md) · [full prompt log (33 interactions)](ai-audit/AI_AUDIT_APPENDIX_PROMPTS.md) · [AI critique](ai-audit/AI_CRITIQUE.md) · [git commit log](git_commit_log.txt)
- Report: [REPORT.md](REPORT.md) · CI proposal: [docs/continuous-perf.md](docs/continuous-perf.md) · Demo script: [docs/demo-script.md](docs/demo-script.md)


### Self-assessment rationale
- Load 27/30, Stress 18/20: plans, raw `.jtl`, HTML reports, resource and hardware evidence, lockout reset and endurance are complete. Points withheld because each scenario ran once (no variance) and the screenshots do not show every run's monitor in the same frame as the demo video.
- Spike 17/20: the spike peaks at about 320 req/s, roughly 31% of the 1000 req/s saturation seen in Stress, so it does not prove behaviour beyond capacity (REPORT §9, limitation C13).
- Task 2 9/10, Task 3 9/10: analysis and misinterpretation table use values from the raw logs; the CI proposal has a flow chart and trade-offs, but was not run in a real pipeline.
- Agent Skill 5/10: skill and analyzer script exist and were used, but there is no skill demo video as the assignment asks.
