# Báo cáo phân tích hiệu năng EShop SUT (Express + sqlite3) - HW05

Nguồn: 4 file `.jtl` + `resource.csv` trong `results/{load,stress,spike,endurance}`, cùng `server.js` (572 dòng) và `database.js` (119 dòng). Phần cứng: i3-1115G4 (2 core/4 luồng), JMeter và SUT chạy chung máy. `cpu_pct` là % trên tổng 4 logical core, nên 25% tương đương 1 core đầy tải. Số liệu độ trễ lấy từ `analysis.md` do `analyze_jtl.py` sinh; số liệu tài nguyên tôi tự tính lại từ `resource.csv`.

## 0. Lưu ý phương pháp

- **C0.1** Dòng `TOTAL` trong `analysis.md` có lẫn 1000 request `Setup POST /api/register` (avg 45-66 ms, p95 65-112 ms) ở giây đầu, nên p95 TOTAL của Load (39 ms), Spike (16 ms), Endurance (13 ms) bị kéo lên. Chỉ xét 7 bước nghiệp vụ thì p95 lớn nhất là 12 ms (Load, checkout), 13 ms (Spike), 18 ms (Endurance). Khi viết SLA nên dùng số theo từng label.
- **C0.2** Think time khác nhau giữa các kịch bản. Stress dùng 50-150 ms. Load/Spike/Endurance cho ~1 req/s/thread (Load 50 thread ~ 50 rps; Spike 320 thread ~ 320 rps). Vì vậy **số thread không so sánh được giữa các kịch bản; dùng RPS làm đơn vị năng lực**.
- **C0.3** `resource.csv` chỉ đo tiến trình node (SUT), không đo JMeter. CPU thực của máy cao hơn.

## 1. Tóm tắt kết quả từng kịch bản

| Kịch bản | Mẫu | Lỗi | Throughput | Avg | p95 | p99 | Max |
|---|---|---|---|---|---|---|---|
| Load (50 thread, ramp 60 s, 300 s) | 14.497 | 0 (0,0%) | 47,5 rps; plateau 49-51,6 | 5,9 ms | 39 ms (<=12 ms nếu bỏ Setup) | 59 ms | 86 ms |
| Stress (0->1000 thread/300 s, giữ tới 480 s) | 467.802 | 0 (0,0%) | 961 rps; plateau 900-1073 | 607,8 ms | 1409 ms | 1723 ms | 2299 ms |
| Spike (nền 20, +300 thread tại giây 90, 60 s) | 22.754 | 0 (0,0%) | 92,9 rps; đỉnh 316-320 | 5,0 ms | 16 ms | 54 ms | 83 ms |
| Endurance (100 thread, 720 s) | 69.421 | 0 (0,0%) | 95,5 rps; plateau 97-101,5 | 5,1 ms | 13 ms | 58 ms | 344 ms |

- **C1 Load: ổn định tuyệt đối.** 29/29 bucket 10 s đạt SLA; p95 theo bucket 8-10 ms từ giây 60 đến hết. Bước chậm nhất là `07 POST /api/checkout` (avg 8,4 ms, p95 12 ms), nhanh nhất là `05 POST /api/cart` (avg 1,5 ms). Không có điểm gãy ở 50 thread.
- **C2 Stress: không có điểm gãy theo lỗi, nhưng có điểm bão hoà rõ.** 467.802 mẫu, 0 lỗi HTTP và 0 lỗi DurationAssertion 3000 ms (max 2299 ms). Hệ thống suy giảm kiểu "xếp hàng": latency tăng gần tuyến tính theo thread, throughput phẳng.
  - **C2.1** Knee ở khoảng **150-185 thread** (giây 40-50): rps đã đạt 932-958 (~90-93% đỉnh), p95 110 và 208 ms. Sau đó thêm thread không thêm rps: giây 100 (352 thread) 1028 rps, p95 449 ms; giây 200 (687 thread) 1025 rps, p95 988 ms; giây 300 (1000 thread) 899 rps, p95 1736 ms.
  - **C2.2** Vi phạm SLA p95 <= 1000 ms đầu tiên ở giây 210 (719 thread, 996 rps, p95 1060 ms). Chỉ 20/47 bucket đạt SLA; rps cao nhất còn đạt là 1053 tại 619 thread.
  - **C2.3** Giữ 1000 thread (giây 300-480): p95 1476-1647 ms (bucket giây 300 là 1736), avg 865-969 ms, không tăng dần. Hệ thống ổn định ở trạng thái quá tải, không sụp đổ, không lỗi.
  - **C2.4** `06 POST /api/apply-coupon` tệ nhất: avg 980,7 ms, p95 1765 ms, gần gấp đôi các endpoint đọc (avg 553-679 ms, p95 1129-1369 ms). `05 POST /api/cart` nhanh nhất (avg 222,9 ms, p95 550 ms) vì không chạm DB.
- **C3 Spike: không suy giảm.** Tải vọt 20 -> 320 thread trong 5 s (bucket giây 90: 315 thread), rps tăng 20 -> 319 (x16) mà p95 vẫn 10 ms bằng mức nền (10 ms), 0 lỗi. Phục hồi: bucket giây 160 (sau hạ tải) p95 6 ms, rps 20,6, tức phục hồi ngay trong 10 s. Giới hạn: 320 rps chỉ bằng ~31% mức bão hoà 1000 rps của Stress, nên spike này chưa chạm quá tải (xem C13).
- **C4 Endurance: ổn định.** 71/71 bucket đạt SLA, 0 lỗi trong 720 s, rps 97-101,5. Có vài đợt nhiễu ngắn: giây 200 (p95 29 ms), 210 (avg 10,7 ms, p95 45 ms), 320 (avg 14,6 ms, p95 58 ms); max đơn lẻ 344 ms. Sau giây 440 p95 giảm từ 11-14 ms xuống 8-9 ms (avg ~2,5 ms) và giữ đến hết. Không có xu hướng xấu đi theo thời gian. Nguyên nhân của nhiễu và của cải thiện sau giây 440 chưa được xác định (giả thuyết: tác vụ nền Windows, JIT/GC); cần đo thêm.

## 2. Đề xuất ngưỡng hiệu năng cho phần cứng này

Cơ sở: Stress cho năng lực cực đại, Load/Endurance cho độ ổn định; JMeter chạy cùng máy nên số liệu thấp hơn khi tách máy.

| Ngưỡng | Đề xuất | Cơ sở số liệu |
|---|---|---|
| **SLA p95 (API nghiệp vụ)** | **<= 300 ms vận hành bình thường; <= 1000 ms giới hạn cứng** | Load/Endurance p95 nghiệp vụ 2-18 ms. Trong Stress p95 TOTAL chạm 310 ms ở giây 70 (251 thread, 974 rps) và vượt 1000 ms ở giây 210 (719 thread). |
| **SLA p99** | <= 600 ms ở mức tải khuyến nghị | Ước lượng: ở 352 thread/1028 rps p95 = 449 ms, nhân tỷ lệ p99/p95 toàn Stress (1723/1409 = 1,22). Không đo p99 theo bucket. |
| **Error rate** | <= 0,1% | 0 lỗi trên 574.474 mẫu của 4 file. |
| **RPS bão hoà** | **~1000-1050 rps** | Plateau Stress giây 40-480, đỉnh 1073 rps. |
| **RPS ổn định khuyến nghị** | **<= 700 rps (~70% bão hoà)** | Ở ~97% bão hoà (giây 60-70, 974-978 rps) p95 đã 224-310 ms; ở 612-832 rps (giây 20-30) p95 chỉ 23-57 ms. Dư 30% để giữ p95 < 300 ms. |
| **Ngưỡng thread** | **<= 150 thread** (tuyệt đối <= ~600) với think time 50-150 ms | Knee ở 150-185 thread (C2.1); SLA 1000 ms còn đạt ở 619 thread, vỡ ở 719. Với think time ~1 s thì tương ứng ~700 thread cho 700 rps. |
| **Ngưỡng RAM (working set node)** | **cảnh báo > 250 MB** (đề xuất hạn cứng 400 MB) | Đỉnh đo được 233,0 MB (Stress, 1000 kết nối; private 244,8 MB); các kịch bản khác đỉnh 174-180 MB. 400 MB là đề xuất của tôi (~1,7 lần đỉnh), không phải số đo. |
| **Ngưỡng CPU (node)** | cảnh báo > 15%; bão hoà ~25% | Stress: avg 17,5%, max 24,6% = 1 core/4 (C6). |
| **Ngưỡng handle** | cảnh báo > 1300 | Đỉnh 1216 ở 1000 kết nối; xấp xỉ 211 + số kết nối (C8). |

## 3. Nhận xét tài nguyên và rò rỉ bộ nhớ

- **C5 CPU thấp ở Load/Spike/Endurance.** Trung bình 2,4% / 3,4% / 4,0%; đỉnh 14,1% / 15,3% / 14,4% (chỉ node). Ở 50-320 rps SUT còn dư rất nhiều.
- **C6 Stress: nút cổ chai là event loop đơn luồng.** CPU node avg 17,5%, max 24,6%, xấp xỉ đúng 1/4 tổng 4 logical core = một luồng JS chạy 100%. Latency tăng tuyến tính còn throughput phẳng ~1000 rps là hệ quả của hàng đợi trước một server đơn luồng. Phần CPU còn lại (JMeter dùng một phần) chưa được SUT tận dụng, là cơ sở cho đề xuất cluster (T5).
- **C7 RAM trong Stress có giới hạn, không tăng vô hạn.** Working set 58,7 MB -> 185,9 MB trong ~40 s đầu, rồi chỉ 191 -> 233 MB trong 7 phút (~0,1 MB/s), kết thúc 229,5 MB. Tăng theo số kết nối đồng thời (bộ đệm socket/hàng đợi) hơn là theo thời gian.
- **C8 Handles bám theo số kết nối và được giải phóng.** Nền 211. Đỉnh: Load 262 (50 thread), Endurance 312 (100), Spike 532 (320), Stress 1216 (1000) tức ~+1 handle/thread JMeter (keep-alive). Cuối chạy về 211 (Load, Stress) hoặc 231-232 (Spike, Endurance). Số thread tiến trình ổn định 12-16. Kết luận: **không rò handle, không rò thread**.
- **C9 RAM tăng ở Load/Spike là hành vi heap V8, không phải rò rỉ.** Load: 54,1 -> 174,4 MB trong 300 s dù chỉ ~50 rps, rồi phẳng (173,6 MB lúc cuối). Spike: 57,7 -> 179,6 MB, phẳng ~178 MB sau khi spike hạ (giây 160 trở đi). Mức ~175-180 MB lặp lại ở 3 lần chạy độc lập, phù hợp với heap chưa bị GC/trim hơn là rò rỉ theo tải.
- **C10 Endurance là bằng chứng chính về rò rỉ.**
  1. Working set tăng 54,3 -> 176,6 MB trong ~4 phút đầu (18:20:03 -> 18:24:03), rồi **tụt về ~68 MB lúc 18:25:06** (giảm ~108 MB, ~61%) trong khi tải vẫn ~100 rps. Bộ nhớ tự giải phóng khi tải còn chạy, nên 176 MB là bộ nhớ thu hồi được, không phải bị giữ cứng.
  2. Sau cú tụt, working set đi từ 68,5 MB lên 77,9 MB trong ~7 phút, xu hướng khoảng **+1,3 MB/phút**, và phẳng ở các mẫu cuối (77,2 -> 77,9 MB).
  3. Hồi quy tuyến tính toàn 12 phút cho -4,4 MB/phút (âm do cú tụt) nên không dùng làm bằng chứng.
- **C11 Kết luận: không có bằng chứng rò rỉ nghiêm trọng, nhưng chưa loại trừ được rò rỉ chậm và có một nguồn tăng trưởng không giới hạn trong mã.** +1,3 MB/phút trong 7 phút, chỉ một chu kỳ GC quan sát, là chưa đủ để khẳng định hay bác bỏ; cần soak 2-4 giờ kèm `process.memoryUsage().heapUsed` sau `global.gc()`. Ứng viên cụ thể: `const userCarts = {}` (`server.js:15`) bị `push` ở `server.js:290-294` mỗi lần `POST /api/cart`, không bị xoá khi checkout (`server.js:297-308`), không giới hạn. Endurance có 9758 lần gọi nhưng mỗi phần tử chỉ vài chục đến vài trăm byte, nên giải thích tối đa vài MB, không hết +9,4 MB quan sát (ước lượng thô của tôi). Ở tải thật, đây vẫn là tăng trưởng tuyến tính theo số lần thêm giỏ (13,65 lần/s ở Endurance ~ 1,2 triệu lần/ngày).
- **C12** Baseline lành mạnh: working set lúc rảnh 54-58 MB; private cao hơn working set ~5% ở đỉnh là bình thường.
- **C13 Hạn chế của thiết kế thử nghiệm.** (a) Spike chỉ lên 320 rps (think time dài), ~1/3 năng lực bão hoà, nên chưa chứng minh được khả năng chịu và hồi phục khi spike vượt năng lực (ví dụ >1500 rps); nên làm lại với think time 50-150 ms như Stress. (b) Mỗi kịch bản chạy 1 lần, chưa đo được phương sai (các đợt nhiễu Endurance cho thấy có phương sai). (c) Tài nguyên chỉ đo node, thiếu JMeter và CPU toàn máy.

## 4. Đề xuất tối ưu hóa cho SUT

Hiệu quả kỳ vọng là **ước lượng của tôi, chưa được đo**; cần chạy lại Stress sau mỗi thay đổi để kiểm chứng.

- **T1. Bật SQLite WAL và `synchronous=NORMAL` (`database.js:5-11`).** Hiện chưa có PRAGMA nào. Bằng chứng: ghi chậm hơn đọc rõ ở tải thấp (Endurance: checkout avg 9,8 ms so với cart 1,9 ms, categories 3,1 ms; Load: checkout 8,4 ms so với 1,5-2,7 ms). Phần chênh ~6-7 ms là chi phí `INSERT` có fsync ở `server.js:300-307`. Thêm `db.run('PRAGMA journal_mode=WAL')` và `db.run('PRAGMA synchronous=NORMAL')`. Kỳ vọng: checkout còn ~2-4 ms, ghi không chặn đọc.
- **T2. Thêm chỉ mục (`database.js:41-46`, `50-61`, `74-81`).** (a) `coupon_usage(coupon_id, user_id)`: `apply-coupon` chạy `SELECT COUNT(*) ... WHERE coupon_id = ? AND user_id = ?` (`server.js:387-390`) trên bảng không có chỉ mục và chỉ tăng. (b) `UNIQUE INDEX users(email)`: login chạy `SELECT * FROM users WHERE email = ?` (`server.js:35`), cột `email` ở `database.js:53` chưa có index (đồng thời chặn đăng ký trùng). (c) `orders(user_id)` cho `my-orders` (`server.js:311-316`). Bảng hiện nhỏ (users ~1002 dòng) nên lợi ích hôm nay thấp, nhưng truy vấn là O(n); kỳ vọng giữ p95 login/apply-coupon phẳng khi dữ liệu tăng 100-1000 lần.
- **T3. Rút ngắn đường đi `apply-coupon` (`server.js:363-441`).** Endpoint chậm nhất trong Stress (avg 980,7 ms, p95 1765 ms, ~1,4-1,6 lần các endpoint đọc). Nguyên nhân hợp lý: hai truy vấn DB tuần tự (`coupons` ở `server.js:369`, rồi `coupon_usage` ở `server.js:387`). Gộp thành một truy vấn (subquery đếm) và cache bảng `coupons` (4 dòng, `database.js:105-111`) trong bộ nhớ. Kỳ vọng: bớt 1 round trip, độ trễ riêng của endpoint giảm ~30%, đưa nó về ngang nhóm đọc.
- **T4. Cache cho `GET /api/categories`, `/api/products`, `/api/products/:id` (`server.js:141-156`, `159-165`, `243-247`).** Dữ liệu gần như tĩnh (3 danh mục, 5 sản phẩm, `database.js:84-103`) nhưng mỗi request đều chạy `SELECT *`. Cache bộ nhớ TTL 30-60 s, vô hiệu hoá khi có POST/PUT/DELETE tương ứng, thêm `ETag`/`Cache-Control`. Trong Stress ba endpoint này chiếm ~43% request (200.442/467.802). Kỳ vọng: bỏ chi phí DB cho ~43% lưu lượng, rps bão hoà tăng khoảng 20-40%.
- **T5. Chạy `cluster` / nhiều worker (`server.js:568-570`, `app.listen`).** Bằng chứng C6: node dùng ~1 core/4 khi đã bão hoà ở ~1000 rps. Máy có 2 core vật lý và JMeter dùng chung nên chọn 2 worker. Cần đi kèm T1 (WAL) vì nhiều tiến trình cùng ghi một file SQLite, và đưa `userCarts` (`server.js:15`) ra khỏi bộ nhớ tiến trình (T7). Kỳ vọng: +50-80% rps bão hoà trên cùng máy (bị giới hạn bởi JMeter).
- **T6. Dùng `better-sqlite3` hoặc prepared statement dùng lại (`database.js:2`, mọi `db.get/all/run` trong `server.js`).** `sqlite3` chạy mỗi truy vấn qua threadpool libuv + callback, tốn chi phí chuyển ngữ cảnh cho truy vấn rất nhỏ như ở đây. `better-sqlite3` đồng bộ, thường nhanh hơn vài lần với truy vấn nhỏ. Kỳ vọng: giảm CPU/request, tăng rps bão hoà. Đây là thay đổi lớn nhất (viết lại callback) nên đặt sau T1-T4.
- **T7. Giới hạn giỏ hàng trong bộ nhớ (`server.js:15`, `290-294`, `297-308`).** Xoá giỏ sau checkout, giới hạn số phần tử mỗi giỏ (ví dụ 100), TTL theo thời gian không hoạt động, hoặc lưu bảng `cart_items`/Redis (bắt buộc nếu chạy cluster ở T5). Kỳ vọng: loại nguồn tăng RAM không giới hạn duy nhất đã thấy trong mã (C11); không ảnh hưởng latency (cart avg 1,9 ms).
- **T8. Giảm ghi thừa và payload thừa ở login (`server.js:35`, `47-50`, `52`).** (a) Mỗi login thành công đều `UPDATE users SET login_attempts = 0, locked_until = NULL` (`server.js:47-50`) dù thường đã bằng 0 và không chờ callback; chỉ cập nhật khi `user.login_attempts > 0` hoặc `locked_until` khác null. Ở Endurance đó là 9818 lần ghi/12 phút tranh khoá ghi SQLite với checkout. (b) `SELECT *` (`server.js:35`) và `res.json({... user})` (`server.js:52`) trả cả cột `password` dạng văn bản thô; chỉ chọn cột cần và loại `password` khỏi phản hồi (đồng thời là sửa lỗi bảo mật). Kỳ vọng: giảm ~13 ghi/s ở tải Endurance, phản hồi nhỏ hơn.

### Thứ tự ưu tiên

1. T1 + T2 + T8 (sửa nhỏ, rủi ro thấp, lợi ích rõ ở đường ghi).
2. T4 + T3 (tác động lớn nhất đến rps bão hoà và p95 khi quá tải).
3. T7 kèm soak test dài hơn để xác nhận C11.
4. T5, T6 (thay đổi kiến trúc), làm sau khi đã đo lại.

Sau mỗi bước, chạy lại 4 kịch bản và so với: rps bão hoà ~1000, p95 Stress 1409 ms, working set Stress 233 MB, `apply-coupon` p95 1765 ms.
