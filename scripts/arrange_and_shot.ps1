# Controlled capture: console tailing the JMeter run on the left (Task Manager is elevated, so the user snaps it to the right half), screenshot the primary monitor.
param([string]$Path,[string]$Tail)   # $Tail = path of jmeter.console.txt to show
Add-Type -AssemblyName System.Windows.Forms,System.Drawing
Add-Type @"
using System; using System.Runtime.InteropServices;
public class W { [DllImport("user32.dll",CharSet=CharSet.Unicode)] public static extern IntPtr FindWindow(string c,string t); [DllImport("user32.dll")] public static extern bool SetProcessDPIAware(); [DllImport("user32.dll")] public static extern bool MoveWindow(IntPtr h,int x,int y,int w,int ht,bool r);
 [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h,int c);
 [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
 [DllImport("user32.dll")] public static extern bool SetWindowPos(IntPtr h,IntPtr a,int x,int y,int w,int ht,uint f); }
"@
[W]::SetProcessDPIAware()|Out-Null
$scr=[System.Windows.Forms.Screen]::PrimaryScreen.WorkingArea
$lw=[int]($scr.Width*0.5); $rw=$scr.Width-$lw
function PlaceH($h,$x,$w){ [W]::ShowWindow($h,9)|Out-Null; [W]::MoveWindow($h,$x,$scr.Top,$w,$scr.Height,$true)|Out-Null; [W]::SetWindowPos($h,[IntPtr](-1),$x,$scr.Top,$w,$scr.Height,0x40)|Out-Null; [W]::SetForegroundWindow($h)|Out-Null }
Get-Process Code -ErrorAction SilentlyContinue | ? MainWindowHandle -ne 0 | % { [W]::ShowWindow($_.MainWindowHandle,6)|Out-Null }   # minimise the editor so only monitor+console are in frame
$h=[W]::FindWindow($null,"JMETER-LIVE")
if($h -eq [IntPtr]::Zero){ Start-Process conhost.exe -ArgumentList 'powershell','-NoProfile','-Command',"`$Host.UI.RawUI.WindowTitle='JMETER-LIVE'; while(-not (Test-Path '$Tail')){Start-Sleep 1}; Get-Content '$Tail' -Wait -Tail 40"; Start-Sleep 3; $h=[W]::FindWindow($null,"JMETER-LIVE") }
if($h -ne [IntPtr]::Zero){ PlaceH $h $lw $rw }
Start-Sleep 1; if($h -ne [IntPtr]::Zero){ PlaceH $h $lw $rw }; Start-Sleep 2
$bmp=New-Object System.Drawing.Bitmap $scr.Width,$scr.Height
$g=[System.Drawing.Graphics]::FromImage($bmp); $g.CopyFromScreen($scr.Left,$scr.Top,0,0,$bmp.Size)
$bmp.Save($Path,[System.Drawing.Imaging.ImageFormat]::Png); $g.Dispose(); $bmp.Dispose()
