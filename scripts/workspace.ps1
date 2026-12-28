# Local review only. Run in a separate PowerShell process under the same Windows account each time.
$ErrorActionPreference = 'Stop'
Set-Location (Split-Path -Parent $PSScriptRoot)
if ($env:OS -ne 'Windows_NT') { throw 'This launcher uses Windows user-bound encryption.' }
$store = Join-Path $env:LOCALAPPDATA 'Nirantar'
[IO.Directory]::CreateDirectory($store) | Out-Null
$file = Join-Path $store 'workspace-review-v1.xml'
$names = 'DATA_KEYS','API_KEY_PEPPER','APPROVAL_SIGNING_KEY','PLATFORM_ADMIN_KEY'
if (!(Test-Path -LiteralPath $file)) {
    $existing = docker exec nirantar-postgres-1 psql -U nirantar_owner -d postgres -Atc "SELECT 1 FROM pg_database WHERE datname='nirantar_workspace_review'"
    if ($LASTEXITCODE -or $existing) { throw 'Check local Postgres and restore the original protected workspace keys before continuing.' }
    $protected = @{}
    $rng = [Security.Cryptography.RandomNumberGenerator]::Create()
    foreach ($name in $names) {
        $bytes = New-Object byte[] 32
        $rng.GetBytes($bytes)
        $value = [Convert]::ToBase64String($bytes)
        if ($name -eq 'DATA_KEYS') { $value = 'review:' + $value }
        $protected[$name] = ConvertTo-SecureString -String $value -AsPlainText -Force
    }
    $rng.Dispose()
    $protected | Export-Clixml -LiteralPath $file -NoClobber
}
$keys = Import-Clixml -LiteralPath $file
try {
    foreach ($name in $names) {
        $credential = New-Object System.Management.Automation.PSCredential('workspace', $keys[$name])
        [Environment]::SetEnvironmentVariable($name,$credential.GetNetworkCredential().Password,'Process')
    }
    & .venv/Scripts/python.exe scripts/workspace_local.py
    if ($LASTEXITCODE) { throw 'Local API failed.' }
} finally {
    foreach ($name in $names) { [Environment]::SetEnvironmentVariable($name,$null,'Process') }
}
