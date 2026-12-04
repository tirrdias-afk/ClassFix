# Reset the password of the "postgres" user in local PostgreSQL 19.
# Run PowerShell AS ADMINISTRATOR, then:
#   powershell -ExecutionPolicy Bypass -File C:\Users\dias\Desktop\Classfix\tools\reset_pg_password.ps1
#
# What it does:
#   1. Backs up pg_hba.conf and temporarily allows login without password (trust).
#   2. Asks you for a NEW password (hidden input) and sets it.
#   3. ALWAYS restores the original pg_hba.conf and restarts the server.

$ErrorActionPreference = "Stop"
$pgBin   = "C:\Program Files\PostgreSQL\19\bin"
$hba     = "C:\Program Files\PostgreSQL\19\data\pg_hba.conf"
$service = "postgresql-x64-19"
$backup  = "$hba.classfix-backup"

$isAdmin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole(
    [Security.Principal.WindowsBuiltInRole]::Administrator)
if (-not $isAdmin) {
    Write-Host "ERROR: run PowerShell as Administrator." -ForegroundColor Red
    exit 1
}

$new1 = Read-Host "New password for postgres" -AsSecureString
$new2 = Read-Host "Repeat new password" -AsSecureString
$toPlain = { param($s) [Runtime.InteropServices.Marshal]::PtrToStringAuto(
    [Runtime.InteropServices.Marshal]::SecureStringToBSTR($s)) }
$p1 = & $toPlain $new1
$p2 = & $toPlain $new2
if ($p1 -ne $p2)     { Write-Host "ERROR: passwords do not match." -ForegroundColor Red; exit 1 }
if ($p1.Length -lt 4) { Write-Host "ERROR: password is too short." -ForegroundColor Red; exit 1 }

Copy-Item $hba $backup -Force
try {
    # Temporarily switch every auth method to "trust"
    (Get-Content $backup) -replace '\s(scram-sha-256|md5|password)\s*$', ' trust' |
        Set-Content $hba -Encoding ascii
    Restart-Service $service
    Start-Sleep -Seconds 2

    $escaped = $p1 -replace "'", "''"
    & "$pgBin\psql.exe" -w -U postgres -h localhost -d postgres -c "ALTER USER postgres PASSWORD '$escaped';"
    if ($LASTEXITCODE -ne 0) { throw "psql failed" }
    Write-Host "OK: password changed." -ForegroundColor Green
}
finally {
    # Restore original security settings
    Copy-Item $backup $hba -Force
    Remove-Item $backup -Force
    Restart-Service $service
    Write-Host "pg_hba.conf restored, server restarted."
}
