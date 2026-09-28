#!/usr/bin/env pwsh
# Boot script untuk menjalankan service T-Nose XAI dan membuka halaman Laravel.

$tnoseScript = Join-Path -Path (Split-Path -Parent $MyInvocation.MyCommand.Path) -ChildPath "start-tnose.py"

Write-Host "`n[tnose] Memeriksa service T-Nose XAI..." -ForegroundColor Cyan

# Cek apakah service sudah aktif
try {
    $url = "http://127.0.0.1:5007/health"
    $response = Invoke-RestMethod -Uri $url -Method GET -TimeoutSec 3
    Write-Host "[tnose] Service sudah aktif di http://127.0.0.1:5007" -ForegroundColor Green
} catch {
    Write-Host "[tnose] Menjalankan FastAPI..." -ForegroundColor Yellow
    $toseDir = Join-Path -Path (Split-Path -Parent $toseScript) -ChildPath "services" / "tnose-xai"
    $python = $env:PYTHON_EXE or "python"
    $proc = & $python Join-Path -Path $toseDir -ChildPath "run.py"
    # Wait for service to be ready
    for ($i = 0; $i -lt 30; $i++) {
        try {
            $response = Invoke-RestMethod -Uri "http://127.0.0.1:5007/health" -Method GET -TimeoutSec 3
            Write-Host "[tnose] Aktif." -ForegroundColor Green
            break
        } catch {
            Start-Sleep -Seconds 1
        }
    }
    if (-not $proc) {
        Write-Error "Service T-Nose gagal jalan setelah 30 detik."
        exit 1
    }
}

Write-Host "Buka http://localhost:8000/teh" -ForegroundColor Cyan