from pathlib import Path
p=Path(r'C:\Users\User\.claude\Sirius_project\sirius_watchdog.ps1')
s=p.read_text(encoding='utf-8')
s=s.replace('Write-WdLog "Restarting $Name: $Reason"','Write-WdLog "Restarting ${Name}: $Reason"')
s=s.replace('Write-WdLog "VPS $VpsHost:$VpsSshPort not reachable"','Write-WdLog "VPS ${VpsHost}:${VpsSshPort} not reachable"')
p.write_text(s, encoding='utf-8')
print('fixed')
