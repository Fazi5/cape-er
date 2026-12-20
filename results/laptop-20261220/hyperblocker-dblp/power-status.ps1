$b = Get-CimInstance Win32_Battery
Write-Output ("battery_status=" + $b.BatteryStatus + " charge=" + $b.EstimatedChargeRemaining + "%")
powercfg /getactivescheme
$k = Get-ItemProperty -Path 'HKLM:\SYSTEM\CurrentControlSet\Control\Power\User\PowerSchemes' -ErrorAction SilentlyContinue
Write-Output ("power_mode_overlay=" + $k.ActiveOverlayAcPowerScheme)
