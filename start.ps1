$ErrorActionPreference = 'Stop'
$projectDir = $PSScriptRoot
$python = Join-Path $projectDir '.venv/Scripts/python.exe'
$frontendDir = Join-Path $projectDir 'frontend'
$logDir = Join-Path $projectDir 'data/logs'
New-Item -ItemType Directory -Force $logDir | Out-Null

function Test-LocalService([string]$Url) {
    try { return (Invoke-WebRequest -UseBasicParsing -Uri $Url -TimeoutSec 2).StatusCode -eq 200 }
    catch { return $false }
}

function Start-LocalService($name, $url, $binary, $processArgs, $workingDir) {
    if (Test-LocalService $url) { Write-Host "$name is running at $url"; return }
    $process = Start-Process -FilePath $binary -ArgumentList $processArgs -WorkingDirectory $workingDir -PassThru -WindowStyle Hidden -RedirectStandardOutput (Join-Path $logDir "$name.out.log") -RedirectStandardError (Join-Path $logDir "$name.err.log")
    for ($attempt = 0; $attempt -lt 60; $attempt++) {
        if (Test-LocalService $url) {
            Write-Host "$name is running at $url"
            return
        }
        if ($process.HasExited) { throw "$name exited. See $logDir/$name.err.log" }
        Start-Sleep -Milliseconds 600
    }
    throw "$name has not become ready. See $logDir/$name.err.log"
}

if (!(Test-Path -LiteralPath $python)) { throw 'Install the Python environment as described in README.md.' }
$provider = $env:BUTLER_AI_PROVIDER
if (!$provider -and (Test-Path -LiteralPath (Join-Path $projectDir '.env'))) {
    $setting = Get-Content -LiteralPath (Join-Path $projectDir '.env') | Where-Object { $_ -match '^\s*BUTLER_AI_PROVIDER\s*=' } | Select-Object -Last 1
    if ($setting) { $provider = ($setting -split '=',2)[1].Trim().Trim('"').Trim("'") }
}
if (!$provider -or $provider -eq 'local') {
    $modelScript = Join-Path $projectDir 'local-ai/start.ps1'
    Start-LocalService 'model' 'http://127.0.0.1:8089/health' 'powershell.exe' @('-NoProfile','-ExecutionPolicy','Bypass','-File',('"' + $modelScript + '"')) $projectDir
    if ((Test-Path -LiteralPath (Join-Path $projectDir 'local-ai/models/Qwen3.5-0.8B-Q4_K_M.gguf')) -and $env:BUTLER_FAST_LOCAL -ne '0') {
        try {
            $classifier = Join-Path $projectDir 'local-ai/runtime/llama-server.exe'
            Start-LocalService 'small' 'http://127.0.0.1:8091/health' $classifier @('--model local-ai/models/Qwen3.5-0.8B-Q4_K_M.gguf --alias butler-small --host 127.0.0.1 --port 8091 --threads 4 --threads-batch 4 --ctx-size 1024 --parallel 1 --cache-ram 0 --no-webui --no-slots --offline --cors-origins localhost --reasoning off') $projectDir
            $env:BUTLER_FAST_LOCAL = '1'
        } catch {
            Write-Warning 'Fast classification unavailable. Butler will use the full model.'
        }
    }
}
Start-LocalService 'backend' 'http://127.0.0.1:8000/api/health' $python @('-m','uvicorn','backend.main:app','--host','127.0.0.1','--port','8000') $projectDir
Start-LocalService 'frontend' 'http://127.0.0.1:5173/' 'node.exe' @('node_modules/vite/bin/vite.js','--host','127.0.0.1','--port','5173','--strictPort') $frontendDir
Write-Host 'Open http://127.0.0.1:5173/demo for the housekeeping lobby.'
