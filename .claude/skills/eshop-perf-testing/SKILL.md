---
name: eshop-perf-testing
description: Thiết kế, chạy và phân tích performance test (Load / Stress / Spike / Endurance) bằng JMeter cho REST API — mặc định là EShop SUT (Express + SQLite, cổng 3000). Dùng khi người dùng nói "perf test", "load test", "stress test", "spike test", "soak/endurance", "test plan JMeter", "phân tích .jtl", "tìm ngưỡng chịu tải", "p95 regression", hoặc muốn áp quy trình HW05 cho một nhóm endpoint mới.
---

# EShop Performance Testing

Quy trình 7 bước, **dừng lại ở cuối mỗi bước để người dùng review** — đây là yêu cầu "AI-first nhưng từng bước" của đề, không gộp nhiều bước vào một lượt trả lời.

Mọi con số hiệu năng (p95, error %, RPS…) **phải lấy từ output của `scripts/analyze_jtl.py`**, không tự ước lượng từ log thô. Khi trích số, ghi kèm tên file `.jtl` nguồn.

## Bước 0 — Thu thập bối cảnh
Hỏi (nếu chưa biết): MSSV, workflow, danh sách endpoint, công cụ (JMeter mặc định), cấu hình máy. Đọc source backend để xác nhận method/path/body/status code thật — **không đoán endpoint**.

Phân loại từng endpoint vào 3 nhóm và giải thích lý do:
| Nhóm | Đặc trưng | Ví dụ EShop |
|---|---|---|
| Auth-heavy | ghi DB + logic khóa tài khoản, sinh JWT | `POST /api/register`, `POST /api/login` |
| Read-heavy | SELECT, không cần token | `GET /api/categories`, `GET /api/products[?search=]` |
| Transactional | cần token, ghi state | `POST /api/cart`, `POST /api/apply-coupon`, `POST /api/checkout` |

## Bước 1 — Kiến thức SUT bắt buộc kiểm tra (EShop)
Những điểm AI hay bỏ sót; đối chiếu lại với `backend/server.js` nếu SUT đã đổi:
- **DB reset khi khởi động**: `database.js` gọi `initDatabase()` (DROP + seed) mỗi lần start → restart backend = reset dữ liệu và lockout. Đây là cách reset chuẩn giữa các run; ghi lại vào `docs/lockout-reset.md`.
- **Lockout**: sai mật khẩu cộng `login_attempts += 2` (không phải +1) → khóa 180 s ở lần sai thứ 2, trả **403**. Test plan không được cố ý gửi sai mật khẩu với tài khoản dùng chung; nếu muốn đo lockout thì dùng nhóm tài khoản riêng.
- **Register**: `users.email` không UNIQUE → đăng ký trùng vẫn 200 (bug chức năng, ghi Issue). Vẫn phải sinh email duy nhất mỗi iteration (`${__UUID()}` hoặc `${__threadNum}_${__counter}`), vì login lấy dòng đầu tiên trùng email.
- **Không có index trên `users.email`** → login là full-scan; bảng users phình theo số lần register trong run → latency login tăng dần theo thời gian (quan sát được ở soak test).
- **Giỏ hàng lưu trong RAM** (`userCarts`, không bao giờ xóa, kể cả sau checkout) → memory của tiến trình node tăng tuyến tính → theo dõi ở Task Manager khi chạy endurance.
- **Checkout** chỉ đọc `total_amount`, `shipping_address` từ body — không kiểm tra giỏ. **apply-coupon** không cần token, gửi `code`, `total_amount`, `user_id`; `SAVE10` cần `total_amount > 300000`, `BIGBUY` > 500000; `max_uses_per_user = 1` nhưng lượt dùng chỉ được ghi khi gọi riêng `POST /api/coupon-usage` → nếu workflow không gọi endpoint này thì coupon áp dụng được vô hạn. Coupon `percent` tính `discount = total * (1 - 10)` → discount âm, `final_amount` **lớn hơn** tổng tiền (bug chức năng; assertion `final_amount < total_amount` sẽ bắt được).
- `GET /api/products/:id` trả **200 `{}`** khi không tồn tại → assertion chỉ kiểm status là quá yếu; phải assert JSON có `id`.
- Seed: admin `admin@eshop.com / Admin123!`, user `test@eshop.com / Test1234!`; 2 category; coupon `SAVE10`, `BIGBUY`.

## Bước 2 — Dữ liệu CSV
Sinh trong `data/`:
- `users.csv` — `name,email,password` (≥ số VU tối đa của Stress/Spike; email duy nhất, có tiền tố run để không trùng giữa các lần chạy).
- `products.csv` — `productId,price` lấy từ `GET /api/products` thật.
- `coupons.csv` — `code,total_amount` (kèm cả trường hợp hợp lệ và chưa đủ min để kiểm assertion).

CSV Data Set Config: `Recycle on EOF = true`, `Stop thread on EOF = false`, `Sharing mode = All threads`. Giải thích lựa chọn này trong báo cáo.

## Bước 3 — Thiết kế 3 (+1) test plan
Cùng một workflow, chỉ khác Thread Group. Đề xuất mặc định cho laptop cá nhân — **phải điều chỉnh theo kết quả chạy thử (smoke 1 VU)** và ghi lý do:

| Scenario | Thread Group | Threads | Ramp-up | Duration / Hold | Think time |
|---|---|---|---|---|---|
| Load | Thread Group | 20–50 (tải "bình thường") | 60 s | 5 phút | Uniform Random 1–3 s |
| Stress | Concurrency/Stepping TG | 50 → 300, bậc +50 mỗi 60 s | theo bậc | tới khi error > 5 % hoặc p95 vượt SLA rõ rệt | 0.5–1 s |
| Spike | Ultimate TG (hoặc 2 TG) | nền 20 → vọt 200–300 trong ≤ 5 s | 5 s | giữ 60 s rồi hạ, quan sát hồi phục 60 s | 0.5–1 s |
| Endurance | Thread Group | ~70–80 % mức Load ổn định cao nhất | 60 s | 10–15 phút | 1–3 s |

Cấu trúc trong plan:
1. HTTP Request Defaults (`localhost:3000`), HTTP Header Manager (`Content-Type: application/json`).
2. CSV Data Set Config ×3.
3. `POST /api/register` → `POST /api/login` + **JSON Extractor** `$.token` → Header Manager `Authorization: Bearer ${token}` cho các request sau.
4. `GET /api/categories`, `GET /api/products` (+ JSON Extractor lấy id ngẫu nhiên nếu không dùng CSV).
5. `POST /api/cart` → `POST /api/apply-coupon` (JSON Extractor `$.final_amount`) → `POST /api/checkout` với `total_amount=${final_amount}`.
6. Assertions: Response Code + **JSON Assertion** (`$.token` tồn tại; `$.orderId` tồn tại; `$.success == true`…) + Duration Assertion theo SLA.
7. Think time: Uniform Random Timer giữa các bước (không đặt trong Transaction Controller nếu bật "include timers").
8. Mỗi plan một listener **khác loại**: Load → Aggregate Report, Stress → Summary Report, Spike → View Results Tree *(chỉ bật khi debug, tắt khi chạy non-GUI)* — hoặc thay bằng Response Time Graph.
9. Tên file: `{MSSV}_{Load|Stress|Spike}_{YYYYMMDD}.jmx` trong `testplans/`.

Sau khi sinh plan, **tự liệt kê ít nhất 5 điểm có thể sai** (ramp-up, think time, assertion yếu, thiếu xử lý lockout, extractor sai path, CSV hết dòng…) để người dùng kiểm tra — phần "AI got wrong" của báo cáo do người dùng viết, AI chỉ gợi ý chỗ cần soi.

## Bước 4 — Chạy (non-GUI)
```bash
# 1. restart backend để reset DB + lockout
cd eshop-sut/backend && node server.js
# 2. smoke 1 VU trước, đảm bảo 0 % lỗi chức năng
# 3. chạy thật
jmeter -n -t testplans/<plan>.jmx -l results/<type>/<plan>.jtl -e -o results/<type>/html
```
Nhắc người dùng: mở Task Manager (tab Details, lọc `node.exe`) cùng khung hình với JMeter để chụp ảnh và quay video; ghi lại thời điểm bắt đầu/kết thúc mỗi run. **Không bao giờ tự tạo hoặc chỉnh sửa file `.jtl`, ảnh chụp, video, báo cáo phần cứng** — đó là bằng chứng do người dùng tạo.

## Bước 5 — Phân tích
```bash
python scripts/analyze_jtl.py results/load/<plan>.jtl --exclude-tc --bucket 10 --sla-p95 1000 --sla-err 1 --md results/load/analysis.md
```
- Trích số từ bảng output; mỗi nhận định phải trỏ tới label + cột cụ thể.
- Bẫy diễn giải phải tránh (và là chỗ cần soi khi review AI khác ở Task 2):
  - Average ≠ p95; đừng kết luận "nhanh" từ average khi p99/max cao.
  - Throughput của TOTAL là tổng các label, không phải "số order/giây".
  - Transaction Controller parent bị đếm trùng nếu không `--exclude-tc`.
  - Error % gồm cả assertion fail, không chỉ HTTP 5xx; 401/403 do lockout là lỗi dữ liệu test, không phải lỗi tải.
  - RPS giảm khi tăng thread = đã qua điểm bão hòa, không phải "server nhàn hơn".
  - Bucket đầu/cuối là ramp-up/ramp-down, không dùng để tính ngưỡng.
- Endurance: dùng mục "Endurance threshold" (max stable RPS, số thread tương ứng) + đỉnh RAM node.exe từ Task Manager.

## Bước 6 — Đề xuất tối ưu & phân loại
Mỗi đề xuất phải trỏ được tới dòng code/schema cụ thể. Phân loại:
- **Feasible** nếu có bằng chứng trong code (vd. thêm `CREATE INDEX idx_users_email ON users(email)`; `PRAGMA journal_mode=WAL` vì sqlite3 mặc định rollback-journal; dọn `userCarts` sau checkout).
- **Hallucinated** nếu giả định thứ SUT không có (vd. "tăng connection pool" — node-sqlite3 dùng 1 connection, không có pool; "bật Redis cache đang có sẵn"; "tối ưu ORM query" — không dùng ORM).

## Bước 7 — Regression gate (Task 3) & audit
- So sánh với baseline: `python scripts/analyze_jtl.py cur.jtl --baseline base.jtl --regress-pct 20` → exit code 2 nếu p95 tăng > 20 % → dùng làm bước fail trong CI.
- Sau mỗi bước, nối vào `ai-audit/AI_AUDIT_REPORT.md` một mục: tool, thời gian (ISO), prompt của người dùng, tóm tắt output, người dùng đã sửa gì.
- Gợi ý commit tách theo bước: `test(load): add load plan`, `test(stress): …`, `docs(analysis): AI analysis + review`, `docs(ci): continuous perf proposal`.
