# Thiết kế sổ cái ví điện tử nội bộ theo nguyên tắc ghi sổ kép (Double-Entry)

> **Nhóm chuyên môn:** Tích hợp Web/App & Fintech Việt Nam | **Kho độc lập:** `vbc-official/fnt-double-entry-wallet-ledger` | **Giấy phép:** MIT

Thiết kế kiến trúc cơ sở dữ liệu và nghiệp vụ cho hệ thống ví điện tử nội bộ, điểm thưởng hoặc tài khoản ký quỹ (escrow) theo nguyên tắc kế toán ghi sổ kép (Nợ/Có), đảm bảo tổng đối ứng bằng 0 và không bao giờ âm số dư.

---

## 1. Chức năng cốt lõi của Skill

Skill này giúp AI Agent và người dùng thực hiện trọn vẹn nghiệp vụ **Thiết kế sổ cái ví điện tử nội bộ theo nguyên tắc ghi sổ kép (Double-Entry)** theo quy trình chuẩn hóa:
1. **Kiểm tra & thu thập đủ đầu vào bắt buộc:** Tự động rà soát 4 trường dữ liệu đầu vào trước khi xử lý.
2. **Thực thi theo quy trình 5 bước chuẩn:** Dẫn dắt từng bước từ phân tích điều kiện, áp dụng căn cứ pháp lý đến hoàn thiện hồ sơ/kết quả đầu ra.
3. **Kiểm soát rủi ro & nghiệm thu:** Áp dụng các quy tắc kiểm soát bắt buộc, cảnh báo lỗi thường gặp và xuất checklist nghiệm thu 4 điểm.

## 2. Khi nào kích hoạt & Câu lệnh gọi mẫu

- Xây dựng ví người dùng (User Wallet), ví tài xế, ví người bán (Seller Balance) trên sàn thương mại điện tử hoặc hệ thống hoa hồng.
- Cần hệ thống tài chính nội bộ có khả năng kiểm toán từng đồng, truy vết nguồn gốc mọi biến động số dư và chống sai lệch khi xử lý đồng thời.
- Cần tách biệt giữa số dư khả dụng (Available Balance) và số dư đóng băng/chờ đối soát (Pending/Frozen Balance).

**Ví dụ câu lệnh gọi AI Agent (Prompt mẫu):**
- *"Áp dụng skill `fnt-double-entry-wallet-ledger` để thực hiện: Thiết kế sổ cái ví điện tử nội bộ theo nguyên tắc ghi sổ kép (Double-Entry)."*
- *"Kiểm tra dữ liệu đầu vào và lập checklist nghiệm thu cho nghiệp vụ Thiết kế sổ cái ví điện tử nội bộ theo nguyên tắc ghi sổ kép (Double-Entry)."*
- *"Hướng dẫn chi tiết từng bước và cảnh báo lỗi thường gặp khi làm Thiết kế sổ cái ví điện tử nội bộ theo nguyên tắc ghi sổ kép (Double-Entry)."*

## 3. Căn cứ pháp lý & Chuẩn nghiệp vụ

- Nguyên tắc kế toán ghi sổ kép (Double-Entry Bookkeeping): mọi giao dịch tài chính đều phải có ít nhất 1 bút toán Nợ (Debit) và 1 bút toán Có (Credit) với tổng giá trị bằng nhau.
- Tính chất bất biến của sổ cái (Append-Only Immutable Ledger): không bao giờ UPDATE hay DELETE dòng bút toán đã ghi; mọi điều chỉnh phải thực hiện bằng bút toán đảo (Reversal).
- Kiểm soát đồng thời ACID Transaction và Row-level Locking (SELECT FOR UPDATE) để chống race condition (double spending).

## 4. Dữ liệu đầu vào cần chuẩn bị

| Trường dữ liệu | Mô tả & Yêu cầu cụ thể |
| :--- | :--- |
| **Hệ thống tài khoản sổ cái (Chart of Accounts)** | Các loại tài khoản hệ thống (System Cash, Revenue, Escrow, Fee) và tài khoản người dùng (User Available, User Frozen). |
| **Đơn vị tiền tệ & độ chính xác** | Kiểu dữ liệu số nguyên (BIGINT cho VND) hoặc DECIMAL(19, 4) cho đa tiền tệ; tuyệt đối không dùng FLOAT/DOUBLE. |
| **Danh sách luồng nghiệp vụ ví** | Nạp tiền (Topup), Thanh toán (Spend), Tạm giữ (Hold), Giải ngân (Release), Rút tiền (Withdraw), Hoàn tiền (Refund). |
| **Yêu cầu Idempotency** | Cơ chế idempotency_key duy nhất cho mỗi nghiệp vụ chuyển tiền để tránh ghi sổ 2 lần. |

**Mẫu JSON đầu vào (`input.json`):**
```json
{
  "Hệ thống tài khoản sổ cái (Chart of Accounts)": "<Các loại tài khoản hệ thống (System Cash, Revenu>",
  "Đơn vị tiền tệ & độ chính xác": "<Kiểu dữ liệu số nguyên (BIGINT cho VND) hoặc DEC>",
  "Danh sách luồng nghiệp vụ ví": "<Nạp tiền (Topup), Thanh toán (Spend), Tạm giữ (H>",
  "Yêu cầu Idempotency": "<Cơ chế idempotency_key duy nhất cho mỗi nghiệp v>"
}
```

## 5. Quy trình thực hiện chi tiết từng bước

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

## 6. Công thức, Định mức & Quy tắc kiểm soát

- Bất biến cân bằng giao dịch: với mọi transaction_id, Sum(amount WHERE direction='DEBIT') === Sum(amount WHERE direction='CREDIT').
- Không bao giờ dùng kiểu FLOAT/DOUBLE cho tiền tệ; dùng BIGINT (đơn vị đồng VND) hoặc DECIMAL(18,2).
- Thứ tự khóa nhiều tài khoản: LOCK theo account_id ASC để loại bỏ hoàn toàn nguy cơ Deadlock giữa 2 giao dịch chéo chiều (A->B và B->A).

## 7. Lỗi thường gặp & Checklist nghiệm thu

### Lỗi thực tế cần tránh
- [!] Chỉ lưu một cột `balance` trên bảng `users` rồi cộng trừ trực tiếp (`UPDATE users SET balance = balance - 100`) mà không có sổ cái đối ứng và không khóa dòng, dẫn đến lỗ hổng rút tiền âm tài khoản (race condition).
- [!] Cho phép sửa hoặc xóa dòng lịch sử giao dịch khi có sai sót thay vì tạo bút toán đảo (reversal entry).
- [!] Không sắp xếp thứ tự khóa account_id khi chuyển tiền giữa 2 ví gây deadlock liên tục khi tải cao.

### Checklist đầu ra bắt buộc
- [ ] SQL Migration cho 3 bảng ledger_accounts, ledger_transactions, ledger_entries với đầy đủ constraints và indexes.
- [ ] LedgerService thực hiện transfer() nguyên tử (atomic) có idempotency_key và deadlock-free locking.
- [ ] Test mô phỏng gửi 20 request rút tiền đồng thời (concurrency test) chứng minh không bị âm số dư.
- [ ] Script đối soát tự động (Reconciliation Check) xác minh tổng Nợ = tổng Có.

## 8. Hướng dẫn Cài đặt & Cấu trúc Kho

### Cài đặt trực tiếp vào dự án / công cụ AI
```bash
git clone https://github.com/vbc-official/fnt-double-entry-wallet-ledger.git
```

- **Antigravity Plugin:** chép thư mục này vào `%USERPROFILE%\.gemini\config\plugins\fnt-double-entry-wallet-ledger` (Windows) hoặc `~/.gemini/config/plugins/fnt-double-entry-wallet-ledger` (macOS/Linux).
- **Standalone Skill (Antigravity / Claude Code / Codex / Cursor / Gemini CLI):** chép `skills/fnt-double-entry-wallet-ledger/` vào `.agents/skills/fnt-double-entry-wallet-ledger` hoặc `.claude/skills/fnt-double-entry-wallet-ledger`.

### Cấu trúc tệp trong Repository
```text
fnt-double-entry-wallet-ledger/
├── SKILL.md                              # Hướng dẫn chuẩn cho AI Agent (YAML + 6 mục)
├── skills/fnt-double-entry-wallet-ledger/SKILL.md         # Bản tương thích Plugin/Agents
├── plugin.json                           # Metadata Antigravity Plugin
├── README.md                             # Tài liệu hướng dẫn đầy đủ
└── assets/icon.svg
```

## Giấy phép

MIT License - Copyright (c) 2026 Vietnam Enterprise Community Development Co., Ltd. (VBC).
