<#
.SYNOPSIS
    Lanzador unificado para Windows — TaxiTech Solutions (TTX-247).
.DESCRIPTION
    Permite ejecutar cualquiera de las 4 fases, interfaces o la suite de tests
    con un unico comando en PowerShell 5.1+.
.EXAMPLE
    .\scripts\start.ps1 -Mode phase1
    .\scripts\start.ps1 -Mode phase4 -BindHost 0.0.0.0 -Port 8000
    .\scripts\start.ps1 -Mode test
#>
[CmdletBinding()]
param(
    [ValidateSet("phase1", "phase2", "phase3", "phase4", "cli", "gui", "api", "test")]
    [string]$Mode = "phase4",

    [string]$BindHost = "127.0.0.1",

    [int]$Port = 8000,

    [ValidateSet("", "memory", "file", "sql")]
    [string]$Storage = "",

    [switch]$NoAuth
)

$ErrorActionPreference = "Stop"

# Posicionarse en la raiz del repositorio
$RepoRoot = Resolve-Path (Join-Path $PSScriptRoot "..")
Push-Location $RepoRoot

try {
    # Priorizar el entorno virtual .venv si existe
    $VenvPython = Join-Path $RepoRoot ".venv\Scripts\python.exe"
    if (Test-Path $VenvPython) {
        $Python = $VenvPython
    } else {
        $Python = "python"
    }

    $env:PYTHONUTF8 = "1"
    $env:PYTHONPATH = Join-Path $RepoRoot "src"

    Write-Host "=== TaxiTech Solutions (TTX-247) — Modo: $Mode ===" -ForegroundColor Cyan

    switch ($Mode) {
        "test" {
            & $Python -m pytest -v
        }
        "phase1" {
            & $Python taximeter.py --phase 1
        }
        "phase2" {
            & $Python taximeter.py --phase 2
        }
        "phase3" {
            & $Python taximeter.py --phase 3
        }
        "phase4" {
            & $Python taximeter.py --phase 4 --host $BindHost --port $Port
        }
        "cli" {
            $ArgsList = @("taximeter.py", "cli")
            if ($Storage -ne "") { $ArgsList += @("--storage", $Storage) }
            if ($NoAuth) { $ArgsList += "--no-auth" }
            & $Python @ArgsList
        }
        "gui" {
            $ArgsList = @("taximeter.py", "gui")
            if ($Storage -ne "") { $ArgsList += @("--storage", $Storage) }
            if ($NoAuth) { $ArgsList += "--no-auth" }
            & $Python @ArgsList
        }
        "api" {
            $ArgsList = @("taximeter.py", "api", "--host", $BindHost, "--port", "$Port")
            if ($Storage -ne "") { $ArgsList += @("--storage", $Storage) }
            & $Python @ArgsList
        }
    }

    exit $LASTEXITCODE
}
finally {
    Pop-Location
}
