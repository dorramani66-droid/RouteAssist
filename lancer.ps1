# Vérifie Docker et Ollama, démarre OSRM si besoin, puis ouvre RouteAssist.
# Lancé par lancer.bat. Enregistrer en UTF-8 avec BOM, sinon PowerShell 5 abîme les accents.
Set-Location -LiteralPath $PSScriptRoot
$python = '.venv\Scripts\python.exe'
$compose = 'osrm\docker-compose.yml'

function Stop-Lancement($probleme, $solution) {
    Write-Host "`nPROBLÈME : $probleme" -ForegroundColor Red
    Write-Host "SOLUTION : $solution`n" -ForegroundColor Yellow
    exit 1
}

function Test-Osrm {
    foreach ($url in $osrmRapide, $osrmCourt) {
        try { Invoke-RestMethod "$url/nearest/v1/driving/10.64,35.83" -TimeoutSec 5 | Out-Null }
        catch { return $false }
    }
    return $true
}

Write-Host '[1/4] Installation...'
if (-not (Test-Path $python)) {
    Stop-Lancement "L'environnement Python est absent." 'Suivez la partie Installation du README.'
}
# Mêmes réglages que l'application, fichier .env compris.
$reglages = & $python -c "import streamlit; from routeassist import config as c; print(c.OLLAMA_URL, c.OLLAMA_MODELE, c.OSRM_RAPIDE_URL, c.OSRM_COURT_URL)" 2>$null
if ($LASTEXITCODE -ne 0) {
    Stop-Lancement 'Les dépendances Python sont incomplètes.' 'Lancez : .venv\Scripts\python -m pip install -r requirements.txt'
}
$ollama, $modele, $osrmRapide, $osrmCourt = $reglages -split ' '

Write-Host '[2/4] Docker...'
if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
    Stop-Lancement "Docker n'est pas installé." 'Installez Docker Desktop, puis suivez la partie Installation du README.'
}
docker info 2>$null | Out-Null
if ($LASTEXITCODE -ne 0) {
    Stop-Lancement 'Docker ne répond pas.' 'Ouvrez Docker Desktop, attendez la fin du démarrage, puis relancez lancer.bat.'
}

Write-Host '[3/4] Ollama...'
try { $modeles = (Invoke-RestMethod "$ollama/api/tags" -TimeoutSec 5).models.name }
catch { Stop-Lancement 'Ollama ne répond pas.' "Ouvrez l'application Ollama, puis relancez lancer.bat." }
if ($modeles -notcontains $modele -and $modeles -notcontains "${modele}:latest") {
    Stop-Lancement "Le modèle $modele n'est pas installé dans Ollama." "Lancez : ollama pull $modele"
}

Write-Host "[4/4] Serveurs d'itinéraires OSRM..."
if (-not (Test-Osrm)) {
    if (-not ((Test-Path 'osrm\data\rapide\pret.txt') -and (Test-Path 'osrm\data\court\pret.txt'))) {
        Stop-Lancement "La carte de Tunisie n'est pas encore préparée." 'Lancez : powershell -ExecutionPolicy Bypass -File osrm\preparer.ps1'
    }
    Write-Host '      Démarrage en cours...'
    docker compose -f $compose up -d
    if ($LASTEXITCODE -ne 0) {
        Stop-Lancement "Les serveurs OSRM n'ont pas pu démarrer." 'Lisez le message de Docker ci-dessus. Les ports 5001 et 5002 doivent être libres.'
    }
    $limite = (Get-Date).AddSeconds(40)
    while (-not (Test-Osrm)) {
        if ((Get-Date) -gt $limite) {
            Stop-Lancement 'Les serveurs OSRM ont démarré mais ne répondent pas.' "Consultez : docker compose -f $compose logs"
        }
        Start-Sleep -Seconds 1
    }
}

Write-Host "`nTout est prêt. L'application s'ouvre dans le navigateur." -ForegroundColor Green
Write-Host "Gardez cette fenêtre ouverte. Pour arrêter : Ctrl+C.`n"
& $python -m streamlit run app.py --server.showEmailPrompt false
if ($LASTEXITCODE -ne 0) {
    Stop-Lancement "L'application s'est arrêtée à cause d'une erreur." 'Le détail est affiché ci-dessus.'
}
