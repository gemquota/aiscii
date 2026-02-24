from fastapi import FastAPI, WebSocket, HTTPException, UploadFile, File
from fastapi.responses import FileResponse
from pydantic import BaseModel
import shutil
import os
import subprocess
import glob
from worker import run_ulmvs_pipeline, redis_client
import asyncio
import json
from contextlib import asynccontextmanager

app = FastAPI()

class VideoRequest(BaseModel):
    url: str
    start: str = None
    end: str = None

@app.post("/api/render")
async def start_render(req: VideoRequest):
    # 1. Validation & Limit
    
    # Clean workspace
    if os.path.exists("source_video.mp4"): os.remove("source_video.mp4")
    
    # Use python -m yt_dlp to ensure we use the venv's package
    python_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'venv', 'bin', 'python3')
    cmd = [python_path, "-m", "yt_dlp", "-f", "best[ext=mp4]", "-o", "source_video.mp4", req.url]
    
    if req.start and req.end:
        cmd.extend(["--download-sections", f"*{req.start}-{req.end}"])
    
    try:
        process = subprocess.run(cmd, capture_output=True, text=True)
        if process.returncode != 0:
            return {"error": f"yt-dlp failed: {process.stderr}"}
    except Exception as e:
        return {"error": f"Subprocess error: {str(e)}"}
    
    if not os.path.exists("source_video.mp4"):
        return {"error": "Download failed: source_video.mp4 not created"}

    # Start Celery Task
    task = run_ulmvs_pipeline.delay(os.path.abspath("source_video.mp4"))
    
    return {"task_id": task.id}

@app.websocket("/ws/{task_id}")
async def websocket_endpoint(websocket: WebSocket, task_id: str):
    await websocket.accept()
    pubsub = redis_client.pubsub()
    pubsub.subscribe(f"task_updates:{task_id}")
    
    try:
        while True:
            message = pubsub.get_message(ignore_subscribe_messages=True)
            if message:
                data = json.loads(message['data'].decode('utf-8'))
                await websocket.send_json(data)
                if data['status'] == "Done" or data['status'].startswith("Error"):
                    break
            await asyncio.sleep(0.1)
    except Exception as e:
        print(f"WS Error: {e}")
    finally:
        await websocket.close()

@app.get("/api/download/{filename}")
async def download_file(filename: str):
    if os.path.exists(filename):
        return FileResponse(filename)
    raise HTTPException(status_code=404, detail="File not found")
