# get-python.ps1 — download the embeddable CPython into <Dest>\python
# ASCII only. The embeddable build has no pip / tkinter, which this project does not need.
param(
    [Parameter(Mandatory = $true)][string]$Dest
)

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

function Say($m) { Write-Host $m }

if ($env:PROCESSOR_ARCHITECTURE -eq 'ARM64') {
    Say 'note: embeddable python has no win-arm64 build; x64 runs under emulation'
}

$zip = $null
foreach ($v in @('3.12.8', '3.11.9')) {
    $name = "python-$v-embed-amd64"
    $url = "https://www.python.org/ftp/python/$v/python-$v-embed-amd64.zip"
    $tmp = Join-Path $env:TEMP "$name.zip"
    Say "downloading $name ..."
    try {
        Invoke-WebRequest -Uri $url -OutFile $tmp -TimeoutSec 600
        Say "downloaded: $url"
        $zip = $tmp
        break
    } catch {
        Say "failed: $url"
    }
}
if (-not $zip) { throw 'cannot download any python build' }

$target = Join-Path $Dest 'python'
Say "extracting into $target ..."
if (Test-Path $target) { Remove-Item $target -Recurse -Force }
Expand-Archive -Path $zip -DestinationPath $target -Force
Remove-Item $zip -Force -ErrorAction SilentlyContinue

# Embeddable python builds sys.path only from pythonXX._pth and ignores the script
# directory, so add the project root (..\) to make "python.exe ets_web.py" able to
# import ets_core / ets_config that sit next to the launcher.
$pth = Get-ChildItem $target -Filter 'python3*._pth' | Select-Object -First 1
if ($pth) {
    $base = [IO.Path]::GetFileNameWithoutExtension($pth.Name)   # python312
    $text = $base + ".zip`r`n.`r`n..\`r`n"
    [IO.File]::WriteAllText($pth.FullName, $text, (New-Object Text.ASCIIEncoding))
    Say ("patched " + $pth.Name + " (added project root)")
}

$exe = Join-Path $target 'python.exe'
if (-not (Test-Path $exe)) { throw "python.exe missing after extract: $exe" }
Say "done: $exe"
Say ("version: " + (& $exe -V 2>&1))
