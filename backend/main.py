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
    url: str = None
    local_path: str = None
    start: str = None
    end: str = None
    cols: int = 120
    rows: int = 40
    font_scale: float = 0.9
    edge_threshold: int = 500
    motion_threshold: float = 2.0
    contrast: float = 1.0
    saturation: float = 1.0

@app.post("/api/render")
async def start_render(req: VideoRequest):
    is_folder = False
    source_path = ""
    title = "unknown"
    
    backend_dir = os.path.dirname(os.path.abspath(__file__))
    project_root = os.path.dirname(backend_dir)
    python_path = os.path.join(project_root, 'venv', 'bin', 'python3')
    video_output = os.path.join(backend_dir, "source_video.mp4")

    if req.local_path:
        if not os.path.exists(req.local_path):
            return {"error": f"Path not found: {req.local_path}"}
        source_path = os.path.abspath(req.local_path)
        is_folder = os.path.isdir(source_path)
        title = os.path.basename(source_path)
    elif req.url:
        if os.path.exists(video_output): os.remove(video_output)
        
        title_cmd = [python_path, "-m", "yt_dlp", "--get-title", req.url]
        title_res = subprocess.run(title_cmd, capture_output=True, text=True)
        title = title_res.stdout.strip() if title_res.returncode == 0 else "video"

        cmd = [python_path, "-m", "yt_dlp", "--no-part", "-f", "best[ext=mp4]", "-o", video_output, req.url]
        if req.start and req.end:
            cmd.extend(["--download-sections", f"*{req.start}-{req.end}"])
        
        try:
            process = subprocess.run(cmd, capture_output=True, text=True)
            if process.returncode != 0:
                return {"error": f"Download failed: {process.stderr}"}
        except Exception as e:
            return {"error": f"Error: {str(e)}"}
        
        if not os.path.exists(video_output):
            return {"error": "Download failed"}
        
        source_path = video_output
    else:
        return {"error": "No source provided"}

    config = {
        "cols": req.cols, "rows": req.rows, "font_scale": req.font_scale,
        "edge_threshold": req.edge_threshold, "motion_threshold": req.motion_threshold,
        "contrast": req.contrast, "saturation": req.saturation
    }
    task = run_ulmvs_pipeline.delay(source_path, config, title=title, is_folder=is_folder)
    
    return {"task_id": task.id}

@app.get("/api/backups")
async def list_backups():
    backups_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "backups")
    if not os.path.exists(backups_dir):
        return []
    return [d for d in os.listdir(backups_dir) if os.path.isdir(os.path.join(backups_dir, d))]

class PreviewRequest(BaseModel):
    url: str = None
    local_path: str = None
    frame_index: int = 0
    cols: int = 120
    rows: int = 40
    font_scale: float = 0.9
    edge_threshold: int = 500
    motion_threshold: float = 2.0
    contrast: float = 1.0
    saturation: float = 1.0

@app.post("/api/preview")
async def get_preview(req: PreviewRequest):
    from ulmvs_engine import get_single_frame_preview
    import base64
    from io import BytesIO

    backend_dir = os.path.dirname(os.path.abspath(__file__))
    source_path = ""
    if req.local_path:
        source_path = req.local_path
        if os.path.isdir(source_path):
            files = sorted(glob.glob(f"{source_path}/*.jpg") + glob.glob(f"{source_path}/*.png"))
            if files: source_path = files[min(req.frame_index, len(files)-1)]
    elif req.url:
        source_path = os.path.join(backend_dir, "source_video.mp4")
    
    if not os.path.exists(source_path):
        return {"error": "Source not ready"}

    config = {
        "cols": req.cols, "rows": req.rows, "font_scale": req.font_scale,
        "edge_threshold": req.edge_threshold, "motion_threshold": req.motion_threshold,
        "contrast": req.contrast, "saturation": req.saturation
    }
    
    img = get_single_frame_preview(source_path, req.frame_index, config)
    if img:
        buffered = BytesIO()
        img.save(buffered, format="PNG")
        img_str = base64.b64encode(buffered.getvalue()).decode()
        return {"image": f"data:image/png;base64,{img_str}"}
    
    return {"error": "Failed"}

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
    except Exception:
        pass
    finally:
        await websocket.close()

@app.get("/api/download/{filename}")
async def download_file(filename: str):
    backend_dir = os.path.dirname(os.path.abspath(__file__))
    file_path = os.path.join(backend_dir, filename)
    if os.path.exists(file_path):
        return FileResponse(file_path)
    raise HTTPException(status_code=404, detail="File not found")
