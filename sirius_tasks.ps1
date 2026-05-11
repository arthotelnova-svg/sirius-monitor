$proj='C:\Users\User\.claude\Sirius_project'
Write-Output '== tasks =='
foreach($n in 'SiriusMonitor','SiriusProxy','SiriusTunnel','SiriusWatchdog'){
  $t=Get-ScheduledTask $n
  $i=Get-ScheduledTaskInfo $n
  Write-Output "--- $n ---"
  Write-Output "State=$($t.State) LastRun=$($i.LastRunTime) LastResult=$($i.LastTaskResult)"
  foreach($a in $t.Actions){ Write-Output "Action=$($a.Execute) $($a.Arguments) WD=$($a.WorkingDirectory)" }
  Write-Output "RestartCount=$($t.Settings.RestartCount) RestartInterval=$($t.Settings.RestartInterval) StartWhenAvailable=$($t.Settings.StartWhenAvailable) Multiple=$($t.Settings.MultipleInstances) Limit=$($t.Settings.ExecutionTimeLimit)"
}
Write-Output '== project files =='
Get-ChildItem $proj -File | Select Name,Length,LastWriteTime | Sort Name | Format-Table -Auto | Out-String
Write-Output '== config public =='
Select-String -Path (Join-Path $proj 'config.py') -Pattern 'SIRIUS_HOST|USERNAME|POLL_INTERVAL|SMS_NOTIFY_URL|TELEGRAM_CHAT_IDS' | ForEach-Object { $_.Line }
