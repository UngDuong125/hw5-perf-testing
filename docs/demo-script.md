# Kịch bản quay video demo HW05

Yêu cầu của đề: video YouTube **unlisted**, tổng **≥ 6 phút** (được chia mỗi kịch bản một clip), **JMeter và resource monitor cùng một khung hình**, **giọng thuyết minh tiếng Việt của chính bạn**, hostname trùng các bài trước. Video thứ hai là demo Agent Skill.

Tổng quan:

| Clip | Nội dung | Thời lượng quay | Ghi chú chạy |
|---|---|---|---|
| 0 | Giới thiệu + phần cứng | 1:00 | `hostname`, dxdiag, Task Manager |
| 1 | Load | 2:00 | chạy rút gọn `-Jduration=90` |
| 2 | Stress | 2:30 | chạy rút gọn `-Jrampup=90 -Jduration=150` |
| 3 | Spike | 2:00 | chạy rút gọn `-Jduration=130 -Jspike_delay=40 -Jspike_duration=40` |
| 4 | Endurance (cho xem kết quả đã chạy) | 1:00 | mở `results/endurance`, không chạy lại 12 phút |
| 5 | Kết quả AI + misinterpretation + CI | 1:30 | mở `REPORT.md` mục 9–10 |
| Skill | Demo Agent Skill (video riêng) | 4–5 phút | xem phần cuối |

Tổng clip 0–5 ≈ 10 phút, vượt mốc 6 phút. Nếu nộp một video duy nhất thì ghép các clip theo thứ tự.

> **Trung thực khi quay:** các lần chạy rút gọn chỉ để minh họa trực tiếp. Hãy nói rõ trong lời thuyết minh rằng số liệu chính thức nằm trong `results/<scenario>/` (đã chạy đủ thời lượng). Không cắt ghép để giả làm một lần chạy dài.

---

## Chuẩn bị (làm trước khi bấm quay)

1. Đóng ứng dụng thừa, tắt thông báo (Focus assist), phóng to chữ console (Ctrl + lăn chuột).
2. Mở **Task Manager** (tab *Hiệu năng* → CPU) và tab *Chi tiết* (tìm `node.exe`, bật cột *Bộ nhớ (working set)* và *Số xử lý*). Kéo Task Manager sang **nửa trái** màn hình.
3. Mở terminal PowerShell ở **nửa phải**, `cd D:\KiemThuPM\hw05-eshop-performance`.
4. Khởi động ghi hình (OBS hoặc Xbox Game Bar `Win + Alt + R`), bật micro.
5. **Dùng tên run khác `demo_*`** để không xóa kết quả chính thức: `run_scenario.ps1` thực hiện `Remove-Item results\<Name>` trước khi chạy. Nếu bạn dùng `-Name load` thì thư mục `results\load` (bằng chứng chính thức) sẽ bị xóa.

   ```powershell
   $sut = "D:\KiemThuPM\eshop-sut\backend"   # thư mục chứa server.js
   ```
6. Thư mục `results\demo_*` là sản phẩm phụ của việc quay, không commit (`results/demo_*/` đã nằm trong `.gitignore`).

---

## Clip 0 – Giới thiệu và phần cứng (≈ 1:00)

**Hình:** terminal + Task Manager.

```powershell
hostname
Get-CimInstance Win32_Processor | Select Name,NumberOfCores,NumberOfLogicalProcessors
Get-CimInstance Win32_ComputerSystem | Select Model,@{n='RAM_GB';e={[math]::Round($_.TotalPhysicalMemory/1GB,1)}}
dxdiag    # chụp/hiển thị cửa sổ System, rồi đóng
```

**Lời thuyết minh gợi ý:**
> "Em là [Họ tên], MSSV 23120034. Bài HW05 kiểm thử hiệu năng hệ thống EShop. Máy em tên là … (đọc hostname), chip Core i3-1115G4, 2 nhân 4 luồng, RAM 15,7 GB. JMeter và SUT chạy trên cùng một máy nên hai bên tranh CPU với nhau, em sẽ lưu ý điều này khi đọc kết quả. Workflow gồm: đăng nhập, xem danh mục và sản phẩm, xem chi tiết, thêm giỏ, áp coupon, thanh toán – bao phủ cả ba nhóm endpoint: auth-heavy, read-heavy và transactional."

Chụp thêm ảnh dxdiag lưu vào `evidence/hardware/dxdiag.png` (đề yêu cầu).

---

## Clip 1 – Load (≈ 2:00)

**Hình:** Task Manager bên trái, console JMeter + terminal bên phải.

```powershell
powershell -File scripts\run_scenario.ps1 -Name demo_load -Plan 23120034_Load_20261130.jmx -RunDir $sut -Props "-Jduration=90"
```

(Mở cửa sổ thứ hai để xem tiến độ: `Get-Content results\demo_load\jmeter.console.txt -Wait -Tail 15`. Cửa sổ này phải nằm cùng khung với Task Manager.)

**Điểm cần nói:**
1. Mở nhanh `testplans/23120034_Load_20261130.jmx` (hoặc trong JMeter GUI): 50 thread, ramp-up 60 s, think time ngẫu nhiên 0,5–1,5 s, 3 CSV Data Set, listener **Aggregate Report**.
2. Trong lúc chạy: chỉ vào cột `Active:` tăng dần, `Err: 0`, và CPU/RAM của `node.exe` trong Task Manager.
3. Nói: "Load là tải bình thường. Kết quả chính thức (5 phút): 14.497 mẫu, 0 % lỗi, p95 mỗi bước ≤ 12 ms, node dùng RAM tối đa 174 MB."
4. Mở `results\load\report\index.html` cho thấy dashboard HTML (đây là report view).

---

## Clip 2 – Stress (≈ 2:30)

```powershell
powershell -File scripts\run_scenario.ps1 -Name demo_stress -Plan 23120034_Stress_20261130.jmx -RunDir $sut -Props "-Jrampup=90 -Jduration=150"
```

**Điểm cần nói:**
1. Plan Stress: tăng đến 1000 thread, think time chỉ 50–150 ms, listener **Summary Report**.
2. Chỉ vào throughput đạt khoảng 1000 req/s rồi **đi ngang** (plateau) dù số thread vẫn tăng, còn thời gian phản hồi tăng dần.
3. Chỉ vào Task Manager: CPU tổng khoảng 46 %, nhưng `node.exe` chỉ dùng khoảng 1 trên 4 luồng logic (≈ 25 %) → Node chạy đơn luồng, đây là điểm nghẽn. Phần CPU còn lại là JMeter.
4. Nêu kết quả chính thức (8 phút, 1000 thread): 467.802 mẫu, **0 % lỗi**, p95 tổng 1409 ms, p95 vượt 1000 ms từ giây thứ 210 (719 thread). Nói rõ: "Em không tìm được điểm gãy theo tỷ lệ lỗi; hệ thống không trả lỗi mà chỉ chậm dần."
5. Nhắc về lockout: "Kịch bản dùng đúng mật khẩu nên không kích hoạt khóa tài khoản." Rồi chuyển sang phần lockout bên dưới.

### Cảnh thử lockout (≈ 30–40 s, chèn vào cuối clip Stress)

Mục đích: chứng minh em hiểu và xử lý được cơ chế khóa (đề yêu cầu ghi lại các bước reset).

```powershell
# SUT đang chạy ở :3000. Gửi 2 lần sai mật khẩu (SUT cộng login_attempts += 2 mỗi lần sai)
$body = '{"email":"perf_user_0001@eshop.test","password":"wrong"}'   # đổi thành một email có trong data\users.csv
1..2 | % { Invoke-WebRequest -Uri http://localhost:3000/api/login -Method POST -ContentType 'application/json' -Body $body -SkipHttpErrorCheck | % StatusCode }
# Lần 3 đăng nhập ĐÚNG mật khẩu cũng bị 403 vì tài khoản đang khóa 180 s
```

Sau đó reset: dừng SUT, chạy lại `node server.js` (DB được drop và seed lại), hoặc để `run_scenario.ps1` làm tự động ở lần chạy sau. Chụp màn hình mã 401, 401, 403 vào `evidence/screenshots/lockout.png`.

> Kiểm tra trước khi quay: lấy email thật trong `data\users.csv` và xác nhận 3 mã trả về. Phần SKILL ghi lần sai thứ hai đã khóa (do `+2`), nên có thể lần 2 đã trả 401 rồi lần 3 mới là 403. Nói đúng điều quan sát được trên màn hình.

---

## Clip 3 – Spike (≈ 2:00)

```powershell
powershell -File scripts\run_scenario.ps1 -Name demo_spike -Plan 23120034_Spike_20261130.jmx -RunDir $sut -Props "-Jduration=130 -Jspike_delay=40 -Jspike_duration=40"
```

**Điểm cần nói:**
1. Plan Spike: nền 20 thread, tại giây 90 (bản demo: giây 40) thêm 300 thread trong 5 s, giữ 60 s (bản demo: 40 s) rồi hạ. Listener **Graph Results**.
2. Trong clip: chỉ khoảnh khắc `Active` nhảy từ 20 lên ~320 và throughput từ 20 lên ~320 req/s.
3. Kết quả chính thức: p95 giữ 10 ms trong lúc đỉnh, 0 % lỗi, và sau khi hạ tải p95 về 6 ms, tức là hồi phục ngay.
4. Giải thích vì sao ở mức này chưa gây lỗi: think time 0,5–1,5 s làm 320 thread chỉ tạo khoảng 320 req/s, thấp hơn nhiều mức bão hòa 1000 req/s của Stress.

---

## Clip 4 – Endurance (≈ 1:00, không chạy lại)

Mở `results\endurance\analysis.md` và `evidence\screenshots\endurance_resources.png`.

**Điểm cần nói:**
- 100 thread, 12 phút, 69.421 mẫu, 0 % lỗi, p95 tổng 13 ms; RAM node tăng từ 54 MB lên khoảng 175 MB rồi dao động theo chu kỳ GC (có lúc xuống khoảng 70 MB), không tăng đều → không thấy dấu hiệu rò rỉ trong 12 phút.
- **Phải nói rõ hạn chế:** con số "max stable RPS = 101,5" của endurance bị giới hạn bởi tải mà 100 thread tạo ra (think time 0,5–1,5 s), không phải giới hạn của máy. Ngưỡng của máy là khoảng 1000 req/s từ kịch bản Stress.

---

## Clip 5 – Phân tích AI và đề xuất CI (≈ 1:30)

Mở `REPORT.md` mục 9 (bảng misinterpretation) và 10 (`docs/continuous-perf.md`, flow chart Mermaid trong trình xem Markdown).

**Điểm cần nói:** đọc hai hoặc ba dòng misinterpretation, mỗi dòng nêu số trong `.jtl` thật; nêu một đề xuất tối ưu được phân loại feasible và một đề xuất hallucinated, kèm lý do; chốt bằng flow chart CI và quy tắc p95 (tăng hơn 25 % và hơn 15 ms, xác nhận hai lần).

---

## Video Agent Skill (≈ 4–5 phút, link riêng)

Đề yêu cầu cho thấy skill được dùng "từ đầu đến cuối trên một nhóm endpoint hoàn chỉnh".

1. **Giới thiệu skill (30 s):** mở `.claude/skills/eshop-perf-testing/SKILL.md`, nói qua phần `description` (khi nào skill được kích hoạt) và 7 bước.
2. **Kích hoạt skill trong Claude Code (1 phút):** mở phiên Claude Code ở thư mục repo, gõ yêu cầu bằng tiếng Việt, ví dụ:
   > "Dùng skill eshop-perf-testing cho nhóm endpoint đọc nhiều: GET /api/products, GET /api/products/{id} và GET /api/categories. Sinh CSV, plan Load, chạy non-GUI rồi phân tích."
   Cho thấy Claude nạp skill, đọc `server.js`, sinh plan và liệt kê ít nhất 5 điểm có thể sai (bước review trong SKILL.md).
3. **Chạy (1,5 phút):** để skill chạy `jmeter -n` rút gọn (1 phút) với `results\demo_skill`, Task Manager vẫn trong khung hình.
4. **Phân tích (1 phút):** chạy `python .claude\skills\eshop-perf-testing\scripts\analyze_jtl.py results\demo_skill\<file>.jtl --sla-p95 1000` và cho thấy bảng theo label, kiểm tra SLA, mã thoát.
5. **Kết (30 s):** nêu giới hạn của skill (số thread mặc định là chung chung, cần chỉnh theo máy; chưa kiểm thử trên máy khác).

> Lưu ý: nên chọn nhóm endpoint **khác** workflow chính (ví dụ read-heavy riêng) để thấy skill dùng lại được, rồi xóa `results\demo_skill` hoặc không commit nó.

---

## Sau khi quay

1. Đăng YouTube ở chế độ **Không công khai (Unlisted)**, đặt tiêu đề `HW05 - 23120034 - Performance Testing`.
2. Dán link vào `README.md` (mục *Demo video*, *Skill demo video*) và `REPORT.md` mục 11.
3. Dọn `results\demo_*` nếu không muốn nộp.
4. Kiểm tra checklist: [ ] tool và Task Manager cùng khung hình; [ ] có giọng nói của chính bạn; [ ] hostname xuất hiện; [ ] tổng ≥ 6 phút; [ ] đã nói rõ phần nào chạy rút gọn.
