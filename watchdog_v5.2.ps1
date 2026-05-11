#Requires -Version 5.1
# Sirius Watchdog v5.2 — adds SiriusNotify monitoring
$ErrorActionPreference = 'Continue'
$ProgressPreference = 'SilentlyContinue'
$Project = 'C:\Users\User\.claude\Sirius_project'
$LogFile = Join-Path $Project 'watchdog.log'
$StateF = Join-Path $Project 'watchdog_state.json'
$LockF = Join-Path $Project 'watchdog.lock'
$MonState = Join-Path $Project 'state.json'
$VpsHost = '193.242.109.68'

function wl($t,$m) { "$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') [$t] $m" | Add-Content -Path $LogFile -Encoding UTF8 }

# Mutex
if (Test-Path $LockF) {
  try { $ld=Get-Content $LockF -Raw|ConvertFrom-Json; $hb=if($ld.hb){((Get-Date)-[datetime]$ld.hb).TotalSeconds}else{999}
    if($hb -le 180){$p=Get-Process -Id $ld.pid -ErrorAction SilentlyContinue; if($p -and $p.ProcessName -like '*powershell*'){exit 0}}
  } catch {}
}
function lockhb { try { @{pid=$PID;hb=(Get-Date -Format 'yyyy-MM-ddTHH:mm:ss')}|ConvertTo-Json|Set-Content $LockF -Encoding utf8 } catch {} }

# Helpers
function ts($n){try{(Get-ScheduledTask -TaskName $n -ErrorAction Stop).State}catch{'NotFound'}}
function st($n){try{Start-ScheduledTask -TaskName $n -ErrorAction Stop;wl 'ACTION' "$n started";$true}catch{wl 'FAIL' ("Start "+$n+": "+$_.Exception.Message);$false}}
function sp($n){try{Stop-ScheduledTask -TaskName $n -ErrorAction Stop;wl 'ACTION' "$n stopped";$true}catch{$false}}
function cproxy{try{$r=Invoke-WebRequest -Uri 'http://127.0.0.1:8080/' -TimeoutSec 8 -UseBasicParsing -ErrorAction Stop;$r.StatusCode -lt 500}catch{$false}}
function cfresh{if(-not(Test-Path $MonState)){return $false}try{((Get-Date)-(Get-Item $MonState).LastWriteTime).TotalSeconds -lt 180}catch{$false}}
function csession{if(-not(Test-Path $MonState)){return $false}try{$d=Get-Content $MonState -Raw|ConvertFrom-Json;return($d.session_valid -ne $false)}catch{$false}}
function csshd{try{(Get-Service sshd -ErrorAction Stop).Status -eq 'Running'}catch{$false}}
function cvps{try{Test-NetConnection -ComputerName $VpsHost -Port 22222 -InformationLevel Quiet -WarningAction SilentlyContinue -ErrorAction Stop}catch{$false}}
function cinet{try{Test-NetConnection -ComputerName '8.8.8.8' -Port 443 -InformationLevel Quiet -WarningAction SilentlyContinue -ErrorAction Stop}catch{$false}}
function cnotify{try{$r=Invoke-WebRequest -Uri 'http://127.0.0.1:8181/notify' -Method POST -Body '{"text":"healthcheck"}' -Headers @{'X-Token'='Sirius2026sms';'Content-Type'='application/json'} -TimeoutSec 8 -UseBasicParsing -ErrorAction Stop;$r.StatusCode -eq 200}catch{$false}}

# Recovery
function rec($s,$comp){
  $c=$s.c.$comp; $now=Get-Date
  if($c.b -and (Get-Date $c.b) -gt $now){return}
  if($c.b){wl 'UNBLOCKED' $comp;$c.b=$null;$c.f=0}

  $healthy=switch($comp){
    'SSHD'{csshd}
    'Tunnel'{(ts 'SiriusTunnel') -eq 'Running'}
    'Monitor'{(ts 'SiriusMonitor') -eq 'Running'}
    'Proxy'{(ts 'SiriusProxy') -eq 'Running' -and (cproxy)}
    'Notify'{(ts 'SiriusNotify') -eq 'Running' -and (cnotify)}
    'Session'{(cfresh) -and (csession)}
  }

  if($healthy){if($c.f -gt 0){wl 'RECOVERED' $comp;$c.f=0}$c.ok=(Get-Date -Format 'yyyy-MM-ddTHH:mm:ss');return}

  $c.f++;$c.r24++; wl 'FAIL' "$comp fail=$($c.f)"
  $ok=$false
  if($comp -eq 'SSHD'){try{Start-Service sshd -ErrorAction Stop;Start-Sleep 2;$ok=csshd}catch{};if(-not$ok -and $c.f -ge 3){try{Restart-Service sshd -Force -ErrorAction Stop;Start-Sleep 5;$ok=csshd}catch{}}}
  elseif($comp -eq 'Tunnel'){$v=cvps;$i=cinet;if(-not$i){wl 'BLOCKED' "Tunnel: no inet";$c.b=(Get-Date).AddMinutes(10).ToString('yyyy-MM-ddTHH:mm:ss');return};if(-not$v){wl 'BLOCKED' "Tunnel: VPS down";$c.b=(Get-Date).AddMinutes(5).ToString('yyyy-MM-ddTHH:mm:ss');return};$ok=st 'SiriusTunnel'}
  elseif($comp -eq 'Monitor'){$ok=st 'SiriusMonitor'}
  elseif($comp -eq 'Proxy'){$ok=st 'SiriusProxy'}
  elseif($comp -eq 'Notify'){$ok=st 'SiriusNotify'}
  elseif($comp -eq 'Session'){wl 'WARN' 'Session stale'}

  if($ok){wl 'RECOVERED' "$comp ok";$c.f=0;$c.ok=(Get-Date -Format 'yyyy-MM-ddTHH:mm:ss');return}

  if($c.f -ge 3 -and $comp -ne 'Session' -and $comp -ne 'Notify'){$bm=[math]::Min([math]::Pow(2,[math]::Min($c.f-2,4)),30);$c.b=(Get-Date).AddMinutes($bm).ToString('yyyy-MM-ddTHH:mm:ss');wl 'BLOCKED' "$comp backoff ${bm}min"}
}

# In-memory state (NO disk reload - avoids PSCustomObject issues)
$state = @{cycle=0;tier='GREEN';tierSince=(Get-Date -Format 'yyyy-MM-ddTHH:mm:ss');
  c=@{SSHD=@{f=0;b=$null;ok=$null;r24=0};Tunnel=@{f=0;b=$null;ok=$null;r24=0};
      Monitor=@{f=0;b=$null;ok=$null;r24=0};Proxy=@{f=0;b=$null;ok=$null;r24=0};
      Notify=@{f=0;b=$null;ok=$null;r24=0};Session=@{f=0;ok=$null}}}
# Try to load previous state
if(Test-Path $StateF){
  try {
    $prev = Get-Content $StateF -Raw | ConvertFrom-Json
    if($prev.cycle){$state.cycle = $prev.cycle}
    if($prev.tier){$state.tier = $prev.tier}
    if($prev.tierSince){$state.tierSince = $prev.tierSince}
    wl 'INFO' "Loaded prev state: cycle=$($state.cycle) tier=$($state.tier)"
  } catch {wl 'WARN' 'Could not load prev state'}
}

function ss {
  $b = @{cycle=$state.cycle;tier=$state.tier;tierSince=$state.tierSince;
    c=@{
      SSHD=@{f=$state.c.SSHD.f;b=$state.c.SSHD.b;ok=$state.c.SSHD.ok;r24=$state.c.SSHD.r24};
      Tunnel=@{f=$state.c.Tunnel.f;b=$state.c.Tunnel.b;ok=$state.c.Tunnel.ok;r24=$state.c.Tunnel.r24};
      Monitor=@{f=$state.c.Monitor.f;b=$state.c.Monitor.b;ok=$state.c.Monitor.ok;r24=$state.c.Monitor.r24};
      Proxy=@{f=$state.c.Proxy.f;b=$state.c.Proxy.b;ok=$state.c.Proxy.ok;r24=$state.c.Proxy.r24};
      Notify=@{f=$state.c.Notify.f;b=$state.c.Notify.b;ok=$state.c.Notify.ok;r24=$state.c.Notify.r24};
      Session=@{f=$state.c.Session.f;ok=$state.c.Session.ok}
    }
  }
  try{$t="$StateF.tmp";$b|ConvertTo-Json -Depth 5|Set-Content $t -Enc utf8;Move-Item $t $StateF -Force}catch{wl 'FATAL' "ss: $($_.Exception.Message)"}
}

function ct {
  foreach($k in @('SSHD','Tunnel','Monitor','Proxy','Notify','Session')){if($state.c.$k.b){return 'ORANGE'}}
  foreach($k in @('SSHD','Tunnel','Monitor','Proxy','Notify')){if($state.c.$k.f -ge 3){return 'ORANGE'}}
  $hr=$false;foreach($k in @('SSHD','Tunnel','Monitor','Proxy','Notify','Session')){if($state.c.$k.f -gt 0){$hr=$true}}
  if($hr){return 'YELLOW'}
  return 'GREEN'
}

function freset {
  wl 'RESET' 'Full stack reset'
  sp 'SiriusProxy'; sp 'SiriusMonitor'; sp 'SiriusNotify'
  Start-Sleep 10
  st 'SiriusMonitor'; Start-Sleep 5
  st 'SiriusProxy'; Start-Sleep 3
  st 'SiriusNotify'
  $state.c.Monitor.f=0;$state.c.Monitor.b=$null;$state.c.Monitor.r24=0
  $state.c.Proxy.f=0;$state.c.Proxy.b=$null;$state.c.Proxy.r24=0
  $state.c.Notify.f=0;$state.c.Notify.b=$null;$state.c.Notify.r24=0
  $state.c.Session.f=0
  wl 'RESET' 'Complete'
}

# MAIN
@{pid=$PID;hb=(Get-Date -Format 'yyyy-MM-ddTHH:mm:ss')}|ConvertTo-Json|Set-Content $LockF -Enc utf8
wl 'START' "v5.2 PID=$PID tier=$($state.tier) cycle=$($state.cycle)"
$started=Get-Date; $hour=(Get-Date).Hour; $rh=0

while($true){
  try{
    $nt=ct
    if($nt -ne $state.tier){wl 'TIER' "$($state.tier)->$nt";$state.tier=$nt;$state.tierSince=(Get-Date -Format 'yyyy-MM-ddTHH:mm:ss')}

    if((Get-Date).Hour -ne $hour){wl 'STATS' "restarts=$rh tier=$($state.tier)";$rh=0;$hour=(Get-Date).Hour}

    rec $state 'SSHD'
    rec $state 'Tunnel'
    rec $state 'Monitor'
    rec $state 'Proxy'
    rec $state 'Notify'
    rec $state 'Session'

    if($rh -ge 5){freset;$rh=0}

    $state.cycle++
    ss
    lockhb

    if(((Get-Date)-$started).TotalHours -ge 24){wl 'SELF' '24h restart';Remove-Item $LockF -Force -ErrorAction SilentlyContinue;exit 0}
    if($state.cycle % 100 -eq 0){[GC]::Collect()}
  } catch { wl 'FATAL' "Loop: $($_.Exception.Message)";try{ss}catch{};try{lockhb}catch{} }
  Start-Sleep -Seconds 60
}
