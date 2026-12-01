$sp="C:\Users\binhl\AppData\Local\Temp\claude\035f830bf25e1418\a5a95b47-1342-44b5-9159-0b82cc9da6b7\scratchpad\sut"
$r="D:\KiemThuPM\hw05-eshop-performance\scripts\run_scenario.ps1"
& $r -Name load -Plan 23120034_Load_20261130.jmx -RunDir $sp
& $r -Name stress -Plan 23120034_Stress_20261130.jmx -RunDir $sp
& $r -Name spike -Plan 23120034_Spike_20261130.jmx -RunDir $sp
& $r -Name endurance -Plan 23120034_Load_20261130.jmx -Props "-Jthreads=100 -Jrampup=60 -Jduration=720" -RunDir $sp
Get-NetTCPConnection -LocalPort 3000 -State Listen -ErrorAction SilentlyContinue | % { Stop-Process -Id $_.OwningProcess -Force }
"ALL DONE" | Out-File D:\KiemThuPM\hw05-eshop-performance\results\ALL_DONE.txt
