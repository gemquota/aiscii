#!/bin/bash
echo "🛑 Stopping ULMVS Stack..."
pkill -f "celery -A worker.celery_app"
pkill -f "uvicorn main:app"
pkill -f "vite dev"
echo "✅ Services stopped."
