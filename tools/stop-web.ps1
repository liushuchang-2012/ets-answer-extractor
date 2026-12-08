# stop-web.ps1 — stop this answer viewer (python ets_web.py) and report the port.
# ASCII only.
param(
    [int]$Port = 8890
)

$ErrorActionPreference = 'SilentlyContinue'
$killed = 0

$procs = Get-CimInstance Win32_Process |
    Where-Object { $_.CommandLine -and ($_.CommandLine -match 'ets_web\.py') -and ($_.Name -ne 'powershell.exe') }
foreach ($p in $procs) {
    try {
        Stop-Process -Id $p.ProcessId -Force -ErrorAction Stop
        Write-Host ("killed pid " + $p.ProcessId + " (" + $p.Name + ")")
        $killed++
    } catch {
        Write-Host ("cannot kill pid " + $p.ProcessId)
    }
}

$alive = $false
foreach ($p in $Port..($Port + 19)) {
    try {
        $r = Invoke-WebRequest -UseBasicParsing -Uri ("http://127.0.0.1:$p/api/meta") -TimeoutSec 1
        if ($r.StatusCode -eq 200) { $alive = $true; Write-Host "still answering on $p" }
    } catch { }
}
if ($alive -and $killed -eq 0) { Write-Host 'nothing killed, but a local server still answers' }
Write-Host ("killed=" + $killed)
exit 0
