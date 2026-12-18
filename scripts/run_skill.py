#!/usr/bin/env python3
"""Python runner and input validator for fnt-double-entry-wallet-ledger."""

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List

SKILL_SPEC: Dict[str, Any] = json.loads(r"""{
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
}""")


def build_template() -> Dict[str, str]:
    """Create starter JSON keyed by every required field."""
    return {item["field"]: "" for item in SKILL_SPEC["inputsRequired"]}


def validate_payload(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Validate input JSON against required fields."""
    missing: List[str] = []
    present: List[str] = []
    for item in SKILL_SPEC["inputsRequired"]:
        field = item["field"]
        val = payload.get(field)
        if val is None or (isinstance(val, str) and not val.strip()):
            missing.append(field)
        else:
            present.append(field)
    total = len(SKILL_SPEC["inputsRequired"])
    score = round((len(present) / total) * 100, 1) if total else 100.0
    return {
        "skill": SKILL_SPEC["slug"],
        "ready": len(missing) == 0,
        "readinessPercent": score,
        "presentFields": present,
        "missingFields": missing,
    }


def render_runbook(payload: Dict[str, Any]) -> str:
    """Render structured Markdown runbook from supplied inputs."""
    lines = [
        f"# Runbook: [{SKILL_SPEC['id']}] {SKILL_SPEC['title']}",
        f"- Category: {SKILL_SPEC['category']}",
        "",
        "## Provided Inputs",
    ]
    for item in SKILL_SPEC["inputsRequired"]:
        field = item["field"]
        lines.append(f"- **{field}**: {payload.get(field, '<missing>')}")
    lines.append("")
    lines.append("## Workflow Steps")
    for idx, step in enumerate(SKILL_SPEC["workflowSteps"], start=1):
        lines.append(f"{idx}. **{step['stepTitle']}**")
        for act in step["actions"]:
            lines.append(f"   - {act}")
    lines.append("")
    lines.append("## Checklist")
    for chk in SKILL_SPEC["checklist"]:
        lines.append(f"- [ ] {chk}")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=f"Runner for {SKILL_SPEC['slug']}")
    parser.add_argument("--info", action="store_true")
    parser.add_argument("--checklist", action="store_true")
    parser.add_argument("--template", metavar="FILE")
    parser.add_argument("--validate", metavar="FILE")
    parser.add_argument("--runbook", metavar="FILE")
    args = parser.parse_args()

    if args.template:
        out_path = Path(args.template)
        out_path.write_text(json.dumps(build_template(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"Wrote starter input template to {out_path}")
        return 0
    if args.validate:
        data = json.loads(Path(args.validate).read_text(encoding="utf-8"))
        report = validate_payload(data)
        print(json.dumps(report, indent=2, ensure_ascii=False))
        return 0 if report["ready"] else 2
    if args.runbook:
        data = json.loads(Path(args.runbook).read_text(encoding="utf-8"))
        print(render_runbook(data))
        return 0
    if args.checklist:
        for idx, chk in enumerate(SKILL_SPEC["checklist"], start=1):
            print(f"{idx}. [ ] {chk}")
        return 0

    print(json.dumps({
        "id": SKILL_SPEC["id"],
        "slug": SKILL_SPEC["slug"],
        "title": SKILL_SPEC["title"],
        "category": SKILL_SPEC["category"],
        "requiredInputCount": len(SKILL_SPEC["inputsRequired"]),
        "workflowStepCount": len(SKILL_SPEC["workflowSteps"]),
    }, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
