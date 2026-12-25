<#
.SYNOPSIS
Install Windows dependencies for cad-toolkit with winget and verify the toolchain.

.DESCRIPTION
Checks whether each external dependency is already installed (via winget or an
existing working command), installs missing packages with winget, safely adds
CADCraft/PdfCraft install directories to the user PATH, prints versions, points
uv's cache, Python install directory, and Python bytecode cache at repo-local
folders, and runs `uv sync --locked` in the repository root. Run from PowerShell
on Windows 11.

Python is not installed system-wide; uv keeps it in `.uv-python` inside the
repository, uv's package cache is kept in `.uv-cache`, and Python bytecode cache
is kept in `.pycache`.

.PARAMETER SkipUvSync
Skip the final uv-managed Python installation and `uv sync` step.

.PARAMETER Force
Reinstall/rerun winget for packages that already appear installed.
#>
[CmdletBinding()]
param(
    [switch]$SkipUvSync,
    [switch]$Force
)

$ErrorActionPreference = 'Stop'
$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$repoRoot = Split-Path -Parent $scriptDir

function Write-Step([string]$Message) {
    Write-Host "`n== $Message ==" -ForegroundColor Cyan
}

function Test-Command([string]$Name) {
    return [bool](Get-Command $Name -ErrorAction SilentlyContinue)
}

function Test-Executable {
    param(
        [string]$Name,
        [string[]]$Arguments = @()
    )
    if (-not (Test-Command $Name)) {
        return $false
    }
    $previous = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    try {
        $global:LASTEXITCODE = 1
        $null = & $Name @Arguments 2>&1
        $code = $LASTEXITCODE
    } finally {
        $ErrorActionPreference = $previous
    }
    return ($code -eq 0)
}

function Test-WingetInstalled([string]$Id) {
    $previous = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    try {
        $global:LASTEXITCODE = 1
        $listed = & winget list --id $Id --exact --source winget `
            --accept-source-agreements --disable-interactivity 2>&1 | Out-String
        $code = $LASTEXITCODE
    } finally {
        $ErrorActionPreference = $previous
    }
    return ($code -eq 0 -and $listed -match [regex]::Escape($Id))
}

function Invoke-Checked {
    param(
        [string]$FilePath,
        [string[]]$Arguments,
        [string]$FailureMessage
    )
    $previous = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    $code = 1
    try {
        if (Get-Command $FilePath -ErrorAction SilentlyContinue) {
            $global:LASTEXITCODE = 1
            & $FilePath @Arguments
            $code = $LASTEXITCODE
        }
    } finally {
        $ErrorActionPreference = $previous
    }
    if ($code -ne 0) {
        throw "$FailureMessage (exit $code)"
    }
}

function Get-UserPathRaw {
    $key = [Microsoft.Win32.Registry]::CurrentUser.OpenSubKey('Environment', $false)
    if ($null -eq $key) {
        return ''
    }
    try {
        $value = $key.GetValue('Path', '', [Microsoft.Win32.RegistryValueOptions]::DoNotExpandEnvironmentNames)
        if ($null -eq $value) {
            return ''
        }
        return [string]$value
    } finally {
        $key.Close()
    }
}

function Set-UserPathRaw([string]$Value) {
    $key = [Microsoft.Win32.Registry]::CurrentUser.OpenSubKey('Environment', $true)
    if ($null -eq $key) {
        $key = [Microsoft.Win32.Registry]::CurrentUser.CreateSubKey('Environment')
    }
    if ($null -eq $key) {
        throw 'Could not open the user Environment registry key.'
    }
    try {
        $kind = [Microsoft.Win32.RegistryValueKind]::ExpandString
        try {
            $existingKind = $key.GetValueKind('Path')
            if ($existingKind -eq [Microsoft.Win32.RegistryValueKind]::String -or
                $existingKind -eq [Microsoft.Win32.RegistryValueKind]::ExpandString) {
                $kind = $existingKind
            }
        } catch {
            $kind = [Microsoft.Win32.RegistryValueKind]::ExpandString
        }
        $key.SetValue('Path', $Value, $kind)
    } finally {
        $key.Close()
    }
}

function Update-ProcessPath {
    $machinePath = [Environment]::GetEnvironmentVariable('Path', 'Machine')
    $userPath = [Environment]::ExpandEnvironmentVariables((Get-UserPathRaw))
    $entries = @()
    $seen = @{}
    foreach ($block in @($machinePath, $userPath, $env:Path)) {
        if (-not $block) {
            continue
        }
        foreach ($entry in ($block -split ';')) {
            $trimmed = $entry.Trim()
            if (-not $trimmed) {
                continue
            }
            $key = $trimmed.Trim('"').TrimEnd('\')
            if (-not $key) {
                continue
            }
            if (-not $seen.ContainsKey($key)) {
                $seen[$key] = $true
                $entries += $trimmed
            }
        }
    }
    $env:Path = ($entries -join ';')
}

function Get-ArtCraftInstallDirs {
    $apps = @(
        @{ Name = 'CADCraft'; Command = 'cadcraft-cli'; RegName = 'CADCraft' },
        @{ Name = 'PdfCraft'; Command = 'pdfcraft-cli'; RegName = 'PdfCraft' }
    )
    $dirs = @()
    foreach ($app in $apps) {
        $candidates = @()
        $regName = $app.RegName
        foreach ($regPath in @(
            "HKCU:\Software\$regName",
            "HKLM:\Software\$regName",
            "HKLM:\Software\WOW6432Node\$regName"
        )) {
            if (-not (Test-Path $regPath)) {
                continue
            }
            $props = Get-ItemProperty -Path $regPath -ErrorAction SilentlyContinue
            if ($null -eq $props) {
                continue
            }
            foreach ($propName in @('InstallDir', 'InstallLocation', 'Path')) {
                if ($props.PSObject.Properties.Name -contains $propName) {
                    $value = [string]$props.$propName
                    if ($value) {
                        $candidates += $value
                    }
                }
            }
        }
        $candidates += (Join-Path $env:LOCALAPPDATA "Programs\ArtCraft\$($app.Name)")
        $candidates += (Join-Path $env:ProgramFiles "ArtCraft\$($app.Name)")
        if (${env:ProgramFiles(x86)}) {
            $candidates += (Join-Path ${env:ProgramFiles(x86)} "ArtCraft\$($app.Name)")
        }
        $command = Get-Command $app.Command -ErrorAction SilentlyContinue
        if ($command -and $command.Source) {
            $candidates += (Split-Path -Parent $command.Source)
        }
        foreach ($candidate in $candidates) {
            if (-not $candidate) {
                continue
            }
            $expanded = [Environment]::ExpandEnvironmentVariables(([string]$candidate).Trim().Trim('"'))
            if (Test-Path -LiteralPath $expanded -PathType Container) {
                $dirs += (Get-Item -LiteralPath $expanded).FullName
            }
        }
    }
    return @($dirs | Select-Object -Unique)
}

$packages = @(
    @{
        Id = 'Git.Git'; Name = 'Git'; Command = 'git'; Probe = @('--version')
        CustomArgs = '/COMPONENTS=gitlfs,assoc,assoc_sh,scalar /o:EditorOption=Notepad /o:DefaultBranchOption=main /o:CRLFOption=CRLFAlways'
    },
    @{ Id = 'Microsoft.PowerShell'; Name = 'PowerShell 7'; Command = 'pwsh';    Probe = @('--version') },
    @{ Id = 'ArtCraft.CadCraft';  Name = 'CADCraft';  Command = 'cadcraft-cli'; Probe = @('--version') },
    @{ Id = 'ArtCraft.PdfCraft';  Name = 'PdfCraft';  Command = 'pdfcraft-cli'; Probe = @('--version') },
    @{ Id = 'astral-sh.uv';       Name = 'uv';        Command = 'uv';           Probe = @('--version') },
    @{ Id = 'jqlang.jq';          Name = 'jq';        Command = 'jq';           Probe = @('--version') }
)

Write-Step 'Checking winget'
if (-not (Test-Command 'winget')) {
    throw 'winget was not found. Install/repair App Installer from Microsoft Store, then rerun this script.'
}
$principal = New-Object Security.Principal.WindowsPrincipal([Security.Principal.WindowsIdentity]::GetCurrent())
if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    Write-Warning 'Not running elevated. Package installs may prompt for administrator permission.'
}

foreach ($package in $packages) {
    Write-Step "Dependency: $($package.Name) ($($package.Id))"
    $installedByWinget = $false
    $availableOnPath = $false
    if (-not $Force) {
        $installedByWinget = Test-WingetInstalled $package.Id
        if (-not $installedByWinget) {
            $availableOnPath = Test-Executable $package.Command $package.Probe
        }
    }
    if ($installedByWinget -and -not $Force) {
        Write-Host "Already installed via winget: $($package.Id)" -ForegroundColor Green
        continue
    }
    if ($availableOnPath -and -not $Force) {
        Write-Host "Already available on PATH: $($package.Command) (skipping winget)" -ForegroundColor Green
        continue
    }
    $wingetArgs = @(
        'install', '--id', $package.Id, '--exact', '--source', 'winget', '--silent',
        '--accept-package-agreements', '--accept-source-agreements', '--disable-interactivity'
    )
    if ($package.ContainsKey('CustomArgs')) {
        $wingetArgs += @('--custom', $package.CustomArgs)
    }
    Invoke-Checked 'winget' $wingetArgs "winget install failed for $($package.Id)"
}

Write-Step 'Adding ArtCraft install directories to user PATH'
$artDirs = Get-ArtCraftInstallDirs
if ($artDirs.Count -eq 0) {
    Write-Warning 'No CADCraft/PdfCraft install directories were found automatically.'
}
$userPathRaw = Get-UserPathRaw
$parts = @()
if ($userPathRaw) {
    $parts = @($userPathRaw -split ';' | Where-Object { $_ })
}
$pathChanged = $false
foreach ($dir in $artDirs) {
    $expandedDir = [Environment]::ExpandEnvironmentVariables(([string]$dir).Trim().Trim('"')).TrimEnd('\')
    $exists = $false
    foreach ($part in $parts) {
        $expandedPart = [Environment]::ExpandEnvironmentVariables(([string]$part).Trim().Trim('"')).TrimEnd('\')
        if ($expandedPart -ieq $expandedDir) {
            $exists = $true
            break
        }
    }
    if (-not $exists) {
        $parts += $dir
        $pathChanged = $true
    }
}
if ($pathChanged) {
    Set-UserPathRaw ($parts -join ';')
}
Update-ProcessPath

Write-Step 'Tool versions'
$checks = @(
    @('git', '--version'),
    @('pwsh', '--version'),
    @('uv', '--version'),
    @('jq', '--version'),
    @('cadcraft-cli', '--version'),
    @('pdfcraft-cli', '--version')
)
foreach ($entry in $checks) {
    $name = $entry[0]
    if (-not (Test-Command $name)) {
        throw "Required command not found after installation: $name"
    }
    $previous = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    try {
        $global:LASTEXITCODE = 1
        $output = & $name $entry[1] 2>&1 | Out-String
        $code = $LASTEXITCODE
    } finally {
        $ErrorActionPreference = $previous
    }
    if ($code -ne 0) {
        throw "Required command failed: $name $($entry[1])"
    }
    Write-Host ("{0}: {1}" -f $name, $output.Trim())
}

if (-not $SkipUvSync) {
    Write-Step 'Configuring repo-local uv cache, Python directory, and bytecode cache'
    $uvCacheDir = Join-Path $repoRoot '.uv-cache'
    $uvPythonDir = Join-Path $repoRoot '.uv-python'
    $pyCacheDir = Join-Path $repoRoot '.pycache'
    New-Item -ItemType Directory -Force -Path $uvCacheDir | Out-Null
    New-Item -ItemType Directory -Force -Path $uvPythonDir | Out-Null
    New-Item -ItemType Directory -Force -Path $pyCacheDir | Out-Null
    [Environment]::SetEnvironmentVariable('UV_CACHE_DIR', $uvCacheDir, 'User')
    [Environment]::SetEnvironmentVariable('UV_PYTHON_INSTALL_DIR', $uvPythonDir, 'User')
    [Environment]::SetEnvironmentVariable('PYTHONPYCACHEPREFIX', $pyCacheDir, 'User')
    $env:UV_CACHE_DIR = $uvCacheDir
    $env:UV_PYTHON_INSTALL_DIR = $uvPythonDir
    $env:PYTHONPYCACHEPREFIX = $pyCacheDir
    Write-Host "UV_CACHE_DIR: $uvCacheDir"
    Write-Host "UV_PYTHON_INSTALL_DIR: $uvPythonDir"
    Write-Host "PYTHONPYCACHEPREFIX: $pyCacheDir"

    Write-Step 'Installing uv-managed Python'
    $pythonVersion = '3.15'
    $versionFile = Join-Path $repoRoot '.python-version'
    if (Test-Path -LiteralPath $versionFile) {
        $pinned = (Get-Content -LiteralPath $versionFile -Raw).Trim()
        if ($pinned) {
            $pythonVersion = $pinned
        }
    }
    Push-Location $repoRoot
    try {
        Invoke-Checked 'uv' @('python', 'install', '--no-bin', '--no-registry', $pythonVersion) 'uv python install failed'
        Invoke-Checked 'uv' @('sync', '--locked', '--managed-python') 'uv sync failed'
        Invoke-Checked 'uv' @('run', '--managed-python', 'python', '--version') 'uv run python --version failed'
        Invoke-Checked 'uv' @('run', '--managed-python', 'python', 'scripts/img_inspect.py', '--help') 'img_inspect.py --help failed'
    } finally {
        Pop-Location
    }
}

Write-Step 'Done'
Write-Host 'Windows dependencies are ready. Use PowerShell 7 (pwsh) for development; open a new pwsh window after the first run to pick up PATH changes.' -ForegroundColor Green
