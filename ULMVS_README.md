# ULMVS Project Setup

## Prerequisites
1.  **Redis**: Ensure `redis-server` is running locally on port 6379.
2.  **Node.js**: Required for Frontend.
3.  **Python 3.10+**: Required for Backend.
4.  **System Dependencies**: `ffmpeg` must be installed and in your PATH.

## 1. Backend Setup
Navigate to `refined/backend`:
```bash
cd refined/backend
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### Start Celery Worker
Open a terminal:
```bash
cd refined/backend
source venv/bin/activate
celery -A worker.celery_app worker --loglevel=info
```

### Start FastAPI Server
Open another terminal:
```bash
cd refined/backend
source venv/bin/activate
uvicorn main:app --reload
```

## 2. Frontend Setup
Navigate to `refined/frontend`:
```bash
cd refined/frontend
npm install
npm run dev
```

## 3. Access
Open `http://localhost:5173` (or the port shown by Vite) in your browser.

## Notes
- The "render_workspace" folder will be created in `refined/backend/` to store frames.
- Ensure you have a valid monospace font at `/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf` or update `ulmvs_engine.py` constant `FONT_PATH`.
