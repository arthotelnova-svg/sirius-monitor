$ErrorActionPreference = 'Stop'
$proj = 'C:\Users\User\.claude\Sirius_project'
$py = 'C:\Python314\python.exe'
$watchdog = Join-Path $proj 'sirius_watchdog.ps1'
$watchdogLog = Join-Path $proj 'watchdog.log'

$watchdogContent = @'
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
  Write-WdLog "Restarting $Name: $Reason"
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
      if (-not $tcp) { Write-WdLog "VPS $VpsHost:$VpsSshPort not reachable" }
    } catch {}

  } catch {
    Write-WdLog "loop error: $($_.Exception.Message)"
  }
  Start-Sleep -Seconds 60
}
'@
Set-Content -Path $watchdog -Value $watchdogContent -Encoding UTF8

# Normalize task actions to explicit Python path and robust restart settings.
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Seconds 0) -MultipleInstances IgnoreNew -RestartCount 999 -RestartInterval (New-TimeSpan -Minutes 1) -StartWhenAvailable
Set-ScheduledTask -TaskName SiriusMonitor -Action (New-ScheduledTaskAction -Execute $py -Argument 'sirius_monitor_v2.py' -WorkingDirectory $proj) -Settings $settings | Out-Null
Set-ScheduledTask -TaskName SiriusProxy   -Action (New-ScheduledTaskAction -Execute $py -Argument 'sirius_proxy.py' -WorkingDirectory $proj) -Settings $settings | Out-Null
Set-ScheduledTask -TaskName SiriusTunnel  -Action (New-ScheduledTaskAction -Execute $py -Argument 'ssh_tunnel.py' -WorkingDirectory $proj) -Settings $settings | Out-Null

# Watchdog: run at boot, restart on failure; it loops every 60 seconds.
$watchdogAction = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument '-NoProfile -ExecutionPolicy Bypass -File "C:\Users\User\.claude\Sirius_project\sirius_watchdog.ps1"' -WorkingDirectory $proj
$watchdogTrigger = New-ScheduledTaskTrigger -AtStartup
$watchdogSettings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Seconds 0) -MultipleInstances IgnoreNew -RestartCount 999 -RestartInterval (New-TimeSpan -Minutes 1) -StartWhenAvailable
Register-ScheduledTask -TaskName SiriusWatchdog -Action $watchdogAction -Trigger $watchdogTrigger -Settings $watchdogSettings -Description 'Keeps Sirius tunnel/proxy/monitor running and restarts stale components.' -Force | Out-Null

# Start/refresh runtime.
foreach($n in 'SiriusTunnel','SiriusProxy','SiriusMonitor','SiriusWatchdog') {
  Start-ScheduledTask -TaskName $n -ErrorAction SilentlyContinue
}
Start-Sleep -Seconds 8

$rows = foreach($n in 'SiriusMonitor','SiriusProxy','SiriusTunnel','SiriusWatchdog'){
  $t=Get-ScheduledTask $n
  $i=Get-ScheduledTaskInfo $n
  [pscustomobject]@{TaskName=$n;State=$t.State;LastRun=$i.LastRunTime;LastResult=$i.LastTaskResult;RestartCount=$t.Settings.RestartCount;StartWhenAvailable=$t.Settings.StartWhenAvailable}
}
$rows | Format-Table -Auto
Write-Host "watchdog=$watchdog"
