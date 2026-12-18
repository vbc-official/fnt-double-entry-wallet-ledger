#!/usr/bin/env node
"use strict";

const fs = require("fs");
const path = require("path");

const SKILL_SPEC = {
  "id": "412",
  "slug": "fnt-double-entry-wallet-ledger",
  "title": "Thiết kế sổ cái ví điện tử nội bộ theo nguyên tắc ghi sổ kép (Double-Entry)",
  "description": "Thiết kế kiến trúc cơ sở dữ liệu và nghiệp vụ cho hệ thống ví điện tử nội bộ, điểm thưởng hoặc tài khoản ký quỹ (escrow) theo nguyên tắc kế toán ghi sổ kép (Nợ/Có), đảm bảo tổng đối ứng bằng 0 và không bao giờ âm số dư.",
  "category": "Tích hợp Web/App & Fintech Việt Nam",
  "language": "vi",
  "nd30Compliant": false,
  "inputsRequired": [
    {
      "field": "Hệ thống tài khoản sổ cái (Chart of Accounts)",
      "detail": "Các loại tài khoản hệ thống (System Cash, Revenue, Escrow, Fee) và tài khoản người dùng (User Available, User Frozen)."
    },
    {
      "field": "Đơn vị tiền tệ & độ chính xác",
      "detail": "Kiểu dữ liệu số nguyên (BIGINT cho VND) hoặc DECIMAL(19, 4) cho đa tiền tệ; tuyệt đối không dùng FLOAT/DOUBLE."
    },
    {
      "field": "Danh sách luồng nghiệp vụ ví",
      "detail": "Nạp tiền (Topup), Thanh toán (Spend), Tạm giữ (Hold), Giải ngân (Release), Rút tiền (Withdraw), Hoàn tiền (Refund)."
    },
    {
      "field": "Yêu cầu Idempotency",
      "detail": "Cơ chế idempotency_key duy nhất cho mỗi nghiệp vụ chuyển tiền để tránh ghi sổ 2 lần."
    }
  ],
  "workflowSteps": [
    {
      "stepTitle": "Thiết kế cấu trúc bảng Sổ cái (Ledger Schema)",
      "actions": [
        "Tạo 3 bảng cốt lõi: ledger_accounts (id, owner_id, account_type, currency, balance), ledger_transactions (id, idempotency_key UNIQUE, type, status, reference_id) và ledger_entries (id, transaction_id, account_id, direction DEBIT/CREDIT, amount > 0, balance_after).",
        "Đặt ràng buộc CHECK (amount > 0) trên ledger_entries và chỉ dùng kiểu số nguyên BIGINT (VND) hoặc DECIMAL chính xác."
      ]
    },
    {
      "stepTitle": "Thiết kế quy tắc khóa tài khoản chống Deadlock",
      "actions": [
        "Khi thực hiện chuyển tiền giữa nhiều tài khoản trong 1 DB Transaction, luôn sắp xếp danh sách account_id theo thứ tự tăng dần trước khi chạy SELECT ... FOR UPDATE.",
        "Kiểm tra điều kiện số dư đủ (với tài khoản không cho phép âm) ngay sau khi khóa dòng dữ liệu."
      ]
    },
    {
      "stepTitle": "Ghi nhận bút toán đối ứng cân bằng (Zero-Sum)",
      "actions": [
        "Trong cùng một DB Transaction, chèn các dòng ledger_entries sao cho Sum(DEBIT) === Sum(CREDIT).",
        "Cập nhật cached balance trên bảng ledger_accounts đồng thời lưu balance_after vào từng dòng ledger_entries để dễ dàng kiểm tra lại lịch sử."
      ]
    },
    {
      "stepTitle": "Xử lý quy trình Tạm giữ (Hold) và Giải ngân (Release/Refund)",
      "actions": [
        "Khi khách đặt rút tiền hoặc mua hàng chờ xác nhận, chuyển tiền từ tài khoản USER_AVAILABLE sang USER_FROZEN/ESCROW để khóa phần tiền đó.",
        "Khi giao dịch hoàn tất, chuyển từ ESCROW sang SELLER_AVAILABLE và SYSTEM_FEE; nếu hủy thì đảo từ USER_FROZEN về lại USER_AVAILABLE."
      ]
    },
    {
      "stepTitle": "Xây dựng Job kiểm toán tự động (Daily Reconciliation)",
      "actions": [
        "Chạy job hàng đêm kiểm tra 2 bất biến: (1) Tổng tất cả bút toán toàn hệ thống phải cân bằng Nợ = Có; (2) Số dư cached trên ledger_accounts phải khớp chính xác với tổng biến động trong ledger_entries.",
        "Gửi cảnh báo khẩn cấp và tạm khóa tính năng rút tiền tự động nếu phát hiện bất kỳ sai lệch nào."
      ]
    }
  ],
  "rules": [
    "Bất biến cân bằng giao dịch: với mọi transaction_id, Sum(amount WHERE direction='DEBIT') === Sum(amount WHERE direction='CREDIT').",
    "Không bao giờ dùng kiểu FLOAT/DOUBLE cho tiền tệ; dùng BIGINT (đơn vị đồng VND) hoặc DECIMAL(18,2).",
    "Thứ tự khóa nhiều tài khoản: LOCK theo account_id ASC để loại bỏ hoàn toàn nguy cơ Deadlock giữa 2 giao dịch chéo chiều (A->B và B->A)."
  ],
  "pitfalls": [
    "Chỉ lưu một cột `balance` trên bảng `users` rồi cộng trừ trực tiếp (`UPDATE users SET balance = balance - 100`) mà không có sổ cái đối ứng và không khóa dòng, dẫn đến lỗ hổng rút tiền âm tài khoản (race condition).",
    "Cho phép sửa hoặc xóa dòng lịch sử giao dịch khi có sai sót thay vì tạo bút toán đảo (reversal entry).",
    "Không sắp xếp thứ tự khóa account_id khi chuyển tiền giữa 2 ví gây deadlock liên tục khi tải cao."
  ],
  "checklist": [
    "SQL Migration cho 3 bảng ledger_accounts, ledger_transactions, ledger_entries với đầy đủ constraints và indexes.",
    "LedgerService thực hiện transfer() nguyên tử (atomic) có idempotency_key và deadlock-free locking.",
    "Test mô phỏng gửi 20 request rút tiền đồng thời (concurrency test) chứng minh không bị âm số dư.",
    "Script đối soát tự động (Reconciliation Check) xác minh tổng Nợ = tổng Có."
  ]
};

function buildTemplate() {
  const tpl = {};
  for (const item of SKILL_SPEC.inputsRequired) {
    tpl[item.field] = "";
  }
  return tpl;
}

function validateInput(payload) {
  const present = [];
  const missing = [];
  for (const item of SKILL_SPEC.inputsRequired) {
    const val = payload[item.field];
    if (val === undefined || val === null || String(val).trim() === "") missing.push(item.field);
    else present.push(item.field);
  }
  const total = SKILL_SPEC.inputsRequired.length;
  const score = total > 0 ? Math.round((present.length / total) * 1000) / 10 : 100;
  return { slug: SKILL_SPEC.slug, ready: missing.length === 0, readinessPercent: score, presentFields: present, missingFields: missing };
}

function main() {
  const args = process.argv.slice(2);
  const tplIdx = args.indexOf("--template");
  if (tplIdx !== -1 && args[tplIdx + 1]) {
    const target = path.resolve(args[tplIdx + 1]);
    fs.writeFileSync(target, JSON.stringify(buildTemplate(), null, 2) + "\n", "utf8");
    console.log("Created template:", target);
    return;
  }
  const valIdx = args.indexOf("--validate");
  if (valIdx !== -1 && args[valIdx + 1]) {
    const result = validateInput(JSON.parse(fs.readFileSync(path.resolve(args[valIdx + 1]), "utf8")));
    console.log(JSON.stringify(result, null, 2));
    if (!result.ready) process.exitCode = 2;
    return;
  }
  if (args.includes("--checklist")) {
    SKILL_SPEC.checklist.forEach((item, i) => console.log(`${i + 1}. [ ] ${item}`));
    return;
  }
  console.log(JSON.stringify({
    id: SKILL_SPEC.id,
    slug: SKILL_SPEC.slug,
    title: SKILL_SPEC.title,
    category: SKILL_SPEC.category,
    requiredFields: SKILL_SPEC.inputsRequired.map((x) => x.field),
  }, null, 2));
}

if (require.main === module) {
  main();
}

module.exports = { SKILL_SPEC, buildTemplate, validateInput };
