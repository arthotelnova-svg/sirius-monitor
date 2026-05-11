$ErrorActionPreference = 'Continue'
$Project = 'C:\Users\User\.claude\Sirius_project'
$LogFile = Join-Path $Project 'watchdog.log'
$StateFile = Join-Path $Project 'state.json'
$VpsHost = '193.242.109.68'
$VpsSshPort = 22222

function Write-WdLog([string]$Message) {
  $line = "$(Get-Date -Format 'dd.MM.yyyy HH:mm:ss') [WATCHDOG] $Message"
  Add-Content -Path $LogFile -Encoding UTF8 -Value $line
}

function Ensure-TaskRunning([string]$Name) {
  try {
    $task = Get-ScheduledTask -TaskName $Name -ErrorAction Stop
    if ($task.State -ne 'Running') {
      Write-WdLog "$Name is $($task.State); starting"
      Start-ScheduledTask -TaskName $Name
      Start-Sleep -Seconds 5
    }
  } catch {
    Write-WdLog "$Name check failed: $($_.Exception.Message)"
  }
}

function Restart-Task([string]$Name, [string]$Reason) {
  Write-WdLog "Restarting ${Name}: $Reason"
  try { Stop-ScheduledTask -TaskName $Name -ErrorAction SilentlyContinue } catch {}
  Start-Sleep -Seconds 3
  try { Start-ScheduledTask -TaskName $Name } catch { Write-WdLog "Start $Name failed: $($_.Exception.Message)" }
}

Write-WdLog 'started'
while ($true) {
  try {
    Ensure-TaskRunning 'SiriusTunnel'
    Ensure-TaskRunning 'SiriusProxy'
    Ensure-TaskRunning 'SiriusMonitor'

    # Proxy local HTTP must answer quickly. HEAD is not supported by backend, use GET.
    try {
      $r = Invoke-WebRequest -UseBasicParsing -TimeoutSec 8 -Uri 'http://127.0.0.1:8080/'
      if ($r.StatusCode -lt 200 -or $r.StatusCode -ge 500) {
        Restart-Task 'SiriusProxy' "local proxy status $($r.StatusCode)"
      }
    } catch {
      Restart-Task 'SiriusProxy' "local proxy failed: $($_.Exception.Message)"
    }

    # Monitor must keep state.json fresh. With POLL_INTERVAL=3s, >120s is stale.
    if (Test-Path $StateFile) {
      $age = (New-TimeSpan -Start (Get-Item $StateFile).LastWriteTime -End (Get-Date)).TotalSeconds
      if ($age -gt 120) {
        Restart-Task 'SiriusMonitor' "state.json stale ${age}s"
      }
    } else {
      Restart-Task 'SiriusMonitor' 'state.json missing'
    }

    # Basic VPS reachability for tunnel reconnect loop diagnostics.
    try {
      $tcp = Test-NetConnection -ComputerName $VpsHost -Port $VpsSshPort -InformationLevel Quiet -WarningAction SilentlyContinue
      if (-not $tcp) { Write-WdLog "VPS ${VpsHost}:${VpsSshPort} not reachable" }
    } catch {}

  } catch {
    Write-WdLog "loop error: $($_.Exception.Message)"
  }
  Start-Sleep -Seconds 60
}
