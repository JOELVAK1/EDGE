@echo off
title Lancement Automatique Edge Node et Dashboard
setlocal enabledelayedexpansion

:: 0. Se placer automatiquement dans le dossier du script/exe
cd /d "%~dp0"

echo ========================================================
echo   DEMARRAGE DE LA PLATEFORME EDGE NODE ET DASHBOARD
echo ========================================================
echo.

echo 1. Verification de l'etat de Docker Desktop...
echo ----------------------------------------------

:: Verifie si Docker Desktop est lance
docker info >nul 2>&1
if %errorlevel% neq 0 (
    echo [INFO] Docker Desktop n'est pas demarre. Lancement en cours...
    
    if exist "C:\Program Files\Docker\Docker\Docker Desktop.exe" (
        start "" "C:\Program Files\Docker\Docker\Docker Desktop.exe"
    ) else (
        echo [ERREUR] Impossible de trouver Docker Desktop dans le chemin par defaut.
        echo Veuillez lancer Docker Desktop manuellement.
        pause
        exit /b 1
    )
    
    echo Attente du demarrage complet du moteur Docker...
    :wait_docker
    timeout /t 3 /nobreak >nul
    docker info >nul 2>&1
    if %errorlevel% neq 0 goto wait_docker
    echo [OK] Docker Desktop est pret !
) else (
    echo [OK] Docker Desktop est deja en cours d'execution.
)

echo.

echo 2. Demarrage des conteneurs Docker (Broker MQTT + Services)...
echo --------------------------------------------------------
docker compose up -d
if %errorlevel% neq 0 (
    echo [ERREUR] Échec du demarrage des conteneurs Docker.
    pause
    exit /b %errorlevel%
)
echo [OK] Conteneurs demarres avec succes.

echo.

echo 3. Lancement du Tableau de Bord Streamlit...
echo ------------------------------------------------------

:: Verification de l'existence de l'environnement virtuel Python
if not exist "cloud\Scripts\python.exe" (
    echo [ERREUR] L'environnement virtuel 'cloud' est introuvable.
    echo Veuillez vérifier le dossier 'cloud'.
    pause
    exit /b 1
)

:: Lancement du Dashboard
echo [INFO] Ouverture de l'application Streamlit...
cloud\Scripts\python.exe -m streamlit run scripts/app_dashboard.py

:: Si Streamlit s'arrête
echo.
echo [INFO] Le Dashboard Streamlit a été arrêté.
pause