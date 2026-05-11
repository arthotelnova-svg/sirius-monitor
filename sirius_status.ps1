$Project='C:\Users\User\.claude\Sirius_project'
$StateFile=Join-Path $Project 'state.json'
if (Test-Path $StateFile) {
  $s=Get-Content $StateFile -Raw | ConvertFrom-Json
  $age=[int]((Get-Date)-([datetime]$s.last_poll_time)).TotalSeconds
  Write-Output "age=$age"
} else { Write-Output 'age=999999' }
$tasks = Get-ScheduledTask SiriusMonitor,SiriusProxy,SiriusTunnel,SiriusWatchdog,SiriusNotify | ForEach-Object { '{0}:{1}' -f $_.TaskName,$_.State }
Write-Output ($tasks -join ',')
