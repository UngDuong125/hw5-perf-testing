# Runs each scenario (clean SUT each time) and takes controlled screenshots at fixed offsets.
# Needs: Task Manager open on the left half (it is elevated, cannot be moved by this script).
param([string[]]$Only)
$root="D:\KiemThuPM\hw05-eshop-performance"
$sut="C:\Users\binhl\AppData\Local\Temp\claude\035f830bf25e1418\a5a95b47-1342-44b5-9159-0b82cc9da6b7\scratchpad\sut"
$plans=@(
 @{n="stress";   p="23120034_Stress_20261130.jmx"; a="";                                      shots=@(150,340,450)},
 @{n="spike";    p="23120034_Spike_20261130.jmx";  a="";                                      shots=@(60,118,200)},
 @{n="load";     p="23120034_Load_20261130.jmx";   a="";                                      shots=@(100,250)},
 @{n="endurance";p="23120034_Load_20261130.jmx";   a="-Jthreads=100 -Jrampup=60 -Jduration=720"; shots=@(240,480,690)})
Remove-Item "$root\results\ALL_DONE.txt" -ErrorAction SilentlyContinue
Add-Type -MemberDefinition '[DllImport("kernel32.dll")] public static extern uint SetThreadExecutionState(uint f);' -Name K -Namespace W3; [W3.K]::SetThreadExecutionState(0x80000001)|Out-Null   # keep the machine awake during runs
foreach($s in $plans){
  if($Only -and ($Only -notcontains $s.n)){continue}
  Get-CimInstance Win32_Process -Filter "Name='powershell.exe'" | ? { $_.CommandLine -match "JMETER-LIVE" } | % { Stop-Process -Id $_.ProcessId -Force }
  $run=Start-Process powershell -PassThru -WindowStyle Hidden -ArgumentList '-NoProfile','-ExecutionPolicy','Bypass','-File',"$root\scripts\run_scenario.ps1",'-Name',$s.n,'-Plan',$s.p,'-RunDir',$sut,'-Props',"`"$($s.a)`""
  $t0=Get-Date; $i=1
  foreach($o in $s.shots){
    $wait=$o-((Get-Date)-$t0).TotalSeconds; if($wait -gt 0){Start-Sleep $wait}
    powershell -NoProfile -ExecutionPolicy Bypass -File "$root\scripts\arrange_and_shot.ps1" -Path "$root\evidence\screenshots\$($s.n)_live$i.png" -Tail "$root\results\$($s.n)\jmeter.console.txt"
    $i++ }
  $run.WaitForExit()
}
Get-CimInstance Win32_Process -Filter "Name='powershell.exe'" | ? { $_.CommandLine -match "JMETER-LIVE" } | % { Stop-Process -Id $_.ProcessId -Force }
Get-NetTCPConnection -LocalPort 3000 -State Listen -ErrorAction SilentlyContinue | % { Stop-Process -Id $_.OwningProcess -Force }
Add-Type -MemberDefinition '[DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h,int c);' -Name U -Namespace W2; Get-Process Code | ? MainWindowHandle -ne 0 | % { [W2.U]::ShowWindow($_.MainWindowHandle,9)|Out-Null }
"ALL DONE" | Out-File "$root\results\ALL_DONE.txt"
