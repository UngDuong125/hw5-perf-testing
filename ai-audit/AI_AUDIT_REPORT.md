# AI Audit Report – HW05 Performance Testing

I use AI tools for the following tasks:

- **Tool**: Claude Code (VS Code extension), CLI agent by Anthropic
- **Models**: Claude Sonnet 5.5 (`claude-sonnet-5-5`), Claude Opus 5.5 (`claude-opus-5-5`, switched via `/model` for Interaction 3)
- **Date**: 2026-11-30
- **Time**: _TODO – fill in from the Claude Code session history (the chat log does not record clock time)_
- **Other tools declared**: JMeter 5.6.3 (to be installed), Windows Task Manager, Python 3 (analyze_jtl.py)

Verbatim prompts are in Vietnamese. "Human review" lists what the student still has to verify or did verify.

---

## Interaction 1 – Read the HW05 spec and list the tasks
- **Model**: Claude Sonnet 5.5
- **Prompt** (with a screenshot of the selected workflow row attached):
  > hãy đọc và liệt kê các công việc của hw5, trên hình là phần tui chọn
- **Attached image**: row 2 of the workflow table – "Đăng ký → đăng nhập → duyệt danh mục & sản phẩm → thêm vào giỏ → áp mã giảm giá → đặt hàng", endpoints `POST /api/register`, `POST /api/login`, `GET /api/categories`, `GET /api/products`, `POST /api/cart`, `POST /api/apply-coupon`, `POST /api/checkout`.
- **AI actions**: located `Homeworks/HW05/2026.HW05.Performance Testing_En.pdf`, extracted text with `pdftotext`, read it.
- **AI output (summary)**: Vietnamese task list for Task 1 (Load/Stress/Spike plans, CSV data-driven, 3 distinct listeners, file naming `{StudentID}_{ScenarioType}_{YYYYMMDD}`, evidence, endurance 10–15 min, demo video ≥ 6 min, GitHub Issues), Task 2 (AI analysis, misinterpretation hunt, feasible/hallucinated optimizations), Task 3 (CI proposal with flow chart), Agent Skill, AI Audit/Critique, git log, README, zip naming, anti-AI-cheat constraints. Mapped the chosen workflow to auth-heavy / read-heavy / transactional groups and warned that register needs unique data and that login lockout must be handled.
- **Human review**: _TODO – student to confirm the list matches the PDF; student chose the workflow._

## Interaction 2 – Scaffold the HW05 repo + how to create a skill
- **Model**: Claude Sonnet 5.5
- **Prompt**:
  > dựng khưng thư mục, nếu tui muốn tạo skill thì phải làm sao?
- **AI actions**: inspected `D:\KiemThuPM` (found `hw04-eshop-automation`, `eshop-sut`, zip names), created `D:\KiemThuPM\hw05-eshop-performance` with `testplans/ data/ results/{load,stress,spike,endurance}/html evidence/{screenshots,hardware} ai-audit/prompts docs/ scripts/ skill/eshop-perf-testing`, plus templates `README.md` (self-assessment table), `REPORT.md` (12-section skeleton), `AI_AUDIT_REPORT.md`, `AI_CRITIQUE.md`, `docs/*.md`, empty CSVs, `.gitignore`; `git init` + first commit.
- **AI output (summary)**: explained that a Claude Code skill is a folder with `SKILL.md` (frontmatter `name`/`description` + instructions) placed in `.claude/skills/` (project) or `~/.claude/skills/` (user), bundling scripts/templates, and suggested making the skill log to the audit report.
- **Assumption made by AI**: student ID `23120034`, inferred from the HW04 zip filename. _Student to confirm._
- **Human review**: _TODO_

## Interaction 3 – Write SKILL.md and analyze_jtl.py
- **Model**: Claude Opus 5.5
- **Prompt**:
  > viết SKILL.md và analyze_jtl.py luôn đi
- **AI actions**: read `eshop-sut/backend/server.js` and `database.js` to ground the skill in real SUT behaviour; wrote `skill/eshop-perf-testing/SKILL.md` and `skill/eshop-perf-testing/scripts/analyze_jtl.py`; tested the script on synthetic `.jtl` files (percentiles, time-series buckets, SLA check, baseline regression, exit code 2 on violation); committed.
- **AI output (summary)**:
  - `SKILL.md`: 7-step workflow (context → SUT pitfalls → CSV data → 3+1 test plans → non-GUI run → analysis → optimization classification → regression gate/audit), parameter table for Load/Stress/Spike/Endurance, metric-interpretation traps.
  - `analyze_jtl.py`: stdlib-only; per-label avg/p50/p90/p95/p99/max/error%/throughput, error breakdown, time-series buckets, endurance threshold, SLA check, `--baseline` p95 regression, `--exclude-tc`, JSON/Markdown output.
  - SUT observations claimed by the AI (**student must verify against real runs before citing**): DB is dropped and re-seeded on every server start (restart = reset incl. lockout); a wrong password adds `login_attempts += 2`, locking for 180 s after the 2nd failure (403); `users.email` not UNIQUE; no index on `users.email`; carts held in an in-memory object never cleared; `percent` coupon computes `total * (1 - discount_value)` giving a negative discount and `final_amount > total`; `GET /api/products/:id` returns 200 `{}` for a missing id.
- **Verification done by the AI**: script run on generated data only – **not** on a real JMeter `.jtl`.
- **Known limitation / possible AI error to review**: the sentence about coupon `max_uses_per_user` was first written incorrectly and was corrected in the same session after re-reading `server.js` (usage is only recorded by `POST /api/coupon-usage`). Thread/ramp-up numbers in the SKILL.md table are generic defaults, not measured on this hardware.
- **Human review**: _TODO_

## Interaction 4 – CSV data + Load test plan
- **Model**: Claude Sonnet 5.5
- **Prompt**:
  > ok tạo CSV và test plan Load luôn đi
- **AI actions**: read seed data in `database.js`; found JMeter not installed (Java 21 present); generated `data/users.csv` (100 rows), `data/products.csv` (5 rows), `data/coupons.csv` (`BIGBUY`, `VIP100` only – `SAVE10` excluded because of the percent-coupon bug); generated `testplans/23120034_Load_20261130.jmx` with a throw-away Python generator and checked it is well-formed XML; committed.
- **AI output (summary)**: 8-sampler workflow (register → login → categories → products → product detail → cart → apply-coupon → checkout), 3 CSV Data Set Configs (recycle, share all threads), Groovy PreProcessor generating a unique email, JSON Extractors (`userId`, `token`, `finalAmount`), Response + JSON Path + Duration assertions, Uniform Random Timer 500–1500 ms, defaults 50 threads / 60 s ramp-up / 300 s, parameters overridable with `-J`, Aggregate Report listener.
- **Verification done by the AI**: XML parse + sampler/CSV listing only. **The plan has never been opened in or run by JMeter.**
- **Human review – to do**: open in JMeter GUI, smoke test (1 thread, 30 s, 0 % error), review thread count / ramp-up / think time for this hardware, record every fix below.

---

## Findings log (student fills while reviewing)
| # | Plan / file | What the AI got wrong or missed | Why (prompt quality / model limitation / endpoint trait) | Fix applied |
|---|---|---|---|---|
| 1–6 | see `REPORT.md` section 4 | | | |

---

## Interactions 5+ (session of 2026-12-01)

> The Stress/Spike plan generation (`tools_gen_plans.py`), the run scripts and the four test runs were done in an earlier Claude Code session whose prompts are **not in this log**. **TODO (student):** copy those prompts and outputs from the Claude Code history of that session (id starts `a5a95b47`). Times are not recorded by the tool; fill them in from the history.

## Interaction 5 – Check what is missing
- **Model**: Claude Sonnet 5.5 (Claude Code, VS Code extension) · **Date**: 2026-12-01
- **Prompt**: > hãy kiểm tra các tác vụ còn thiếu
- **AI output (summary)**: compared the assignment PDF with the repo; listed missing items (report text, Task 2, Task 3, critique, audit gaps, hardware screenshot, videos, GitHub Issues, commit split).
- **Human review**: TODO – student to confirm the list.

## Interaction 6 – Write report, CI proposal, critique, AI analysis, commits, demo script
- **Model**: Claude Sonnet 5.5 · **Date**: 2026-12-01
- **Prompt**: > viết nội dung REPORT.md, continuous-perf.md, AI_CRITIQUE.md, chạy AI phân tích rồi lập bảng misinterpretation từ .jtl thật, và chia commit vào 1 nhánh riêng, cùng với đó là tạo kịch bản để quay video demo
- **AI actions**: created branch `feat/report-and-analysis`; split earlier uncommitted work into commits; wrote `docs/continuous-perf.md`, `docs/demo-script.md`, `REPORT.md`, `ai-audit/AI_CRITIQUE.md`; ran Interaction 7; recomputed numbers from the raw `.jtl`/`resource.csv`/source to check the analysis; built the misinterpretation and feasibility tables.
- **Human review**: TODO – student must read REPORT sections 4, 7, 8, 9 and the critique, and replace anything that does not match their own experience (the critique is written in first person from the evidence but was drafted by the AI).

## Interaction 7 – Independent AI analysis of the .jtl logs (Task 2)
- **Tool/model**: Claude Code sub-agent (general-purpose), fresh context · **Date**: 2026-12-01
- **Prompt** (verbatim, Vietnamese):
  > Bạn là kỹ sư performance. Hãy phân tích 4 file JMeter .jtl (CSV) trong d:\KiemThuPM\hw05-eshop-performanceesults\{load,stress,spike,endurance}\*.jtl (kèm resource.csv cùng thư mục: cpu_pct là % trên tổng 4 logical core, working_set_mb là RAM của tiến trình node SUT). SUT là Express + sqlite3 ở d:\KiemThuPM\eshop-sutackend\server.js, laptop i3-1115G4 (2 core/4 luồng), JMeter và SUT chạy cùng máy. Kịch bản: Load = 50 thread, ramp 60s, 300s; Stress = ramp 0->1000 thread trong 300s, giữ tới 480s; Spike = nền 20 thread, vọt lên +300 thread trong 5s tại giây 90 giữ 60s; Endurance = 100 thread, 720s.
  > Việc cần làm (chỉ ĐỌC dữ liệu…): 1. Tóm tắt kết quả mỗi kịch bản. 2. Đề xuất ngưỡng hiệu năng (SLA p95, RPS tối đa ổn định, ngưỡng thread, ngưỡng RAM). 3. Nhận xét tài nguyên và rò rỉ bộ nhớ. 4. Đề xuất 6–8 tối ưu hóa cho SUT (đọc server.js/database.js). Trả lời bằng tiếng Việt, Markdown, đánh số các nhận định (C1, C2...).
  (The prompt as sent was slightly longer: it also forbade editing repo files and asked to save the report to a scratchpad file.)
- **AI output**: full text in `ai-audit/ai_analysis_raw.md`, unedited.
- **Human review**: see REPORT section 9 (5 misreadings were found (M1–M5) plus a script caveat; T5 cluster proposal rejected as stated).
