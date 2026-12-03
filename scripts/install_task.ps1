# Đăng ký task "CCE - Cao tin tuc" chạy nightly.ps1 lúc 00:00 mỗi ngày.
# - Máy tắt/ngủ lúc 0h → chạy bù ngay khi mở máy (StartWhenAvailable).
# - Lỗi (mất mạng lúc vừa mở máy...) → thử lại tối đa 3 lần, cách 10 phút.
# - Chạy dưới tài khoản hiện tại, chỉ khi đã đăng nhập (dùng được thông tin
#   đăng nhập git sẵn có, không cần lưu mật khẩu Windows).
# Chạy lại file này bất cứ lúc nào để cập nhật task. Gỡ: Unregister-ScheduledTask "CCE - Cao tin tuc"

$ErrorActionPreference = 'Stop'
$taskName = 'CCE - Cao tin tuc'
$script = Join-Path $PSScriptRoot 'nightly.ps1'

$action = New-ScheduledTaskAction -Execute 'powershell.exe' `
    -Argument "-NoProfile -NonInteractive -WindowStyle Hidden -ExecutionPolicy Bypass -File `"$script`"" `
    -WorkingDirectory (Split-Path -Parent $PSScriptRoot)
$trigger = New-ScheduledTaskTrigger -Daily -At '00:00'
$settings = New-ScheduledTaskSettingsSet `
    -StartWhenAvailable `
    -RunOnlyIfNetworkAvailable `
    -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
    -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 10) `
    -ExecutionTimeLimit (New-TimeSpan -Minutes 30) `
    -MultipleInstances IgnoreNew
$principal = New-ScheduledTaskPrincipal -UserId "$env:USERDOMAIN\$env:USERNAME" -LogonType Interactive -RunLevel Limited

Register-ScheduledTask -TaskName $taskName -Action $action -Trigger $trigger `
    -Settings $settings -Principal $principal -Force `
    -Description 'Cào tin tức cce.udn.vn và push lên github.com/oafnglmh/cce-data' | Out-Null

Write-Host "Đã đăng ký task '$taskName' – chạy lúc 00:00 mỗi ngày."
