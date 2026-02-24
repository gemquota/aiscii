#!/bin/bash

# ULMVS: Ultimate Layered Maximum Viable Stack - Launcher
# This script starts Redis, Celery, FastAPI, and Vite.

PROJECT_ROOT=$(pwd)
VENV_PATH="$PROJECT_ROOT/venv/bin/python3"
LOG_DIR="$PROJECT_ROOT/refined/logs"

echo "🚀 Starting ULMVS Stack..."

# 1. Start Redis
if pgrep redis-server > /dev/null; then
    echo "✅ Redis is already running."
else
    echo "📡 Starting Redis..."
    sudo service redis-server start
fi

# 2. Start Celery Worker
echo "⚙️ Starting Celery Worker..."
cd "$PROJECT_ROOT/refined/backend"
nohup $VENV_PATH -m celery -A worker.celery_app worker --loglevel=info > "$LOG_DIR/celery.log" 2>&1 &
CELERY_PID=$!

# 3. Start FastAPI Backend
echo "🐍 Starting FastAPI Backend..."
nohup $VENV_PATH -m uvicorn main:app --host 0.0.0.0 --port 8000 > "$LOG_DIR/fastapi.log" 2>&1 &
FASTAPI_PID=$!

# 4. Start SvelteKit Frontend
echo "🎨 Starting SvelteKit Frontend..."
cd "$PROJECT_ROOT/refined/frontend"
nohup npm run dev -- --host > "$LOG_DIR/vite.log" 2>&1 &
VITE_PID=$!

echo "------------------------------------------"
echo "✅ ULMVS stack is now running in background."
echo "🔗 Frontend: http://localhost:5173"
echo "🔗 Backend:  http://localhost:8000"
echo "------------------------------------------"
echo "📝 Logs are located in: refined/logs/"
echo "💡 To stop all services, run: ./stop_ulmvs.sh"

# Create the stop script dynamically
cat << STOP_EOF > "$PROJECT_ROOT/stop_ulmvs.sh"
#!/bin/bash
echo "🛑 Stopping ULMVS Stack..."
pkill -f "celery -A worker.celery_app"
pkill -f "uvicorn main:app"
pkill -f "vite dev"
echo "✅ Services stopped."
STOP_EOF

chmod +x "$PROJECT_ROOT/stop_ulmvs.sh"
