$ErrorActionPreference = 'Stop'
$runtimeArchive = Join-Path $PSScriptRoot 'llama-b13171.zip'
$runtime = Join-Path $PSScriptRoot 'runtime'
$modelDir = Join-Path $PSScriptRoot 'models'
$model = Join-Path $modelDir 'Qwen3.5-4B-Q4_K_M.gguf'
$runtimeUrl = 'https://github.com/ggml-org/llama.cpp/releases/download/b13171/llama-b13171-bin-win-cpu-x64.zip'
$modelUrl = 'https://huggingface.co/unsloth/Qwen3.5-4B-GGUF/resolve/720bb031aae5488eae5d6a78768e6d826662b2ae/Qwen3.5-4B-Q4_K_M.gguf?download=true'

function Get-VerifiedFile($Url, $Location, $Digest) {
    if ((Test-Path -LiteralPath $Location) -and (Get-FileHash -LiteralPath $Location).Hash -eq $Digest) {
        return
    }
    $partial = "$Location.part"
    & curl.exe --fail --location --retry 3 --continue-at - --output $partial $Url
    if ($LASTEXITCODE -ne 0) { throw "Download interrupted. Run setup again to resume $Location." }
    if ((Get-FileHash -LiteralPath $partial).Hash -ne $Digest) {
        throw "Checksum mismatch. Inspect the download before retrying: $partial"
    }
    Move-Item -LiteralPath $partial -Destination $Location -Force
}

New-Item -ItemType Directory -Force $modelDir | Out-Null
Get-VerifiedFile $runtimeUrl $runtimeArchive '5d91f747a77f5418ba825ec7f6b7a51c31fdbada720a51ad6ba3c3982525fbef'
Expand-Archive -LiteralPath $runtimeArchive -DestinationPath $runtime -Force
Get-VerifiedFile $modelUrl $model '00fe7986ff5f6b463e62455821146049db6f9313603938a70800d1fb69ef11a4'
$smallModel = Join-Path $modelDir 'Qwen3.5-0.8B-Q4_K_M.gguf'
$smallUrl = 'https://huggingface.co/unsloth/Qwen3.5-0.8B-GGUF/resolve/6ab461498e2023f6e3c1baea90a8f0fe38ab64d0/Qwen3.5-0.8B-Q4_K_M.gguf?download=true'
Get-VerifiedFile $smallUrl $smallModel 'bd258782e35f7f458f8aced1adc053e6e92e89bc735ba3be89d38a06121dc517'
Write-Host 'Butler local inference is ready. Run local-ai/start.ps1 to start it.'
