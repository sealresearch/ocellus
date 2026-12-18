# names and places of visible controls, from Windows itself -> json file. Reads only
param([string]$out,[int]$ms=6000)
Add-Type -AssemblyName UIAutomationClient,UIAutomationTypes
Add-Type -TypeDefinition 'using System;using System.Runtime.InteropServices;public class W{[DllImport("user32.dll")]public static extern IntPtr GetForegroundWindow();[DllImport("user32.dll")]public static extern IntPtr FindWindow(string c,string n);[DllImport("user32.dll")]public static extern bool SetProcessDPIAware();}'
[void][W]::SetProcessDPIAware()
$A=[System.Windows.Automation.AutomationElement]; $CT=[System.Windows.Automation.ControlType]; $t=[Diagnostics.Stopwatch]::StartNew(); $L=@()
$want=@($CT::Button,$CT::Edit,$CT::TabItem,$CT::Hyperlink,$CT::ListItem,$CT::CheckBox,$CT::MenuItem,$CT::ComboBox,$CT::RadioButton,$CT::TreeItem)
$cond=New-Object System.Windows.Automation.OrCondition(@($want|%{New-Object System.Windows.Automation.PropertyCondition($A::ControlTypeProperty,$_)}))
$vis=New-Object System.Windows.Automation.AndCondition(@($cond,(New-Object System.Windows.Automation.PropertyCondition($A::IsOffscreenProperty,$false))))
$hs=@([W]::FindWindow('Shell_TrayWnd',$null),[W]::GetForegroundWindow())
for($w=0;$w -lt 2;$w++){ $h=$hs[$w]; if($h -eq [IntPtr]::Zero){continue}
 try{ $e=$A::FromHandle($h); foreach($x in $e.FindAll([System.Windows.Automation.TreeScope]::Descendants,$vis)){ if($t.ElapsedMilliseconds -gt $ms){break}
  $c=$x.Current; $r=$c.BoundingRectangle; if(!$c.Name -or $c.Name.Length -gt 60 -or $r.Width -lt 8 -or $r.Height -lt 8 -or $r.IsEmpty){continue}
  $p=$null; try{$p=$A::FromPoint((New-Object System.Windows.Point(($r.X+$r.Width/2),($r.Y+$r.Height/2))))}catch{}
  $ok=($w -eq 0); $q=$p; for($i=0;$i -lt 5 -and $q -ne $null;$i++){ if([System.Windows.Automation.Automation]::Compare($q,$x)){$ok=$true;break}; $q=[System.Windows.Automation.TreeWalker]::ControlViewWalker.GetParent($q)}
  if($ok){ $L+=@{n=$c.Name;k=$c.ControlType.ProgrammaticName.Substring(12);w=$w;b=@($r.X,$r.Y,$r.Right,$r.Bottom)} } } }catch{} }
[IO.File]::WriteAllText($out,(ConvertTo-Json @($L) -Compress -Depth 4))
"$($L.Count) things in $($t.ElapsedMilliseconds) ms"
