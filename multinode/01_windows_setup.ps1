# CAPE-ER multi-node step 1 (run on BOTH PCs in PowerShell **as Administrator**):
#   powershell -ExecutionPolicy Bypass -File C:\programs\PDC\cape-er\multinode\01_windows_setup.ps1
# Switches WSL to mirrored networking (WSL uses the PC's own Wi-Fi/LAN IP) and lets
# other PCs on the local network reach WSL (needed for SSH and MPI). Then restarts WSL.
$cfg = Join-Path $env:USERPROFILE ".wslconfig"
$lines = @(); if (Test-Path $cfg) { $lines = Get-Content $cfg }
if (-not ($lines -match '^\s*\[wsl2\]')) { $lines = @('[wsl2]') + $lines }
$lines = $lines | Where-Object { $_ -notmatch '^\s*networkingMode\s*=' -and $_ -notmatch '^\s*firewall\s*=' }
$out = @(); foreach ($l in $lines) { $out += $l; if ($l -match '^\s*\[wsl2\]') { $out += 'networkingMode=mirrored'; $out += 'firewall=true' } }
Set-Content -Path $cfg -Value $out -Encoding ascii
Write-Host "---- $cfg ----"; Get-Content $cfg
# Allow inbound connections to WSL through the Hyper-V firewall (WSL's VM creator id)
Set-NetFirewallHyperVVMSetting -Name '{40E0AC32-46A5-438A-A0B2-2B479E8F2E90}' -DefaultInboundAction Allow
# Allow inbound TCP from the local subnet in Windows Firewall as well (SSH on 2222 + MPI's dynamic ports)
if (-not (Get-NetFirewallRule -DisplayName "CAPE-ER MPI (LAN)" -ErrorAction SilentlyContinue)) {
  New-NetFirewallRule -DisplayName "CAPE-ER MPI (LAN)" -Direction Inbound -Protocol TCP -LocalPort Any -RemoteAddress LocalSubnet -Action Allow | Out-Null }
wsl --shutdown
Write-Host "`nDone. Reopen Ubuntu. Make sure this Wi-Fi/hotspot is set to 'Private network' in Windows Settings > Network."
Write-Host "To undo later: remove the networkingMode/firewall lines from $cfg and run: Remove-NetFirewallRule -DisplayName 'CAPE-ER MPI (LAN)'"
