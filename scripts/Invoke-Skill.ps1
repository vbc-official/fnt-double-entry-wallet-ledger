<#
.SYNOPSIS
PowerShell runner for standalone skill repository fnt-double-entry-wallet-ledger.
#>
[CmdletBinding()]
param(
    [ValidateSet('Info', 'Checklist', 'Template', 'Validate', 'InstallLocal')]
    [string]$Mode = 'Info',
    [string]$Path = '',
    [string]$TargetDir = '.agents/skills/fnt-double-entry-wallet-ledger'
)

$ErrorActionPreference = 'Stop'
$SkillId = '412'
$SkillSlug = 'fnt-double-entry-wallet-ledger'
$RepoUrl = 'https://github.com/vbc-official/fnt-double-entry-wallet-ledger.git'

$RequiredInputs = @(
    @{ Field = 'Hệ thống tài khoản sổ cái (Chart of Accounts)'; Detail = 'Các loại tài khoản hệ thống (System Cash, Revenue, Escrow, Fee) và tài khoản người dùng (User Available, User Frozen).' },
    @{ Field = 'Đơn vị tiền tệ & độ chính xác'; Detail = 'Kiểu dữ liệu số nguyên (BIGINT cho VND) hoặc DECIMAL(19, 4) cho đa tiền tệ; tuyệt đối không dùng FLOAT/DOUBLE.' },
    @{ Field = 'Danh sách luồng nghiệp vụ ví'; Detail = 'Nạp tiền (Topup), Thanh toán (Spend), Tạm giữ (Hold), Giải ngân (Release), Rút tiền (Withdraw), Hoàn tiền (Refund).' },
    @{ Field = 'Yêu cầu Idempotency'; Detail = 'Cơ chế idempotency_key duy nhất cho mỗi nghiệp vụ chuyển tiền để tránh ghi sổ 2 lần.' }
)
$Checklist = @(
    'SQL Migration cho 3 bảng ledger_accounts, ledger_transactions, ledger_entries với đầy đủ constraints và indexes.',
    'LedgerService thực hiện transfer() nguyên tử (atomic) có idempotency_key và deadlock-free locking.',
    'Test mô phỏng gửi 20 request rút tiền đồng thời (concurrency test) chứng minh không bị âm số dư.',
    'Script đối soát tự động (Reconciliation Check) xác minh tổng Nợ = tổng Có.'
)

switch ($Mode) {
    'Info' {
        [PSCustomObject]@{
            Id = $SkillId
            Slug = $SkillSlug
            Title = 'Thiết kế sổ cái ví điện tử nội bộ theo nguyên tắc ghi sổ kép (Double-Entry)'
            Category = 'Tích hợp Web/App & Fintech Việt Nam'
            RequiredInputs = $RequiredInputs.Count
            ChecklistItems = $Checklist.Count
            CloneCommand = "git clone $RepoUrl $TargetDir"
        } | Format-List
    }
    'Checklist' {
        for ($i = 0; $i -lt $Checklist.Count; $i++) {
            Write-Output ("{0}. [ ] {1}" -f ($i + 1), $Checklist[$i])
        }
    }
    'Template' {
        $outPath = if ($Path) { $Path } else { "$SkillSlug-input.json" }
        $tpl = [ordered]@{}
        foreach ($item in $RequiredInputs) { $tpl[$item.Field] = '' }
        $tpl | ConvertTo-Json -Depth 4 | Set-Content -Path $outPath -Encoding UTF8
        Write-Output "Created template at $outPath"
    }
    'Validate' {
        if (-not $Path -or -not (Test-Path $Path)) { throw "Provide an existing JSON file via -Path." }
        $payload = Get-Content -Path $Path -Raw -Encoding UTF8 | ConvertFrom-Json
        $missing = @()
        $present = @()
        foreach ($item in $RequiredInputs) {
            $f = $item.Field
            $val = $payload.$f
            if ($null -eq $val -or [string]::IsNullOrWhiteSpace([string]$val)) { $missing += $f } else { $present += $f }
        }
        [PSCustomObject]@{ Skill = $SkillSlug; Ready = ($missing.Count -eq 0); Present = $present; Missing = $missing } | ConvertTo-Json -Depth 4
        if ($missing.Count -gt 0) { exit 2 }
    }
    'InstallLocal' {
        git clone $RepoUrl $TargetDir
    }
}
