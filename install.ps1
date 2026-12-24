param([switch]$EnginesOnly)
$ErrorActionPreference='Stop'
Set-Location -LiteralPath $PSScriptRoot
$tools=Join-Path $PSScriptRoot '.tools'
$bin=Join-Path $tools 'bin'
New-Item -ItemType Directory -Force -Path $bin | Out-Null
$env:Path="$tools\node;$bin;$tools\node_modules\deno;$env:Path"
$env:PYTHONUTF8='1'
$env:UV_PYTHON_INSTALL_DIR=Join-Path $tools 'python'
$env:UV_NO_MODIFY_PATH='1'
function Invoke-Checked([string]$Program,[string[]]$Arguments) {
    & $Program @Arguments
    if($LASTEXITCODE -ne 0){ throw "$Program failed with exit code $LASTEXITCODE" }
}
function Get-Checksum([string]$File) {
    $stream=[IO.File]::OpenRead($File)
    $digest=[Security.Cryptography.SHA256]::Create()
    try {return [BitConverter]::ToString($digest.ComputeHash($stream)).Replace('-','')}
    finally {$stream.Dispose(); $digest.Dispose()}
}
function Get-Archive([string]$Address,[string]$Hashes,[string]$Name,[string]$Folder) {
    $zip=Join-Path $tools $Name
    $sum=(& curl.exe -fsSL --retry 3 $Hashes | Where-Object { $_ -match [regex]::Escape($Name) -or $_ -match '^[0-9a-f]{64}\s*$' } | Select-Object -First 1)
    if(!$sum){throw "Could not read checksums for $Name"}
    $hash=$sum.Trim().Split(' ')[0]
    if(!(Test-Path -LiteralPath $zip) -or (Get-Checksum $zip) -ne $hash){
        Invoke-Checked 'curl.exe' @('-fL','--retry','3','-o',$zip,$Address)
    }
    if((Get-Checksum $zip) -ne $hash){throw "Checksum mismatch for $Name"}
    New-Item -ItemType Directory -Path $Folder -Force | Out-Null
    Invoke-Checked 'tar.exe' @('-xf',$zip,'-C',$Folder)
    Remove-Item -LiteralPath $zip
}
if(!(Test-Path "$bin\uv.exe")){
    $base='https://github.com/astral-sh/uv/releases/latest/download'
    $name='uv-x86_64-pc-windows-msvc.zip'
    Get-Archive "$base/$name" "$base/$name.sha256" $name $bin
}
if(!(Test-Path "$tools\node\node.exe")){
    $base='https://nodejs.org/dist/latest-v24.x'
    $line=(& curl.exe -fsSL --retry 3 "$base/SHASUMS256.txt" | Where-Object {$_ -match 'win-x64.zip$'} | Select-Object -First 1)
    $name=($line -split '\s+')[-1]
    if($name -notmatch '^node-v24\.\d+\.\d+-win-x64\.zip$'){throw 'Node 24 download unavailable'}
    Get-Archive "$base/$name" "$base/SHASUMS256.txt" $name $tools
    Rename-Item -LiteralPath (Join-Path $tools ([IO.Path]::GetFileNameWithoutExtension($name))) -NewName 'node'
}
$uv="$bin\uv.exe"
$python="$PSScriptRoot\.venv\Scripts\python.exe"
$npm="$tools\node\npm.cmd"
if(!$EnginesOnly) {
    if(!(Test-Path -LiteralPath $python)){
        Invoke-Checked $uv @('venv','--python','3.12','--managed-python','--seed')
    }
    Invoke-Checked $uv @('pip','install','--python',$python,'-r','requirements.txt')
    Invoke-Checked $python @('-m','playwright','install','chromium')
    Invoke-Checked $npm @('ci','--include=dev','--no-fund')
    Invoke-Checked $npm @('run','build')
} else {
    Invoke-Checked $uv @('pip','install','--python',$python,'-U','yt-dlp[default]','gallery-dl')
}
Invoke-Checked $npm @('install','--prefix',$tools,'--no-fund','deno@latest')
if($EnginesOnly -or !(Test-Path "$bin\ffprobe.exe") -or !(Test-Path "$bin\ffmpeg.exe")){
    $base='https://www.gyan.dev/ffmpeg/builds'
    $name='ffmpeg-release-essentials.zip'
    $stage=Join-Path $tools ('stage-'+[guid]::NewGuid().ToString('N'))
    try {
        $release=(& curl.exe -fsSL --retry 3 "$base/release-version").Trim()
        if($release -notmatch '^[0-9.]+$'){throw 'Could not verify FFmpeg version'}
        Get-Archive "https://github.com/GyanD/codexffmpeg/releases/download/$release/ffmpeg-$release-essentials_build.zip" "$base/$name.sha256" $name $stage
    } catch {
        Get-Archive "$base/$name" "$base/$name.sha256" $name $stage
    }
    foreach($tool in 'ffmpeg.exe','ffprobe.exe'){
        $exe=Get-ChildItem -LiteralPath $stage -Filter $tool -Recurse | Select-Object -First 1
        Copy-Item -LiteralPath $exe.FullName -Destination $bin -Force
    }
    if((Resolve-Path -LiteralPath $stage).Path.StartsWith("$tools\stage-")) {Remove-Item -LiteralPath $stage -Force -Recurse}
}
Invoke-Checked "$tools\node_modules\deno\deno.exe" @('--version')
Invoke-Checked $python @('-c','from backend.main import health; h=health(); print(h); assert all(h.values())')
