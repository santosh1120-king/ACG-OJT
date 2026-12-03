# Start the backend for local use with Docker. Keep Docker Desktop running.
# The frontend is started separately: cd frontend; npm run dev
$env:Path = [Environment]::GetEnvironmentVariable('Path', 'Machine') + ';' + [Environment]::GetEnvironmentVariable('Path', 'User')
Set-Location (Join-Path $PSScriptRoot '..\backend')
& .\venv\Scripts\python.exe -m uvicorn main:app --port 8000
