# start_backend.ps1
# Run from the repo root (AFDE_Jan26_Sharath_CCRTS)
# Usage:  .\start_backend.ps1

Write-Host "==> Installing/updating Python dependencies" -ForegroundColor Cyan
py -m pip install -r requirements.txt

Write-Host "==> Starting FastAPI backend on http://localhost:8000" -ForegroundColor Cyan
Write-Host "    Swagger UI:  http://localhost:8000/docs" -ForegroundColor DarkGray
Write-Host "    ReDoc:       http://localhost:8000/redoc" -ForegroundColor DarkGray
py -m uvicorn backend.main:app --reload --host 0.0.0.0 --port 8000
