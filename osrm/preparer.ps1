# Télécharge la carte de Tunisie, prépare les deux graphes et démarre les serveurs OSRM.
# Usage : powershell -ExecutionPolicy Bypass -File osrm\preparer.ps1 [-Actualiser]
param([switch]$Actualiser)
$ErrorActionPreference = 'Stop'
$image = 'ghcr.io/project-osrm/osrm-backend:v5.27.1'
$carte = Join-Path $PSScriptRoot 'data\tunisia.osm.pbf'

docker info --format '{{.ServerVersion}}' | Out-Null
if ($LASTEXITCODE -ne 0) { throw 'Docker ne repond pas. Lancez Docker Desktop.' }

New-Item -ItemType Directory -Force (Split-Path $carte) | Out-Null
if ($Actualiser -or -not (Test-Path $carte)) {
    Write-Host 'Telechargement de la carte de Tunisie...'
    curl.exe -fL -o "$carte.tmp" https://download.geofabrik.de/africa/tunisia-latest.osm.pbf
    if ($LASTEXITCODE -ne 0) { throw 'Telechargement impossible.' }
    Move-Item -Force "$carte.tmp" $carte
}

# L'un apres l'autre, pour limiter la memoire utilisee.
foreach ($profil in 'rapide', 'court') {
    $dossier = Join-Path $PSScriptRoot "data\$profil"
    $temoin = Join-Path $dossier 'pret.txt'
    if (-not $Actualiser -and (Test-Path $temoin)) { Write-Host "$profil : deja pret"; continue }
    New-Item -ItemType Directory -Force $dossier | Out-Null
    Copy-Item -Force $carte $dossier
    $etapes = @(
        @('osrm-extract', '--threads', '6', '-p', "/profils/$profil.lua", '/data/tunisia.osm.pbf'),
        @('osrm-partition', '/data/tunisia.osrm'),
        @('osrm-customize', '/data/tunisia.osrm')
    )
    foreach ($etape in $etapes) {
        Write-Host "$profil : $($etape[0])"
        docker run --rm -v "${dossier}:/data" -v "${PSScriptRoot}:/profils:ro" $image @etape | Out-Null
        if ($LASTEXITCODE -ne 0) { throw "Echec de $($etape[0]) pour $profil" }
    }
    Remove-Item (Join-Path $dossier 'tunisia.osm.pbf')
    Set-Content $temoin (Get-Date -Format s)
}

docker compose -f (Join-Path $PSScriptRoot 'docker-compose.yml') up -d --force-recreate
if ($LASTEXITCODE -ne 0) { throw 'Demarrage des serveurs impossible.' }
Write-Host 'OSRM : http://127.0.0.1:5001 (rapide) et http://127.0.0.1:5002 (court)'
