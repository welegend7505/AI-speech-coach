# Phase 0: start Ollama if needed and pull llama3.2:3b (~2 GB download).
# Ollama is already installed on this machine. If that ever changes,
# get the installer from https://ollama.com/download/windows
#
# Usage:  powershell -ExecutionPolicy Bypass -File scripts\setup_ollama.ps1
$ErrorActionPreference = "Stop"

function Test-OllamaUp {
    try { Invoke-RestMethod -Uri "http://localhost:11434/api/version" -TimeoutSec 2 | Out-Null; return $true }
    catch { return $false }
}

Write-Host "[1/3] Ollama: $(ollama --version)"

if (-not (Test-OllamaUp)) {
    Write-Host "[2/3] Starting Ollama server (hidden background window)..."
    Start-Process -WindowStyle Hidden -FilePath "ollama" -ArgumentList "serve"
    $ready = $false
    for ($i = 0; $i -lt 30; $i++) {
        if (Test-OllamaUp) { $ready = $true; break }
        Start-Sleep -Seconds 1
    }
    if (-not $ready) { throw "Ollama server did not start. Run 'ollama serve' in another window, then rerun this script." }
} else {
    Write-Host "[2/3] Ollama server already running"
}

Write-Host "[3/3] Pulling llama3.2:3b (~2 GB download - let it finish)..."
ollama pull llama3.2:3b
if ($LASTEXITCODE -ne 0) { throw "Model pull failed." }

Write-Host "Smoke test (first run loads the model into RAM, can take ~30-60s)..."
ollama run llama3.2:3b "Reply with exactly: OLLAMA_OK"

Write-Host ""
Write-Host "Done - Ollama + llama3.2:3b ready." -ForegroundColor Green
