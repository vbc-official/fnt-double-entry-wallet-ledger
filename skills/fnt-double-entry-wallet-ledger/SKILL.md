---
name: fnt-double-entry-wallet-ledger
description: >-
  Kích hoạt khi: Xây dựng ví người dùng (User Wallet), ví tài xế, ví người bán (Seller Balance) trên sàn thương mại điện tử hoặc hệ thống hoa hồng. Thiết kế kiến trúc cơ sở dữ liệu và nghiệp vụ cho hệ thống ví điện tử nội bộ, điểm thưởng hoặc tài khoản ký quỹ (escrow) theo nguyên tắc kế toán ghi sổ kép (Nợ/Có), đảm bảo tổng đối ứng bằng 0 và không bao giờ âm số dư. Đầu ra: SQL Migration cho 3 bảng ledger_accounts, ledger_transactions, ledger_entries với đầy đủ constraints và indexes.
---

# Thiết kế sổ cái ví điện tử nội bộ theo nguyên tắc ghi sổ kép (Double-Entry)

> **Nhóm chuyên môn:** Tích hợp Web/App & Fintech Việt Nam | **Repository:** `vbc-official/fnt-double-entry-wallet-ledger`

## 1. Khi nào kích hoạt
- Xây dựng ví người dùng (User Wallet), ví tài xế, ví người bán (Seller Balance) trên sàn thương mại điện tử hoặc hệ thống hoa hồng.
- Cần hệ thống tài chính nội bộ có khả năng kiểm toán từng đồng, truy vết nguồn gốc mọi biến động số dư và chống sai lệch khi xử lý đồng thời.
- Cần tách biệt giữa số dư khả dụng (Available Balance) và số dư đóng băng/chờ đối soát (Pending/Frozen Balance).

## 2. Căn cứ pháp lý & Chuẩn nghiệp vụ
- Nguyên tắc kế toán ghi sổ kép (Double-Entry Bookkeeping): mọi giao dịch tài chính đều phải có ít nhất 1 bút toán Nợ (Debit) và 1 bút toán Có (Credit) với tổng giá trị bằng nhau.
- Tính chất bất biến của sổ cái (Append-Only Immutable Ledger): không bao giờ UPDATE hay DELETE dòng bút toán đã ghi; mọi điều chỉnh phải thực hiện bằng bút toán đảo (Reversal).
- Kiểm soát đồng thời ACID Transaction và Row-level Locking (SELECT FOR UPDATE) để chống race condition (double spending).

## 3. Dữ liệu đầu vào cần thu thập
| Thông tin cần có | Mô tả & Yêu cầu cụ thể |
| :--- | :--- |
| **Hệ thống tài khoản sổ cái (Chart of Accounts)** | Các loại tài khoản hệ thống (System Cash, Revenue, Escrow, Fee) và tài khoản người dùng (User Available, User Frozen). |
| **Đơn vị tiền tệ & độ chính xác** | Kiểu dữ liệu số nguyên (BIGINT cho VND) hoặc DECIMAL(19, 4) cho đa tiền tệ; tuyệt đối không dùng FLOAT/DOUBLE. |
| **Danh sách luồng nghiệp vụ ví** | Nạp tiền (Topup), Thanh toán (Spend), Tạm giữ (Hold), Giải ngân (Release), Rút tiền (Withdraw), Hoàn tiền (Refund). |
| **Yêu cầu Idempotency** | Cơ chế idempotency_key duy nhất cho mỗi nghiệp vụ chuyển tiền để tránh ghi sổ 2 lần. |

## 4. Quy trình thực hiện từng bước
### Bước 1: Thiết kế cấu trúc bảng Sổ cái (Ledger Schema)
  - Tạo 3 bảng cốt lõi: ledger_accounts (id, owner_id, account_type, currency, balance), ledger_transactions (id, idempotency_key UNIQUE, type, status, reference_id) và ledger_entries (id, transaction_id, account_id, direction DEBIT/CREDIT, amount > 0, balance_after).
  - Đặt ràng buộc CHECK (amount > 0) trên ledger_entries và chỉ dùng kiểu số nguyên BIGINT (VND) hoặc DECIMAL chính xác.

### Bước 2: Thiết kế quy tắc khóa tài khoản chống Deadlock
  - Khi thực hiện chuyển tiền giữa nhiều tài khoản trong 1 DB Transaction, luôn sắp xếp danh sách account_id theo thứ tự tăng dần trước khi chạy SELECT ... FOR UPDATE.
  - Kiểm tra điều kiện số dư đủ (với tài khoản không cho phép âm) ngay sau khi khóa dòng dữ liệu.

### Bước 3: Ghi nhận bút toán đối ứng cân bằng (Zero-Sum)
  - Trong cùng một DB Transaction, chèn các dòng ledger_entries sao cho Sum(DEBIT) === Sum(CREDIT).
  - Cập nhật cached balance trên bảng ledger_accounts đồng thời lưu balance_after vào từng dòng ledger_entries để dễ dàng kiểm tra lại lịch sử.

### Bước 4: Xử lý quy trình Tạm giữ (Hold) và Giải ngân (Release/Refund)
  - Khi khách đặt rút tiền hoặc mua hàng chờ xác nhận, chuyển tiền từ tài khoản USER_AVAILABLE sang USER_FROZEN/ESCROW để khóa phần tiền đó.
  - Khi giao dịch hoàn tất, chuyển từ ESCROW sang SELLER_AVAILABLE và SYSTEM_FEE; nếu hủy thì đảo từ USER_FROZEN về lại USER_AVAILABLE.

### Bước 5: Xây dựng Job kiểm toán tự động (Daily Reconciliation)
  - Chạy job hàng đêm kiểm tra 2 bất biến: (1) Tổng tất cả bút toán toàn hệ thống phải cân bằng Nợ = Có; (2) Số dư cached trên ledger_accounts phải khớp chính xác với tổng biến động trong ledger_entries.
  - Gửi cảnh báo khẩn cấp và tạm khóa tính năng rút tiền tự động nếu phát hiện bất kỳ sai lệch nào.

## 5. Công thức & Quy tắc kiểm soát
- Bất biến cân bằng giao dịch: với mọi transaction_id, Sum(amount WHERE direction='DEBIT') === Sum(amount WHERE direction='CREDIT').
- Không bao giờ dùng kiểu FLOAT/DOUBLE cho tiền tệ; dùng BIGINT (đơn vị đồng VND) hoặc DECIMAL(18,2).
- Thứ tự khóa nhiều tài khoản: LOCK theo account_id ASC để loại bỏ hoàn toàn nguy cơ Deadlock giữa 2 giao dịch chéo chiều (A->B và B->A).

## 6. Lỗi thường gặp & Checklist nghiệm thu
### Lỗi thực tế cần tránh
- [!] Chỉ lưu một cột `balance` trên bảng `users` rồi cộng trừ trực tiếp (`UPDATE users SET balance = balance - 100`) mà không có sổ cái đối ứng và không khóa dòng, dẫn đến lỗ hổng rút tiền âm tài khoản (race condition).
- [!] Cho phép sửa hoặc xóa dòng lịch sử giao dịch khi có sai sót thay vì tạo bút toán đảo (reversal entry).
- [!] Không sắp xếp thứ tự khóa account_id khi chuyển tiền giữa 2 ví gây deadlock liên tục khi tải cao.

### Checklist đầu ra bắt buộc
- [ ] SQL Migration cho 3 bảng ledger_accounts, ledger_transactions, ledger_entries với đầy đủ constraints và indexes.
- [ ] LedgerService thực hiện transfer() nguyên tử (atomic) có idempotency_key và deadlock-free locking.
- [ ] Test mô phỏng gửi 20 request rút tiền đồng thời (concurrency test) chứng minh không bị âm số dư.
- [ ] Script đối soát tự động (Reconciliation Check) xác minh tổng Nợ = tổng Có.
