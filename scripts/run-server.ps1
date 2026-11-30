<#
.SYNOPSIS
  Start the patched llama-server with the qualified XeDraft v1 settings, on this computer only (127.0.0.1).

.DESCRIPTION
  Sets the six XeDraft switches for this process only (nothing is stored), then starts llama-server in the
  foreground. Stop it with Ctrl+C. Run `llama-server --list-devices` first to find your GPU's Vulkan device name.
  Inherited GGML_VK_HN_*, HN_* and LLAMA_ARG_* variables are always cleared for this process first.
  -Stock    leaves the six v1 switches unset and keeps MTP. For a benchmark stock control, use the official b12484 payload,
            a clean environment and the exact cache-disabled argv in docs/REPRODUCE.md, not this convenience launcher.
  -NoDraftVocab  keeps the kernel switches but uses the full draft vocabulary (recommended for Chinese/Japanese/Korean).
  -NoMtp    turns off multi-token prediction (plain decoding).

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File scripts\run-server.ps1 -Server C:\hn\build\bin\llama-server.exe -Model D:\models\qwen3.8-27b-q6_k.gguf -Device Vulkan0
#>
param(
    [Parameter(Mandatory = $true)][string]$Server,
    [Parameter(Mandatory = $true)][string]$Model,
    [Parameter(Mandatory = $true)][string]$Device,
    [int]$Port = 19400,
    [int]$Context = 65536,
    [int]$ReasoningBudget = 768,
    [switch]$Stock,
    [switch]$NoDraftVocab,
    [switch]$NoMtp
)
$ErrorActionPreference = 'Stop'
foreach ($p in $Server, $Model) { if (-not (Test-Path -LiteralPath $p)) { throw "not found: $p" } }

$switches = [ordered]@{
    'GGML_VK_HN_XE2_MMVQ_ROWS'          = 'q6_K=2,q8_0=4'
    'GGML_VK_HN_XE2_MMVQ_ROWS_MIN_COLS' = '2'
    'GGML_VK_HN_XE2_MMQ_STAGE_ALIAS'    = '1'
    'GGML_VK_HN_XE2_MMQ_TILE_Q6K'       = '512,64,512,32,32,32,2,16'
    'GGML_VK_HN_XE2_GDN_COLS'           = '4'
    'HN_MTP_DRAFT_VOCAB'                = '98304'
}
# Clear inherited XeDraft/experimental and LLAMA_ARG_* variables (process-local), so no leftover setting can
# change a run, then set only the requested switches.
$inherited = @(Get-ChildItem Env: | Where-Object { $_.Name -match '^(GGML_VK_HN_|HN_|LLAMA_ARG_)' } | ForEach-Object Name)
if ($inherited.Count) { Write-Host "cleared inherited variables: $($inherited -join ', ')" }
foreach ($k in $inherited) { Remove-Item "Env:$k" -ErrorAction SilentlyContinue }
if (-not $Stock) {
    foreach ($k in $switches.Keys) {
        if ($NoDraftVocab -and $k -eq 'HN_MTP_DRAFT_VOCAB') { continue }
        Set-Item "Env:$k" $switches[$k]
    }
}
# Upstream llama.cpp Vulkan switch; set in every qualified run (stock controls included), so it is set here too
$env:GGML_VK_DISABLE_HOST_VISIBLE_VIDMEM = '1'

$serverArgs = @('-m', $Model, '--device', $Device, '-sm', 'none', '--gpu-layers', 'all', '-np', '1', '-c', "$Context",
          '-b', '512', '-ub', '512', '-fa', 'on', '-ctk', 'f16', '-ctv', 'f16', '--fit', 'off',
          '--no-mmproj', '--no-ui', '--reasoning-budget', "$ReasoningBudget",
          '--host', '127.0.0.1', '--port', "$Port")
if (-not $NoMtp) { $serverArgs += @('--spec-type', 'draft-mtp', '--spec-draft-n-max', '3', '--spec-draft-sampling', 'probabilistic') }

$mode = if ($Stock) { 'stock (all XeDraft switches unset)' } elseif ($NoDraftVocab) { 'XeDraft, full draft vocabulary' } else { 'XeDraft v1 (qualified settings)' }
Write-Host "mode: $mode; MTP: $(-not $NoMtp); listening on http://127.0.0.1:$Port (this computer only)"
& $Server @serverArgs
exit $LASTEXITCODE
