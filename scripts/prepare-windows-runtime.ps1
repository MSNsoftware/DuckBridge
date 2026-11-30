param([string]$BuildPython = "python")

$ErrorActionPreference = "Stop"
Set-StrictMode -Version Latest
if ($env:OS -ne "Windows_NT" -or -not [Environment]::Is64BitOperatingSystem) {
    throw "The packaged runtime must be prepared on Windows x64."
}

$projectRoot = Split-Path $PSScriptRoot -Parent
$serverRoot = Join-Path $projectRoot "server"
$runtimeRoot = Join-Path $serverRoot "runtime"
$pythonRoot = Join-Path $runtimeRoot "python"
$nodeRoot = Join-Path $runtimeRoot "node"
$cacheRoot = Join-Path $projectRoot ".runtime-cache"
$pythonVersion = "3.13.17"
$nodeVersion = "24.22.3"

function Get-VerifiedArchive([string]$Url, [string]$Name, [string]$Sha256) {
    $archive = Join-Path $cacheRoot $Name
    if (-not (Test-Path -LiteralPath $archive)) {
        Write-Host "Downloading $Name"
        Invoke-WebRequest -Uri $Url -OutFile "$archive.download" -UseBasicParsing -TimeoutSec 300
        Move-Item -LiteralPath "$archive.download" -Destination $archive -Force
    }
    $stream = [System.IO.File]::OpenRead($archive)
    $sha256Provider = [System.Security.Cryptography.SHA256]::Create()
    try {
        $actualHash = ([BitConverter]::ToString($sha256Provider.ComputeHash($stream))).Replace("-", "").ToLowerInvariant()
    } finally {
        $stream.Dispose()
        $sha256Provider.Dispose()
    }
    if ($actualHash -ne $Sha256) {
        throw "Checksum mismatch for $archive. Remove this cached archive and retry."
    }
    return $archive
}

New-Item -ItemType Directory -Force -Path $cacheRoot, $runtimeRoot, $nodeRoot | Out-Null
Add-Type -AssemblyName System.IO.Compression.FileSystem
$pythonArchive = Get-VerifiedArchive `
    "https://www.python.org/ftp/python/$pythonVersion/python-$pythonVersion-embed-amd64.zip" `
    "python-$pythonVersion-embed-amd64.zip" `
    "9e35319bffedab8b36ad44d8f377cb4f1733bcec257a0b6d04d94f01486ddb38"
$nodeArchive = Get-VerifiedArchive `
    "https://nodejs.org/dist/v$nodeVersion/node-v$nodeVersion-win-x64.zip" `
    "node-v$nodeVersion-win-x64.zip" `
    "e612af99f626ab415ea225af6bce5c971feb448cb5cae250bb1c3fa50c5f7d9f"

# Only generated directories are replaced. Never use the system Python's packages at runtime.
if (Test-Path -LiteralPath $pythonRoot) { Remove-Item -LiteralPath $pythonRoot -Recurse -Force }
$null = New-Item -ItemType Directory -Force -Path $pythonRoot
[System.IO.Compression.ZipFile]::ExtractToDirectory($pythonArchive, $pythonRoot)
$nodeExtract = Join-Path $cacheRoot "node-v$nodeVersion-win-x64"
if (-not (Test-Path -LiteralPath (Join-Path $nodeExtract "node.exe"))) {
    if (Test-Path -LiteralPath $nodeExtract) { Remove-Item -LiteralPath $nodeExtract -Recurse -Force }
    [System.IO.Compression.ZipFile]::ExtractToDirectory($nodeArchive, $cacheRoot)
}
Copy-Item -LiteralPath (Join-Path $nodeExtract "node.exe") -Destination $nodeRoot -Force
Copy-Item -LiteralPath (Join-Path $nodeExtract "LICENSE") -Destination $nodeRoot -Force

# The embedded distribution intentionally has no pip. A build-time Python installs
# Windows CPython 3.13 wheels; this never modifies the developer's site-packages.
Write-Host "Vendoring Python packages"
& $BuildPython -m pip install --disable-pip-version-check --ignore-installed --no-compile --only-binary=:all: `
    --platform win_amd64 --python-version 3.13 --implementation cp --abi cp313 `
    --index-url https://pypi.org/simple `
    --target (Join-Path $pythonRoot "Lib\site-packages") -r (Join-Path $serverRoot "requirements.txt")
if ($LASTEXITCODE -ne 0) { throw "Could not vendor the Python requirements." }
# Keep this relocatable: uvicorn receives --app-dir at launch. Never bake build-machine paths into ._pth.
@("python313.zip", ".", "Lib/site-packages", "import site") |
    Set-Content -LiteralPath (Join-Path $pythonRoot "python313._pth") -Encoding ascii

Write-Host "Vendoring jsdom from package-lock.json"
& npm.cmd --prefix $serverRoot ci --omit=dev --no-audit --no-fund
if ($LASTEXITCODE -ne 0) { throw "Could not vendor the Node.js requirements." }

Write-Host "Checking isolated Python and Node runtimes"
& (Join-Path $pythonRoot "python.exe") -B -c "import sys; sys.path.insert(0, sys.argv[1]); import uvicorn, fastapi, requests, dotenv, pydantic, socks, main; print('Bundled Python imports OK')" $serverRoot
if ($LASTEXITCODE -ne 0) { throw "Bundled Python dependency validation failed." }
Push-Location $serverRoot
try {
    & (Join-Path $nodeRoot "node.exe") -e "const {JSDOM}=require('jsdom'); const d=new JSDOM('<p>ok</p>'); if(d.window.document.querySelector('p').textContent!=='ok')process.exit(1); d.window.close(); console.log('Bundled Node '+process.version+' and jsdom OK')"
    if ($LASTEXITCODE -ne 0) { throw "Bundled Node.js dependency validation failed." }
} finally {
    Pop-Location
}
Write-Host "Windows x64 runtimes are ready."
