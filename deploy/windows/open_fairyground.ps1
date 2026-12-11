[CmdletBinding()]
param(
    [string]$SshAlias = "augchess-fairyground",
    [ValidateRange(1, 65534)]
    [int]$LocalHttpPort = 5015,
    [ValidateRange(1, 120)]
    [int]$StartupTimeoutSeconds = 25
)

$ErrorActionPreference = "Stop"
$LocalWsPort = $LocalHttpPort + 1
$Url = "http://localhost:$LocalHttpPort/"
$StateDir = Join-Path $env:LOCALAPPDATA "AugChess"
$StatePath = Join-Path $StateDir "fairyground-tunnel.json"

function Test-LocalPortAvailable {
    param([int]$Port)
    $listener = [System.Net.Sockets.TcpListener]::new([System.Net.IPAddress]::Loopback, $Port)
    try {
        $listener.Start()
        return $true
    }
    catch {
        return $false
    }
    finally {
        $listener.Stop()
    }
}

function Get-ManagedSshProcess {
    if (-not (Test-Path -LiteralPath $StatePath)) {
        return $null
    }

    try {
        $state = Get-Content -LiteralPath $StatePath -Raw | ConvertFrom-Json
        $processId = [int]$state.ProcessId
        $process = Get-CimInstance Win32_Process -Filter "ProcessId = $processId" -ErrorAction Stop
        if ($null -ne $process -and
            $process.Name -match '^ssh(w)?\.exe$' -and
            $process.CommandLine.Contains("-L $($state.LocalHttpPort):127.0.0.1:5015") -and
            $process.CommandLine.Contains("-L $($state.LocalWsPort):127.0.0.1:5016")) {
            return $process
        }
    }
    catch {
        # Missing, stale or malformed state is handled as no active managed tunnel.
    }

    Remove-Item -LiteralPath $StatePath -Force -ErrorAction SilentlyContinue
    return $null
}

$sshCommand = Get-Command ssh.exe -ErrorAction SilentlyContinue
if ($null -eq $sshCommand) {
    throw "OpenSSH client (ssh.exe) was not found. Install the Windows OpenSSH Client feature."
}

New-Item -ItemType Directory -Path $StateDir -Force | Out-Null
$managedSsh = Get-ManagedSshProcess

if ($null -ne $managedSsh) {
    try {
        $response = Invoke-WebRequest -Uri $Url -UseBasicParsing -TimeoutSec 3
        if ($response.StatusCode -ge 200 -and $response.StatusCode -lt 500) {
            Start-Process $Url
            Write-Host "Fairyground opened: $Url"
            exit 0
        }
    }
    catch {
        Stop-Process -Id ([int]$managedSsh.ProcessId) -Force -ErrorAction SilentlyContinue
        Remove-Item -LiteralPath $StatePath -Force -ErrorAction SilentlyContinue
    }
}

foreach ($port in @($LocalHttpPort, $LocalWsPort)) {
    if (-not (Test-LocalPortAvailable -Port $port)) {
        throw "Local port $port is already in use. Close the process using it or run with -LocalHttpPort 15015."
    }
}

$httpForward = "$($LocalHttpPort):127.0.0.1:5015"
$wsForward = "$($LocalWsPort):127.0.0.1:5016"
$sshArgs = @(
    "-N",
    "-o", "BatchMode=yes",
    "-o", "ClearAllForwardings=yes",
    "-o", "ExitOnForwardFailure=yes",
    "-o", "ServerAliveInterval=30",
    "-o", "ServerAliveCountMax=3",
    "-L", $httpForward,
    "-L", $wsForward,
    $SshAlias
)

$sshProcess = Start-Process -FilePath $sshCommand.Source -ArgumentList $sshArgs -PassThru -WindowStyle Hidden
$deadline = (Get-Date).AddSeconds($StartupTimeoutSeconds)
$httpReady = $false

while ((Get-Date) -lt $deadline) {
    Start-Sleep -Milliseconds 500
    $sshProcess.Refresh()
    if ($sshProcess.HasExited) {
        throw "SSH tunnel exited during startup. Check the SSH alias '$SshAlias' in your Windows .ssh/config."
    }

    try {
        $response = Invoke-WebRequest -Uri $Url -UseBasicParsing -TimeoutSec 3
        if ($response.StatusCode -ge 200 -and $response.StatusCode -lt 500) {
            $httpReady = $true
            break
        }
    }
    catch {
        # The remote Fairyground server may still be starting; retry until timeout.
    }
}

if (-not $httpReady) {
    Stop-Process -Id $sshProcess.Id -Force -ErrorAction SilentlyContinue
    throw "Fairyground did not respond within $StartupTimeoutSeconds seconds. Start 'scripts/run_fairyground_m1.sh' inside the Docker container and verify that Docker publishes 127.0.0.1:5015 and 127.0.0.1:5016."
}

@{
    ProcessId = $sshProcess.Id
    SshAlias = $SshAlias
    LocalHttpPort = $LocalHttpPort
    LocalWsPort = $LocalWsPort
    StartedAt = (Get-Date).ToString("o")
} | ConvertTo-Json | Set-Content -LiteralPath $StatePath -Encoding UTF8

Start-Process $Url
Write-Host "Fairyground opened: $Url"
Write-Host "The SSH tunnel is running in the background. Use close_fairyground.cmd to stop it."
