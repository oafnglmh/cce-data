# Chạy bởi Windows Task Scheduler (xem install_task.ps1):
# kéo bản mới nhất → cào tin → có thay đổi thì commit và push lên GitHub.
# cce.udn.vn chặn IP máy chủ GitHub nên phải chạy từ máy có IP Việt Nam.
# Log: logs\nightly.log (chỉ giữ ~2000 dòng cuối).

$ErrorActionPreference = 'Stop'
$repo = Split-Path -Parent $PSScriptRoot
$logDir = Join-Path $repo 'logs'
$log = Join-Path $logDir 'nightly.log'
New-Item -ItemType Directory -Force $logDir | Out-Null
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$env:PYTHONIOENCODING = 'utf-8'
Set-Location $repo

function Write-Log([string]$Message) {
    Add-Content -Path $log -Encoding UTF8 -Value ('[{0:yyyy-MM-dd HH:mm:ss}] {1}' -f (Get-Date), $Message)
}

# Chạy lệnh ngoài, ghi output vào log, trả về exit code.
function Invoke-Native([string]$Exe, [string[]]$Arguments) {
    Write-Log "> $Exe $($Arguments -join ' ')"
    $ErrorActionPreference = 'Continue'  # git ghi tiến trình ra stderr, không phải lỗi
    $output = & $Exe @Arguments 2>&1 | ForEach-Object { "$_" }
    $code = $LASTEXITCODE
    if ($output) { Add-Content -Path $log -Encoding UTF8 -Value $output }
    return $code
}

function Assert-Ok([int]$Code, [string]$What) {
    if ($Code -ne 0) { throw "$What thất bại (exit $Code)" }
}

$exitCode = 0
try {
    Write-Log '===== Bắt đầu ====='
    Assert-Ok (Invoke-Native 'git' @('pull', '--ff-only')) 'git pull'
    Assert-Ok (Invoke-Native 'python' @('scripts/crawl_cce_news.py')) 'Cào tin'

    Assert-Ok (Invoke-Native 'git' @('add', 'news')) 'git add'
    if ((Invoke-Native 'git' @('diff', '--cached', '--quiet')) -eq 0) {
        Write-Log 'Không có tin mới – không commit.'
    } else {
        $message = 'data: cập nhật tin tức {0:yyyy-MM-dd HH:mm}' -f (Get-Date)
        Assert-Ok (Invoke-Native 'git' @('commit', '-m', $message)) 'git commit'
        Assert-Ok (Invoke-Native 'git' @('push')) 'git push'
        Write-Log 'Đã push dữ liệu mới.'
    }
} catch {
    Write-Log "LỖI: $_"
    $exitCode = 1  # Task Scheduler thấy lỗi sẽ chạy lại (xem install_task.ps1)
} finally {
    Write-Log "===== Kết thúc (exit $exitCode) ====="
    $lines = Get-Content -Path $log -Encoding UTF8
    if ($lines.Count -gt 2000) {
        $lines | Select-Object -Last 2000 | Set-Content -Path $log -Encoding UTF8
    }
}
exit $exitCode
