@echo off
echo Starting RJC Project...

:: Start the Python backend using the virtual environment
echo Starting Backend...
start cmd /k "call venv\Scripts\activate && cd backend && pip install -r requirements.txt && uvicorn main:app --reload --port 8000"

:: Start the React frontend
echo Starting Frontend...
start cmd /k "cd frontend && npm install && npm run dev"

echo Both services are starting!
