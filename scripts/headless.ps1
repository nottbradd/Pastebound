# Windows, PowerShell 7. No desktop app, system settings, real profiles or clipboard operations.
param(
    [string]$DotNet = 'dotnet',
    [string]$Python = 'python',
    [switch]$Compare,
    [switch]$Performance
)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$work = Join-Path $root '.work/engineering'
$project = Join-Path $root 'tests/headless/Lab.csproj'
$previousSdk = $env:DOTNET_ROOT
$previousOutput = $env:PASTEBOUND_LAB_EVIDENCE
$previousPython = $env:PYTHONIOENCODING
$env:DOTNET_ROOT = Split-Path -Parent (Get-Command $DotNet -CommandType Application).Source
$env:PASTEBOUND_LAB_EVIDENCE = Join-Path $work ('run-' + [Guid]::NewGuid().ToString('N'))
$env:PYTHONIOENCODING = 'utf-8'
Write-Output ("Evidence in " + $env:PASTEBOUND_LAB_EVIDENCE)

function Build-PasteboundLab([string]$Variant) {
    $parameters = @('build', $project, '-c', 'Release', '-t:Rebuild', '--nologo', '-o', (Join-Path $work ('lab-' + $Variant)))
    if ($Variant -eq 'before') {
        $parameters += @('-p:Baseline=true', ('-p:ProductSource=' + (Join-Path $work 'before')))
    }
    & $DotNet @parameters
    if ($LASTEXITCODE -ne 0) { throw "Failed to build $Variant lab." }
}

function Invoke-PasteboundTest([string]$Name, [string[]]$Parameters) {
    & $Python -u (Join-Path $root "tests/headless/$Name.py") @Parameters
    if ($LASTEXITCODE -ne 0) { throw "Failed $Name $Parameters" }
}

function Compare-PasteboundSnapshot {
    $archive = Join-Path $root 'dist/Pastebound-M1.5-source-before.zip'
    if ((Get-FileHash -LiteralPath $archive -Algorithm SHA256).Hash -ne '29e22c71cb5f53548992769cd3db35bb887be6a82d1fcc6bdeb58d4516445514') {
        throw 'The reference source ZIP does not match this benchmark.'
    }
    $snapshot = Join-Path $work 'before'
    if (!(Test-Path -LiteralPath $snapshot)) {
        Expand-Archive -LiteralPath $archive -DestinationPath $snapshot
    }
    & $Python -c 'import sys,zipfile,pathlib; z=zipfile.ZipFile(sys.argv[1]); sys.exit(0 if all(z.read(n)==(pathlib.Path(sys.argv[2])/n).read_bytes() for n in z.namelist()) else 1)' $archive $snapshot
    if ($LASTEXITCODE -ne 0) { throw 'Extracted baseline differs from the verified snapshot.' }
}

try {
    if ($Compare -or $Performance) {
        Compare-PasteboundSnapshot
        Build-PasteboundLab before
    }
    Build-PasteboundLab after
    Invoke-PasteboundTest regression @('after')
    Invoke-PasteboundTest sender @('after')
    Invoke-PasteboundTest checks @('quick','after')
    Invoke-PasteboundTest stress
    Invoke-PasteboundTest recovery
    if ($Compare -or $Performance) {
        Invoke-PasteboundTest migration
        # These three controls intentionally fail on the pre-fix snapshot.
        foreach ($control in @('regression','sender','checks')) {
            [string[]]$parameters = if ($control -eq 'checks') { @('quick','before') } else { @('before') }
            & $Python -u (Join-Path $root "tests/headless/$control.py") @parameters
            if ($LASTEXITCODE -ne 1) { throw "Unexpected baseline result for $control" }
        }
        Invoke-PasteboundTest verify_controls
    }
    if ($Performance) {
        foreach ($side in @('before','after')) {
            Invoke-PasteboundTest checks @('warm',$side)
            Invoke-PasteboundTest checks @('soak',$side)
        }
        Invoke-PasteboundTest bench @('before:4','after:4','after:5','before:5','before:6','after:6')
        Invoke-PasteboundTest summarize
    }
} finally {
    $env:DOTNET_ROOT = $previousSdk
    $env:PASTEBOUND_LAB_EVIDENCE = $previousOutput
    $env:PYTHONIOENCODING = $previousPython
}
