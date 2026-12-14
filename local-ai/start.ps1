$ErrorActionPreference = 'Stop'
$server = Join-Path $PSScriptRoot 'runtime/llama-server.exe'
$model = Join-Path $PSScriptRoot 'models/Qwen3.5-4B-Q4_K_M.gguf'
if (!(Test-Path -LiteralPath $server) -or !(Test-Path -LiteralPath $model)) {
    throw 'The local model or runtime is missing. Run local-ai/setup.ps1 first.'
}
& $server --model $model --alias butler-local --host 127.0.0.1 --port 8089 --threads 4 --threads-batch 4 --ctx-size 4096 --parallel 1 --cache-ram 0 --no-webui --no-slots --offline --cors-origins localhost --reasoning off
exit $LASTEXITCODE
