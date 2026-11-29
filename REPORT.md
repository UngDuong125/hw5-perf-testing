# HW05 Performance Testing Report
## 1. SUT & environment (hardware table, hostname)
## 2. Workflow & endpoint-group coverage
## 3. Test design (AI-assisted, step by step)
AI workflow so far (full prompts/outputs in `ai-audit/AI_AUDIT_REPORT.md`):
1. Spec reading → task list and endpoint-group mapping (Interaction 1).
2. Repo scaffold and skill guidance (Interaction 2).
3. Skill `skill/eshop-perf-testing` + `analyze_jtl.py`, grounded in the SUT source (Interaction 3).
4. CSV data + Load plan `testplans/23120034_Load_20261130.jmx` (Interaction 4).

Workflow: register → login → categories → products → product detail → cart → apply-coupon → checkout.
Coverage: auth-heavy = register/login; read-heavy = categories/products/product detail; transactional = cart/apply-coupon/checkout.
Data-driven: `data/users.csv`, `data/products.csv`, `data/coupons.csv` (unique email generated per iteration).
Listener per plan: Load = Aggregate Report; Stress = Summary Report; Spike = a third, different type.
### 3.1 Load  ### 3.2 Stress  ### 3.3 Spike
## 4. Review of AI-generated plans (what AI got wrong / why)
## 5. Results (per scenario: screenshots, .jtl, HTML report, resource usage)
## 6. Lockout reset procedure
## 7. Endurance threshold (10–15 min)
## 8. Bugs / performance issues (GitHub Issues links)
## 9. Task 2 – AI analysis & misinterpretation hunt
| # | AI claim | Correct value from .jtl | Why wrong |
|---|---|---|---|
### Optimization proposals: feasible vs hallucinated
## 10. Task 3 – Continuous performance testing proposal (flow chart, trade-offs)
## 11. Agent Skill & demo
## 12. AI Critique (200–300 words) → see ai-audit/AI_CRITIQUE.md
