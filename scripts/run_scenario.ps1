# Usage: powershell -File scripts/run_scenario.ps1 -Name load -Plan 23120034_Load_20261130.jmx [-Props "-Jthreads=50"]
# Restarts the SUT from a clean DB (database.js DROP/CREATE on start => also resets login lockout),
# samples the node process (CPU/RAM) every 2s, runs JMeter headless, builds the HTML report.
param([string]$Name,[string]$Plan,[string]$Props="",[string]$SutDir="D:\KiemThuPM\eshop-sut\backend",[string]$RunDir)
$Props = $Props.Trim([char]34).Trim()
$root = Split-Path $PSScriptRoot -Parent
$jm = "C:\Users\binhl\Downloads\apache-jmeter-5.6.3\apache-jmeter-5.6.3\bin\jmeter.bat"
$out = Join-Path $root "results\$Name"
Remove-Item $out -Recurse -Force -ErrorAction SilentlyContinue; New-Item -ItemType Directory -Force $out | Out-Null
Get-NetTCPConnection -LocalPort 3000 -State Listen -ErrorAction SilentlyContinue | % { Stop-Process -Id $_.OwningProcess -Force }
Start-Sleep 1
$sut = Start-Process node -ArgumentList server.js -WorkingDirectory $RunDir -PassThru -WindowStyle Hidden -RedirectStandardOutput "$out\sut.out.log" -RedirectStandardError "$out\sut.err.log"
Start-Sleep 3
$mon = Start-Job -ArgumentList $sut.Id,"$out\resource.csv" -ScriptBlock {
  param($id,$f)
  "time,cpu_pct,working_set_mb,private_mb,threads,handles" | Out-File $f -Encoding ascii
  $prev=(Get-Process -Id $id).CPU; $pt=Get-Date; $n=[Environment]::ProcessorCount
  while($true){ Start-Sleep 2; $p=Get-Process -Id $id -ErrorAction SilentlyContinue; if(-not $p){break}
    $now=Get-Date; $cpu=[math]::Round((($p.CPU-$prev)/($now-$pt).TotalSeconds)/$n*100,1); $prev=$p.CPU; $pt=$now
    "{0},{1},{2},{3},{4},{5}" -f $now.ToString("HH:mm:ss"),$cpu,[math]::Round($p.WorkingSet64/1MB,1),[math]::Round($p.PrivateMemorySize64/1MB,1),$p.Threads.Count,$p.HandleCount | Out-File $f -Append -Encoding ascii } }
$args2 = @("-n","-t","$root\testplans\$Plan","-l","$out\$Name.jtl","-j","$out\jmeter.log","-e","-o","$out\report") + ($Props -split " " | ? {$_})
$t0=Get-Date; & $jm @args2 | Out-File "$out\jmeter.console.txt"; $t1=Get-Date
Stop-Job $mon; Remove-Job $mon
"start=$t0 end=$t1 props=$Props sutpid=$($sut.Id)" | Out-File "$out\run-info.txt"
python "$root\skill\eshop-perf-testing\scripts\analyze_jtl.py" "$out\$Name.jtl" --bucket 10 --sla-p95 1000 --sla-err 1 --md "$out\analysis.md" --json "$out\analysis.json" | Out-Null
