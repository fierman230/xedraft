<#
.SYNOPSIS
  Clone llama.cpp b12484, apply the XeDraft v1 patches, verify the source tree, build the Vulkan
  llama-server, and stage a runnable folder laid out like the qualified one.

.DESCRIPTION
  Use a dedicated -WorkDir that is new or empty. Each build or retry needs its own directory.
  Writes only inside -WorkDir: the clone goes to <WorkDir>\llama.cpp, the build to <WorkDir>\build and the
  runnable result to <WorkDir>\stage. The stage is the official llama.cpp b12484 Windows Vulkan release (which
  supplies the unmodified CPU backends and tools) with the 8 XeDraft-built modules copied over it: the same
  layout as the qualified payload. The release ZIP must match the pinned SHA-256 before extraction.
  It is downloaded from GitHub unless you pass -ReleaseZip.
  It changes no system settings and installs nothing. Prerequisites (install them yourself first; see docs/INSTALL.md):
    Git, CMake (3.21 or newer), Ninja, Visual Studio 2022 Build Tools with "Desktop development with C++",
    and the Vulkan SDK (sets VULKAN_SDK). The qualified build used MSVC 14.44.35207 and Vulkan SDK 1.4.357.0.
  The clone and llama.cpp's own CMake dependency downloads (for example BoringSSL) need internet access.
  Windows PowerShell 5.1 compatible.

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File scripts\build-windows.ps1 -WorkDir C:\hn
#>
param(
    [string]$WorkDir = (Join-Path (Get-Location) 'hn-build'),
    [int]$Jobs = [Environment]::ProcessorCount,
    [string]$Repo = 'https://github.com/ggml-org/llama.cpp.git',
    [string]$ReleaseZip,  # path to llama-b12484-bin-win-vulkan-x64.zip if you downloaded it yourself
    [switch]$SourceOnly   # stop after the patched source tree is verified (no compiler or Vulkan SDK needed)
)
$ErrorActionPreference = 'Stop'
$BaseTag = 'b12484'
$BaseCommit = '8b8ca4c98e03d1b9af474db3f00aa23e6918923c'
$ExpectedTree = 'a438ed7e2b11c624361eab26b31a66444a77f1b5'
$Patches = Join-Path $PSScriptRoot '..\patches'
$ReleaseUrl = "https://github.com/ggml-org/llama.cpp/releases/download/$BaseTag/llama-$BaseTag-bin-win-vulkan-x64.zip"
$ReleaseSha256 = '7b3e8d08c7a309cc527be2074d73c4b9ecda76f9e021eae5feccb9fbb11f9595'   # the zip the qualified payload was staged from
$Modules = 'ggml.dll', 'ggml-base.dll', 'ggml-vulkan.dll', 'llama.dll', 'llama-common.dll', 'llama-server-impl.dll', 'llama-server.exe', 'mtmd.dll'

function Need($name) { if (-not (Get-Command $name -ErrorAction SilentlyContinue)) { throw "$name not found on PATH (see docs/INSTALL.md)" } }
function Invoke-Git { & git.exe @args; if ($LASTEXITCODE -ne 0) { throw "git $($args -join ' ') failed ($LASTEXITCODE)" } }

$WorkDir = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($WorkDir)
if (Test-Path -LiteralPath $WorkDir) {
    $directory = Get-Item -LiteralPath $WorkDir -Force
    if (-not $directory.PSIsContainer -or ($directory.Attributes -band [IO.FileAttributes]::ReparsePoint) -or
        (Get-ChildItem -LiteralPath $WorkDir -Force | Select-Object -First 1)) {
        throw "Use a dedicated, new or empty build directory: $WorkDir"
    }
}

function Assert-ReleaseArchive([string]$Path) {
    $hash = (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLowerInvariant()
    if ($hash -ne $ReleaseSha256) {
        throw "Release ZIP SHA-256 mismatch: expected $ReleaseSha256, got $hash."
    }
}

if (-not $SourceOnly -and $ReleaseZip) { Assert-ReleaseArchive $ReleaseZip }

Need git
if (-not $SourceOnly) {
Need cmake; Need ninja
if (-not $env:VULKAN_SDK -or -not (Test-Path (Join-Path $env:VULKAN_SDK 'Bin\glslc.exe'))) { throw 'VULKAN_SDK is not set or has no Bin\glslc.exe: install the Vulkan SDK and open a new terminal' }
$vswhere = Join-Path ${env:ProgramFiles(x86)} 'Microsoft Visual Studio\Installer\vswhere.exe'
if (-not (Test-Path $vswhere)) { throw 'vswhere.exe not found: install Visual Studio 2022 Build Tools' }
$vs = & $vswhere -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
if (-not $vs) { throw 'No Visual Studio installation with the C++ x64 tools found' }
$vcvars = Join-Path $vs 'VC\Auxiliary\Build\vcvars64.bat'
}

# 1. Patch files must match SHA256SUMS
foreach ($line in Get-Content -LiteralPath (Join-Path $Patches 'SHA256SUMS')) {
    $hash, $file = $line -split '\s+', 2
    if ((Get-FileHash -LiteralPath (Join-Path $Patches $file) -Algorithm SHA256).Hash.ToLower() -ne $hash) { throw "checksum mismatch: $file" }
}
Write-Host 'patch checksums OK'

# 2. Clone and check out the base revision
New-Item -ItemType Directory -Force -Path $WorkDir | Out-Null
$src = Join-Path $WorkDir 'llama.cpp'
# The shallow clone checks out the pinned tag in the new build directory.
Invoke-Git -c core.longpaths=true -c core.autocrlf=false -c advice.detachedHead=false clone --quiet --depth 1 --branch $BaseTag $Repo $src
Invoke-Git -C $src config core.longpaths true
Invoke-Git -C $src config core.autocrlf false
$head = (& git -C $src rev-parse HEAD).Trim()
if ($head -ne $BaseCommit) { throw "tag $BaseTag resolves to $head, expected $BaseCommit" }

# 3. Apply the patches and verify the resulting source tree
$files = Get-ChildItem -LiteralPath $Patches -Filter '*.patch' | Sort-Object Name | ForEach-Object { $_.FullName }
Invoke-Git -C $src -c user.name='XeDraft build' -c user.email='build@localhost' am --quiet --committer-date-is-author-date @files
$tree = (& git -C $src rev-parse 'HEAD^{tree}').Trim()
if ($tree -ne $ExpectedTree) { throw "patched tree $tree differs from the qualified tree $ExpectedTree" }
Write-Host "source tree OK ($tree)"
if ($SourceOnly) { Write-Host "patched source ready: $src"; return }

# 4. Configure and build (same options as the qualified build, except the prebuilt web UI download is off)
$build = Join-Path $WorkDir 'build'
$cfg = "cmake -S `"$src`" -B `"$build`" -G Ninja -DCMAKE_BUILD_TYPE=Release -DGGML_VULKAN=ON -DGGML_NATIVE=OFF -DGGML_CPU=OFF -DGGML_BACKEND_DL=ON -DLLAMA_BUILD_BORINGSSL=ON -DLLAMA_USE_PREBUILT_UI=OFF -DLLAMA_BUILD_UI=OFF"
$bld = "cmake --build `"$build`" --config Release --parallel $Jobs --target ggml-vulkan llama-server"
cmd.exe /d /c "call `"$vcvars`" >nul && $cfg && $bld"
if ($LASTEXITCODE -ne 0) { throw "build failed ($LASTEXITCODE)" }
foreach ($m in $Modules) { if (-not (Test-Path -LiteralPath (Join-Path $build "bin\$m"))) { throw "build output missing: $m" } }

# 5. Stage: official release + the 8 XeDraft modules
if (-not $ReleaseZip) {
    $ReleaseZip = Join-Path $WorkDir "llama-$BaseTag-bin-win-vulkan-x64.zip"
    Write-Host "downloading $ReleaseUrl"
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
    Invoke-WebRequest -UseBasicParsing -Uri $ReleaseUrl -OutFile $ReleaseZip
}
Assert-ReleaseArchive $ReleaseZip
$stage = Join-Path $WorkDir 'stage'
if (Test-Path -LiteralPath $stage) { throw "Stage path already exists: $stage. Use a new build directory." }
Expand-Archive -LiteralPath $ReleaseZip -DestinationPath $stage
if (-not (Test-Path -LiteralPath (Join-Path $stage 'llama-server.exe'))) { throw "unexpected release layout: no llama-server.exe at the top of $stage" }
foreach ($m in $Modules) { Copy-Item -Force -LiteralPath (Join-Path $build "bin\$m") (Join-Path $stage $m) }
Write-Host "ready: $(Join-Path $stage 'llama-server.exe')"
Write-Host 'Next: scripts\run-server.ps1 -Server <that path> (docs/INSTALL.md step 5). This build is not byte-identical to the qualified one; see docs/REPRODUCE.md.'
