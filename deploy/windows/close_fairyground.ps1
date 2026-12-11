$ErrorActionPreference = "Stop"
$StatePath = Join-Path (Join-Path $env:LOCALAPPDATA "AugChess") "fairyground-tunnel.json"

if (-not (Test-Path -LiteralPath $StatePath)) {
    Write-Host "No managed Fairyground SSH tunnel was found."
    exit 0
}

try {
    $state = Get-Content -LiteralPath $StatePath -Raw | ConvertFrom-Json
    $processId = [int]$state.ProcessId
    $process = Get-CimInstance Win32_Process -Filter "ProcessId = $processId" -ErrorAction Stop

    if ($null -ne $process -and
        $process.Name -match '^ssh(w)?\.exe$' -and
        $process.CommandLine.Contains("-L $($state.LocalHttpPort):127.0.0.1:5015") -and
        $process.CommandLine.Contains("-L $($state.LocalWsPort):127.0.0.1:5016")) {
        Stop-Process -Id $processId -Force
        Write-Host "Fairyground SSH tunnel stopped."
    }
    else {
        Write-Host "The saved tunnel process is no longer running."
    }
}
finally {
    Remove-Item -LiteralPath $StatePath -Force -ErrorAction SilentlyContinue
}
