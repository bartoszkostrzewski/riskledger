# Kopia zapasowa baz (aplikacja i Keycloak) do katalogu backups\ w formacie pg_dump -Fc.
# Użycie (PowerShell, katalog główny repo):
#   .\scripts\backup-db.ps1                                   # środowisko deweloperskie (docker-compose.yml)
#   .\scripts\backup-db.ps1 -ComposeFile docker-compose.prod.yml
# Plik zrzutu jest kopiowany z kontenera (docker compose cp) – przekierowanie strumienia w PowerShell 5.1 psuje dane binarne.
param(
    [string]$ComposeFile = "docker-compose.yml",
    [string]$OutDir = "backups"
)
$ErrorActionPreference = "Stop"

$stamp = Get-Date -Format "yyyyMMdd-HHmmss"
New-Item -ItemType Directory -Force $OutDir | Out-Null

# Nazwy baz i użytkownik z kontenera (zmienne POSTGRES_* ustawione przez compose).
$user = (docker compose -f $ComposeFile exec -T db printenv POSTGRES_USER).Trim()
$app = (docker compose -f $ComposeFile exec -T db printenv POSTGRES_DB).Trim()
$databases = @($app)
$hasKeycloak = docker compose -f $ComposeFile exec -T db psql -U $user -d $app -tAc "SELECT 1 FROM pg_database WHERE datname = 'keycloak'"
if ("$hasKeycloak".Trim() -eq "1") { $databases += "keycloak" }

foreach ($name in $databases) {
    $inside = "/tmp/$name-$stamp.dump"
    $target = Join-Path $OutDir "$name-$stamp.dump"
    docker compose -f $ComposeFile exec -T db pg_dump -U $user -d $name -Fc -f $inside
    if ($LASTEXITCODE -ne 0) { throw "pg_dump $name nie powiódł się" }
    docker compose -f $ComposeFile cp "db:$inside" $target
    if ($LASTEXITCODE -ne 0) { throw "kopiowanie $name nie powiodło się" }
    docker compose -f $ComposeFile exec -T db rm -f $inside
    Write-Output "OK: $target"
}
