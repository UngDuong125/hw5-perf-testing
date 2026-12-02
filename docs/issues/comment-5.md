Reproduced again on 2026-12-02 on a fresh DB:
```
POST /api/apply-coupon {"code":"SAVE10","total_amount":1000000,"user_id":2}
-> {"success":true,"coupon_id":1,"discount_amount":-9000000,"final_amount":10000000,"message":"Áp dụng thành công! Giảm 10%"}
```
The 10 % coupon makes a 1,000,000 ₫ order cost 10,000,000 ₫. It is excluded from the performance-test data for this reason (HW05).
