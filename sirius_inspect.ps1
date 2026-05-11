foreach($n in 'SiriusMonitor','SiriusProxy','SiriusTunnel'){
  Write-Output "--- $n ---"
  $t=Get-ScheduledTask $n
  $i=Get-ScheduledTaskInfo $n
  Write-Output "State=$($t.State) LastRun=$($i.LastRunTime) LastResult=$($i.LastTaskResult) Next=$($i.NextRunTime)"
  foreach($a in $t.Actions){ Write-Output "Action=$($a.Execute) $($a.Arguments) WD=$($a.WorkingDirectory)" }
  Write-Output "RestartCount=$($t.Settings.RestartCount) RestartInterval=$($t.Settings.RestartInterval) StartWhenAvailable=$($t.Settings.StartWhenAvailable) Multiple=$($t.Settings.MultipleInstances) Limit=$($t.Settings.ExecutionTimeLimit)"
  foreach($tr in $t.Triggers){ Write-Output "TriggerType=$($tr.CimClass.CimClassName) Enabled=$($tr.Enabled)" }
}
