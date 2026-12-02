# AI Critique (200–300 words)

AI làm tốt phần thiết kế các plan và đọc đọc dữ liệu: khi tính lại percentile từ cột `elapsed` của `.jtl`, các số p95, số lỗi và mức bão hòa khoảng 1000 req/s đều khớp. Chỗ sai nằm ở phần diễn giải. Thứ nhất, AI mô tả RAM của node ở Stress là tăng đều (191 → 233 MB) và bỏ sót hai lần tụt 200 → 99 MB do garbage collection trong `resource.csv`. Thứ hai, nó nói phần CPU còn lại "chưa dùng" nên cluster tăng 50–80 %, trong khi Task Manager cho thấy cả máy đã 46 % vì JMeter chạy chung. Thứ ba, nó đề xuất cluster nhưng không để ý `database.js` gọi `DROP TABLE` mỗi lần khởi động, nên mỗi worker sẽ xóa dữ liệu. Các con số "hiệu quả kỳ vọng" (+20–40 %, +50–80 %) đều chưa đo. Ở vòng thiết kế, plan Load đầu tiên đăng ký user mới mỗi vòng lặp nên CSV không thật sự là danh tính đăng nhập, và mặc định Stress 300 thread quá thấp cho máy này.

Vì sao AI không bắt được? AI suy luận từ bảng tóm tắt và đoạn mã, không có thí nghiệm đối chứng, nên giả thuyết (fsync, CPU rảnh) được viết như sự thật. AI cũng không biết máy tôi, và con số mặc định là chung chung. Prompt lúc đầu cũng thiếu các ràng buộc ("login phải dùng CSV").

Nguyên tắc rút ra: coi kết quả AI là giả thuyết có kèm số liệu để kiểm tra, không phải kết luận. Luôn đối chiếu từng con số với log thô, và với mỗi đề xuất tối ưu phải hỏi "đã đo chưa, đọc code đã đủ chưa".
