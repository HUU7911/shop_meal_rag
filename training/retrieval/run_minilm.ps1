$ErrorActionPreference = "Stop"
$cache = docker inspect ai3608qa-chatbot-1 --format '{{range .Mounts}}{{if eq .Destination "/models"}}{{.Name}}{{end}}{{end}}'
if (!$cache) {throw "Missing model cache"}
Push-Location (Resolve-Path "$PSScriptRoot/../..")
try {
    python -m training.retrieval.validate
    if ($LASTEXITCODE) {throw "Dataset check failed"}
    docker run --rm --network none --mount "type=bind,source=$PSScriptRoot,target=/work" --mount "type=volume,source=$cache,target=/models,readonly" -e HF_HUB_OFFLINE=1 -e HF_HUB_DISABLE_PROGRESS_BARS=1 -e TOKENIZERS_PARALLELISM=false ai3608qa-chatbot python -u /work/finetune.py
    if ($LASTEXITCODE) {throw "Training failed"}
    docker run --rm --network none --mount "type=bind,source=$PSScriptRoot,target=/work" --mount "type=volume,source=$cache,target=/models,readonly" -e HF_HUB_OFFLINE=1 -e HF_HUB_DISABLE_PROGRESS_BARS=1 -e TOKENIZERS_PARALLELISM=false ai3608qa-chatbot python -u /work/compare_hybrid.py
    if ($LASTEXITCODE) {throw "Hybrid verification failed"}
    python -m training.retrieval.report
    if ($LASTEXITCODE) {throw "Report verification failed"}
} finally {
    Pop-Location
}
