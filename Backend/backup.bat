@echo off
cd /d C:\Users\Hp\WhoWroteIt\Backend
venv\Scripts\python.exe -m app.backup >> backups\backup.log 2>&1