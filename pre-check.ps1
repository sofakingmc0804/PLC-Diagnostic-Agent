# PLC Diagnostic Agent — Network Pre-Check
# Run this before starting the diagnostic workflow
# Usage: .\pre-check.ps1 -ControllerIP "192.168.1.10"

param(
    [Parameter(Mandatory=$true)]
    [string]$ControllerIP
)

Write-Host "═══════════════════════════════════════════" -ForegroundColor Cyan
Write-Host "  PLC DIAGNOSTIC AGENT — PRE-CHECK" -ForegroundColor Cyan
Write-Host "═══════════════════════════════════════════" -ForegroundColor Cyan
Write-Host ""

# 1. Network connectivity
Write-Host "[1/4] Pinging CompactLogix at $ControllerIP..." -ForegroundColor Yellow
$ping = Test-Connection -ComputerName $ControllerIP -Count 3 -ErrorAction SilentlyContinue
if ($ping) {
    $latencies = $ping | ForEach-Object { if ($null -ne $_.Latency) { $_.Latency } else { $_.ResponseTime } }
    $avgLatency = ($latencies | Measure-Object -Average).Average
    Write-Host "  PASS — Avg latency: $([math]::Round($avgLatency, 1))ms" -ForegroundColor Green
} else {
    Write-Host "  FAIL — No response from $ControllerIP" -ForegroundColor Red
    Write-Host "  Check: Ethernet cable, IP settings, controller power" -ForegroundColor Red
}
Write-Host ""

# 2. Check if Studio 5000 is running
Write-Host "[2/4] Checking for Studio 5000 process..." -ForegroundColor Yellow
$studio = Get-Process -Name "LogixDesigner*", "RSLogix5000*" -ErrorAction SilentlyContinue
if ($studio) {
    foreach ($proc in $studio) {
        Write-Host "  FOUND — $($proc.ProcessName) (PID: $($proc.Id))" -ForegroundColor Green
        if ($proc.MainWindowTitle) {
            Write-Host "  Window: $($proc.MainWindowTitle)" -ForegroundColor Gray
        }
    }
} else {
    Write-Host "  NOT FOUND — Studio 5000 is not running" -ForegroundColor Red
    Write-Host "  Launch Studio 5000 and open/upload the project before continuing" -ForegroundColor Red
}
Write-Host ""

# 3. Check Ethernet adapter status
Write-Host "[3/4] Checking network adapters..." -ForegroundColor Yellow
$adapters = Get-NetAdapter | Where-Object { $_.Status -eq "Up" -and $_.MediaType -eq "802.3" }
if ($adapters) {
    foreach ($a in $adapters) {
        $ipConfig = Get-NetIPAddress -InterfaceIndex $a.InterfaceIndex -AddressFamily IPv4 -ErrorAction SilentlyContinue
        foreach ($ip in $ipConfig) {
            Write-Host "  $($a.Name): $($ip.IPAddress)/$($ip.PrefixLength)" -ForegroundColor Green
        }
    }
} else {
    Write-Host "  No active wired Ethernet adapters found" -ForegroundColor Red
}
Write-Host ""

# 4. Check if RSLinx is running (needed for Studio 5000 comms)
Write-Host "[4/4] Checking for RSLinx..." -ForegroundColor Yellow
$rslinx = Get-Process -Name "RSLinx*", "rslinx*" -ErrorAction SilentlyContinue
$rslinxService = Get-Service -Name "RSLinx*" -ErrorAction SilentlyContinue | Where-Object { $_.Status -eq "Running" }
if ($rslinx -or $rslinxService) {
    Write-Host "  PASS — RSLinx is running" -ForegroundColor Green
} else {
    Write-Host "  WARNING — RSLinx process/service not detected" -ForegroundColor Yellow
    Write-Host "  Studio 5000 may handle comms internally on newer versions" -ForegroundColor Gray
}
Write-Host ""

Write-Host "═══════════════════════════════════════════" -ForegroundColor Cyan
Write-Host "  PRE-CHECK COMPLETE" -ForegroundColor Cyan
Write-Host "═══════════════════════════════════════════" -ForegroundColor Cyan
Write-Host ""
Write-Host "If all checks pass, tell Claude: 'Run PLC diagnostic'" -ForegroundColor White
Write-Host "Claude needs: Studio 5000 visible, online, no modal dialogs" -ForegroundColor Gray
