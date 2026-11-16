@echo off
cd /d C:\Users\Hp\WhoWroteIt\Backend
if not exist backups mkdir backups
venv\Scripts\python.exe -m app.backup >> backups\backup.log 2>&1