param(
    [ValidateSet('Fresh','Existing')] [string] $Mode = 'Fresh',
    [ValidateSet('server','desktop')] [string] $Profile = 'desktop'
)
$ErrorActionPreference = 'Stop'
Set-Location (Join-Path $PSScriptRoot '..')
function Invoke-Docker {
    & docker @args
    if ($LASTEXITCODE -ne 0) { throw 'La commande Docker a échoué.' }
}
$engineInfo = Invoke-Docker info --format '{{.OSType}}/{{.Architecture}}'
if ($engineInfo -notmatch '^linux/(x86_64|amd64|arm64|aarch64)$') {
    throw 'Activez les conteneurs Linux sur AMD64 ou ARM64.'
}
Invoke-Docker compose version
$drive = Get-Item .
if ($null -ne $drive.PSDrive.Free -and $drive.PSDrive.Free -lt 4GB) {
    throw 'Espace insuffisant dans le checkout. Vérifiez aussi l’espace Docker Desktop.'
}
New-Item -ItemType Directory -Force private/imports | Out-Null
if ($Mode -eq 'Fresh' -and -not (Test-Path private/fresh-instance)) {
    $networks = Invoke-Docker network ls --format '{{.Name}}'
    $volumes = Invoke-Docker volume ls --format '{{.Name}}'
    $containers = Invoke-Docker ps -a --format '{{.Names}}'
    if ($networks -contains 'meridian_net' -or
        $volumes -contains 'meridian_postgres_data' -or $volumes -contains 'meridian_n8n_data' -or
        $containers -contains 'meridian-db' -or $containers -contains 'meridian-n8n') {
        throw 'Installation existante détectée. Consultez docs/MIGRATION.md.'
    }
    New-Item -ItemType File -Force private/fresh-instance | Out-Null
}
$image = 'python:3.12.12-slim-bookworm@sha256:593bd06efe90efa80dc4eee3948be7c0fde4134606dd40d8dd8dbcade98e669c'
Invoke-Docker run --rm --mount "type=bind,source=$($PWD.Path),target=/checkout" $image python /checkout/engine/bootstrap.py --profile $Profile
if ($Mode -eq 'Fresh') { Invoke-Docker compose -f compose.yaml up -d --wait }
Invoke-Docker compose -f compose.engine.yaml build engine web
try {
    $env:PG_ADMIN_PASSWORD = Invoke-Docker exec meridian-db printenv POSTGRES_PASSWORD
    $env:PGUSER = Invoke-Docker exec meridian-db printenv POSTGRES_USER
    $migration = 'export ENGINE_DB_PASSWORD="$PGPASSWORD"; export PGPASSWORD="$PG_ADMIN_PASSWORD"; unset PG_ADMIN_PASSWORD; exec python -m engine.migrate'
    Invoke-Docker compose -f compose.engine.yaml run --rm --no-deps -T -e PGUSER -e PG_ADMIN_PASSWORD engine sh -ec $migration
} finally {
    Remove-Item Env:PG_ADMIN_PASSWORD,Env:PGUSER -ErrorAction SilentlyContinue
}
Invoke-Docker compose -f compose.engine.yaml up -d --wait engine web
Invoke-Docker compose -f compose.engine.yaml port web 8000
Write-Output 'Pour afficher le code local : docker compose -f compose.engine.yaml exec engine printenv WEB_SETUP_CODE'
