# CAPE-ER multi-node cleanup (run on BOTH PCs in PowerShell as Administrator after the experiments):
#   powershell -ExecutionPolicy Bypass -File <path>\05_cleanup.ps1
# Removes the LAN firewall rule, restores the Hyper-V default for WSL, and removes
# mirrored networking from .wslconfig (your processors/memory lines are kept).
Remove-NetFirewallRule -DisplayName "CAPE-ER MPI (LAN)" -ErrorAction SilentlyContinue
Set-NetFirewallHyperVVMSetting -Name '{40E0AC32-46A5-438A-A0B2-2B479E8F2E90}' -DefaultInboundAction Block
$cfg = Join-Path $env:USERPROFILE ".wslconfig"
if (Test-Path $cfg) { (Get-Content $cfg) | Where-Object { $_ -notmatch '^\s*(networkingMode|firewall)\s*=' } | Set-Content $cfg -Encoding ascii; Get-Content $cfg }
wsl --shutdown
Write-Host "Done. In Ubuntu you can also stop the SSH server:  sudo systemctl disable --now ssh ssh.socket"
