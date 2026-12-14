$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
Push-Location $root
try {
    $commands = @(
        @('uv', 'run', '--locked', 'ruff', 'check', 'services', 'tests', 'load-testing', 'scripts'),
        @('uv', 'run', '--locked', 'mypy', '--platform', 'linux', 'services/worker/elasticocr_worker', 'services/controller/elasticocr_controller'),
        @('uv', 'run', '--locked', 'pytest', '-q'),
        @('uv', 'run', '--locked', 'pre-commit', 'run', '--all-files')
    )
    foreach ($argsForCommand in $commands) {
        & $argsForCommand[0] $argsForCommand[1..($argsForCommand.Length - 1)]
        if ($LASTEXITCODE -ne 0) { throw "Verification failed ($LASTEXITCODE): $($argsForCommand -join ' ')" }
    }
} finally {
    Pop-Location
}
