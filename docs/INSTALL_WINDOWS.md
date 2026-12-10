# Installation Windows

Cible à valider : Docker Desktop avec backend WSL2 et mode conteneurs Linux. Depuis PowerShell, après clonage du dépôt sur un lecteur de fichiers partagé avec Docker Desktop :

```powershell
.\scripts\install.ps1 -Mode Fresh -Profile desktop
docker compose -f compose.engine.yaml exec engine printenv WEB_SETUP_CODE
```

Ouvrir `http://localhost:8088`. Conserver les volumes nommés dans Docker Desktop. Git impose LF aux scripts utilisés dans les conteneurs. Une installation dans WSL2 peut aussi utiliser la procédure Linux.

Voir la [procédure Compose manuelle](INSTALL_MACOS.md) si le lanceur PowerShell n’est pas disponible. Aucun essai Windows n’a été réalisé dans le Cloud.
