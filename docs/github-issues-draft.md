# Draft GitHub Issues for `UngDuong125/eshop-sut`

Status: **filed on 2026-12-02 as #12–#17 (comment on #5).** Every functional/security bug below was reproduced on 2026-12-02 against a clean copy of `backend/` (fresh DB, `node server.js`, requests sent with `curl`). The output shown is the real output. Admin credentials are redacted in the text.

Existing issues #1–#11 (from HW04) use the title format `[FR-xx][BUG-nn] …`. These drafts continue that format (BUG-12 onward) and add a `PERF-01` item.

Not filed on purpose: the percent-coupon bug (`SAVE10` gives a negative discount). It already exists as **#5 `[FR-09][BUG-05]`**. Suggested action: add the comment at the end instead of a duplicate issue.

Screenshots: the assignment asks for screenshots. Paste a screenshot of the terminal output into each issue after it is created (GitHub accepts paste or drag-and-drop into the comment box); I cannot upload images through the API. Suggested screenshot is named in each draft.

---

## 1. `[FR-02][BUG-12] Account is locked after the 2nd wrong password instead of the 3rd`

**Steps**
1. Register a user `t1@x.com` / `Pass@123`.
2. `POST /api/login` with a wrong password twice.
3. `POST /api/login` with the correct password.

**Actual**
```
wrong #1 -> 401
wrong #2 -> 401
{"error":"Tài khoản đã bị khóa. Vui lòng thử lại sau."}
correct pw -> 403
```

**Expected**: the account locks after 3 failed attempts (FR-02); the third attempt with the correct password should succeed after only 2 failures.

**Cause**: `backend/server.js`, login handler: `const newAttempts = user.login_attempts + 2;` and the lock is set when `newAttempts >= 3`. The counter should increase by 1.

**Impact**: users are locked for 180 s one attempt too early; also makes load tests that mistype a password lock accounts quickly.

Screenshot to attach: `bug12_lockout.png` (the terminal output above).

---

## 2. `[FR-06][BUG-13] GET /api/products/:id returns 200 with {} for an unknown id, and price type differs by id`

**Steps**
```
curl -i localhost:3000/api/products/9999
curl localhost:3000/api/products/1
curl localhost:3000/api/products/2
```

**Actual**
- id 9999 → `200` and body `{}`.
- id 1 → `"price":30000000` (number); id 2 → `"price":"28000000"` (string).

**Expected**: 404 with an error message for an unknown id; `price` always a number.

**Cause**: `server.js` product detail handler returns `res.status(200).json({})` when no row exists, and does `if (row.id % 2 === 0) row.price = row.price.toString();`.

**Impact**: clients and monitors cannot tell "missing" from "found"; performance tests with a plain HTTP 200 check pass on a missing product, so a JSON assertion is required.

Screenshot to attach: `bug13_product_detail.png`.

---

## 3. `[FR-02][BUG-14] Login response exposes the plain-text password; passwords are stored in plain text; JWT never expires`

**Steps**
```
curl -X POST localhost:3000/api/login -H "Content-Type: application/json" \
  -d '{"email":"t2@x.com","password":"Pass@123"}'
```

**Actual** (token shortened)
```
{"message":"Login successful","token":"eyJ…","user":{"id":4,"name":"T2","email":"t2@x.com",
 "password":"Pass@123","role":"user","login_attempts":0,"locked_until":null,"reset_token":null,
 "shipping_address":null,"phone":null}}
```
Decoded JWT payload: `{"id":4,"role":"user","iat":1796176150}`: there is no `exp` claim.

**Expected**: the response never contains `password` or `reset_token`; passwords are stored hashed (bcrypt/argon2); tokens have an expiry.

**Cause**: `res.json({ message, token, user })` returns the whole `SELECT *` row; `user.password === password` compares plain text; `jwt.sign({ id, role }, SECRET_KEY)` has no `expiresIn`.

Screenshot to attach: `bug14_password_leak.png`.

---

## 4. `[FR-05][BUG-15] SQL injection in GET /api/products?search= exposes the users table (including admin credentials)`

**Steps**
```
curl -G localhost:3000/api/products --data-urlencode "search='"
curl -G localhost:3000/api/products --data-urlencode "search=zzz%' UNION SELECT id,email,password,role,1,1 FROM users --"
```

**Actual**
- A single quote returns an HTML error page: `<h1>Database Error</h1><p>SQLITE_ERROR: unrecognized token: "'"</p>` (status 500).
- The `UNION` payload returns user rows in the product fields (output shortened and redacted):
```
[{"id":1,"name":"admin@eshop.com","price":"<redacted>","description":"admin",…},
 {"id":2,"name":"test@eshop.com","price":"<redacted>","description":"user",…},
 {"id":3,"name":"t1@x.com","price":"Pass@123","description":"user",…}]
```

**Expected**: the search term is bound as a parameter; the endpoint cannot return data from other tables; errors do not leak SQL messages.

**Cause**: `server.js`: ``const query = `SELECT * FROM products WHERE name LIKE '%${searchQuery}%'`;``. Fix: `db.all("SELECT * FROM products WHERE name LIKE ?", ['%' + searchQuery + '%'], …)`.

**Severity**: high. Unauthenticated, exposes all emails and passwords.

Screenshot to attach: `bug15_sqli.png` (redact the passwords in the screenshot before posting).

---

## 5. `[FR-08][BUG-16] POST /api/checkout accepts any total_amount (even negative) and ignores the cart`

**Steps** (logged-in user with an empty cart)
```
curl localhost:3000/api/cart -H "Authorization: Bearer <token>"                    # []
curl -X POST localhost:3000/api/checkout -H "Authorization: Bearer <token>" \
  -H "Content-Type: application/json" -d '{"total_amount":-1,"shipping_address":"x"}'
curl localhost:3000/api/orders/my-orders -H "Authorization: Bearer <token>"
```

**Actual**
```
[]
{"message":"Checkout successful","orderId":1}
[{"id":1,"user_id":4,"total_amount":-1,"status":"pending","shipping_address":"x",…}]
```

**Expected**: 400 when the cart is empty; the total is computed on the server from the cart items and the coupon, not taken from the request; the cart is cleared after a successful order.

**Cause**: the checkout handler inserts `total_amount` and `shipping_address` from `req.body` without reading `userCarts[userId]`. Carts are kept in an in-memory object that is never cleared (`const userCarts = {}`), so the process also grows with every `POST /api/cart`.

Screenshot to attach: `bug16_checkout.png`.

---

## 6. `[FR-05][PERF-01] Throughput saturates at about 1000 req/s; p95 exceeds 1 s above ~700 concurrent users on the e2e workflow`

Found by the HW05 Stress test (`23120034_Stress_20261130.jmx`, ramp 0 → 1000 threads over 300 s, think time 50–150 ms, JMeter and the SUT on the same i3-1115G4 laptop). This is a performance observation, not a crash: **0 % errors in 467,802 requests**.

**Data** (from `results/stress/stress.jtl` and `analysis.md`)
- Throughput rises to about 1000 req/s by roughly 280 threads and then stays flat (best 10 s bucket 1073 req/s).
- Per-10 s p95 passes 1000 ms at t = 210 s (719 threads); average latency reaches about 900 ms at 1000 threads.
- Slowest step: `POST /api/apply-coupon` (avg 981 ms, p95 1765 ms), which does two sequential SELECTs and no write; `POST /api/checkout` avg 679 ms; `POST /api/cart` (in-memory) avg 223 ms.
- The `node` process uses at most 24.6 % of 4 logical cores (about one core), which suggests a single-threaded event loop limit (inference).

**Possible directions** (not measured): merge the two queries in `apply-coupon` or cache coupons; add indexes (`users(email)`, `coupon_usage(coupon_id,user_id)`, `orders(user_id)`); enable WAL; cache categories/products.

Screenshot to attach: `evidence/screenshots/stress_resources.png` and `stress_live2.png` from the HW05 repository.

---

## Comment to add on existing issue #5 (`[FR-09][BUG-05]`)

Reproduced again on 2026-12-02 on a fresh DB:
```
POST /api/apply-coupon {"code":"SAVE10","total_amount":1000000,"user_id":2}
-> {"success":true,"coupon_id":1,"discount_amount":-9000000,"final_amount":10000000,"message":"Áp dụng thành công! Giảm 10%"}
```
The 10 % coupon makes a 1,000,000 ₫ order cost 10,000,000 ₫. It is excluded from the performance-test data for this reason (HW05).
