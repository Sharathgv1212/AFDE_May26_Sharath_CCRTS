# start_frontend.ps1
# Run from the repo root (AFDE_Jan26_Sharath_CCRTS)
# Usage:  .\start_frontend.ps1

# One-time: ensure npm uses PowerShell (cmd.exe is disabled by admin policy)
$currentShell = (npm config get script-shell 2>$null)
if ($currentShell -notlike "*powershell*") {
    Write-Host "==> Setting npm script-shell to powershell.exe" -ForegroundColor Yellow
    npm config set script-shell "powershell.exe"
}

Push-Location "$PSScriptRoot\frontend"
try {
    if (-not (Test-Path "node_modules")) {
        Write-Host "==> Installing frontend dependencies" -ForegroundColor Cyan
        npm install
    }
    Write-Host "==> Starting Vite dev server on http://localhost:5173" -ForegroundColor Cyan
    npm run dev
}
finally {
    Pop-Location
}
