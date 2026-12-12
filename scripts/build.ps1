param([string]$DotNet = 'dotnet')
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$out = Join-Path $root 'dist/Pastebound-M1.5.1-rc1-win-x64'
$project = Join-Path $root 'src/Pastebound/Pastebound.csproj'
if ($DotNet -eq 'dotnet' -and !(Get-Command dotnet -ErrorAction SilentlyContinue)) {
    $localSdk = Join-Path $env:LOCALAPPDATA 'PasteboundDev/dotnet/dotnet.exe'
    if (Test-Path -LiteralPath $localSdk -PathType Leaf) { $DotNet = $localSdk }
}
& $DotNet publish $project -c Release -r win-x64 --self-contained true -p:PublishSingleFile=true -p:IncludeNativeLibrariesForSelfExtract=true -p:EnableCompressionInSingleFile=true -p:DebugType=None -o $out --nologo
if ($LASTEXITCODE -ne 0) { throw 'Windows publish failed.' }
$zip = Join-Path $root 'dist/Pastebound-M1.5.1-rc1-win-x64.zip'
$exe = Join-Path $out 'Pastebound.exe'
$packageReadme = Join-Path $out 'README.md'
Copy-Item -LiteralPath (Join-Path $root 'docs/engineering/candidate-start.md') -Destination $packageReadme -Force
$files = @($exe, $packageReadme, (Join-Path $root 'docs/iPhone.md'), (Join-Path $root 'docs/native-shortcuts.md'), (Join-Path $root 'THIRD-PARTY-NOTICES.txt'))
Compress-Archive -LiteralPath $files -DestinationPath $zip -Force
$hashes = Get-FileHash -Algorithm SHA256 -LiteralPath $exe,$zip
$hashes | ForEach-Object { $_.Hash.ToLowerInvariant() + '  ' + [IO.Path]::GetFileName($_.Path) } |
    Set-Content -Encoding ascii -LiteralPath (Join-Path $root 'dist/M1.5.1-rc1-SHA256SUMS.txt')
$hashes | Format-List Path,Hash
