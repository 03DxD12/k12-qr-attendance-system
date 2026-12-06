$root = Split-Path -Parent $MyInvocation.MyCommand.Path
Write-Host "Starting K-12 QR Attendance System..."
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$root\backend'; .\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000"
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$root\frontend'; npm run dev -- --port 5173"
Start-Sleep -Seconds 2
Start-Process "http://localhost:5173"

