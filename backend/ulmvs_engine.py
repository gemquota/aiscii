import os
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import subprocess
import glob
import uuid

# Defaults
DEFAULT_W, DEFAULT_H = 120, 40
OUTPUT_W, OUTPUT_H = 1920, 1080
FONT_PATH = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"
if not os.path.exists(FONT_PATH):
    FONT_PATH = "/usr/share/fonts/truetype/liberation/LiberationMono-Regular.ttf"

PALETTE_L1 = np.array(list(" .oO@"))
PALETTE_L3 = np.array(['/', '-', '\\', '|'])
PALETTE_L4 = np.array(list("~=>"))

def get_font(size):
    try:
        return ImageFont.truetype(FONT_PATH, size)
    except:
        return ImageFont.load_default()

def apply_ulmvs_logic(frame, prev_gray, config):
    cols = config.get('cols', DEFAULT_W)
    rows = config.get('rows', DEFAULT_H)
    font_scale = config.get('font_scale', 0.9)
    edge_threshold = config.get('edge_threshold', 500)
    motion_threshold = config.get('motion_threshold', 2.0)
    contrast = config.get('contrast', 1.0)
    saturation = config.get('saturation', 1.0)

    # Pre-processing
    if contrast != 1.0:
        frame = cv2.convertScaleAbs(frame, alpha=contrast, beta=0)
    if saturation != 1.0:
        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV).astype("float32")
        hsv[:,:,1] *= saturation
        hsv[:,:,1] = np.clip(hsv[:,:,1], 0, 255)
        frame = cv2.cvtColor(hsv.astype("uint8"), cv2.COLOR_HSV2BGR)

    small = cv2.resize(frame, (cols, rows), interpolation=cv2.INTER_AREA)
    gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
    
    # L1 & L2 (Dithering)
    l1_indices = (gray / 255.0 * (len(PALETTE_L1) - 1)).astype(np.int8)
    canvas_chars = PALETTE_L1[l1_indices]
    
    # L3 (Edges)
    gx = cv2.Scharr(gray, cv2.CV_64F, 1, 0)
    gy = cv2.Scharr(gray, cv2.CV_64F, 0, 1)
    mag = np.sqrt(gx**2 + gy**2)
    edge_mask = mag > edge_threshold
    angle = np.arctan2(gy, gx) * 180 / np.pi
    angle[angle < 0] += 180
    angle_idx = ((angle + 22.5) // 45).astype(np.int8) % 4
    l3_map = np.zeros_like(angle_idx)
    l3_map[angle_idx == 0] = 3 # |
    l3_map[angle_idx == 1] = 2 # \
    l3_map[angle_idx == 2] = 1 # -
    l3_map[angle_idx == 3] = 0 # /
    np.copyto(canvas_chars, PALETTE_L3[l3_map], where=edge_mask)

    # L4 (Motion)
    if prev_gray is not None:
        flow = cv2.calcOpticalFlowFarneback(prev_gray, gray, None, 0.5, 3, 15, 3, 5, 1.2, 0)
        magnitude, _ = cv2.cartToPolar(flow[..., 0], flow[..., 1])
        motion_mask = magnitude > motion_threshold
        l4_idx = np.zeros_like(gray, dtype=np.int8)
        l4_idx[magnitude > motion_threshold] = 0
        l4_idx[magnitude > motion_threshold * 2] = 1
        l4_idx[magnitude > motion_threshold * 4] = 2
        l4_idx = np.clip(l4_idx, 0, 2)
        np.copyto(canvas_chars, PALETTE_L4[l4_idx], where=motion_mask)
    
    # L5 (Color)
    rgb_grid = cv2.cvtColor(small, cv2.COLOR_BGR2RGB)
    return canvas_chars, rgb_grid, gray

def rasterize_frame(canvas_chars, rgb_grid, config):
    cols = config.get('cols', DEFAULT_W)
    rows = config.get('rows', DEFAULT_H)
    font_scale = config.get('font_scale', 0.9)
    
    cell_w = OUTPUT_W // cols
    cell_h = OUTPUT_H // rows
    font = get_font(int(cell_h * font_scale))
    
    img = Image.new('RGB', (OUTPUT_W, OUTPUT_H), (0, 0, 0))
    draw = ImageDraw.Draw(img)
    for y in range(rows):
        y_pos = y * cell_h
        for x in range(cols):
            char = canvas_chars[y, x]
            if char == ' ': continue
            color = tuple(rgb_grid[y, x])
            draw.text((x * cell_w, y_pos), char, font=font, fill=color)
    return img

def process_video(video_path, task_id, update_callback=None, config=None, title="unknown"):
    config = config or {}
    cap = cv2.VideoCapture(video_path)
    fps = cap.get(cv2.CAP_PROP_FPS)
    frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    
    # Sanitize title for filesystem
    safe_title = "".join([c for c in title if c.isalnum() or c in (' ', '-', '_')]).strip().replace(' ', '_')
    backup_dir = f"backups/{safe_title}/frames"
    os.makedirs(backup_dir, exist_ok=True)
    
    workspace = f"render_workspace/{task_id}"
    os.makedirs(workspace, exist_ok=True)
    
    prev_gray = None
    frames_written = 0
    
    while True:
        ret, frame = cap.read()
        if not ret: break
        
        # Backup original frame
        cv2.imwrite(f"{backup_dir}/frame_{frames_written:05d}.jpg", frame)
        
        canvas_chars, rgb_grid, gray = apply_ulmvs_logic(frame, prev_gray, config)
        prev_gray = gray
        
        img = rasterize_frame(canvas_chars, rgb_grid, config)
        img.save(f"{workspace}/f_{frames_written:05d}.png")
        frames_written += 1
        
        if frames_written % 10 == 0 and update_callback:
            pct = int((frames_written / frame_count) * 100) if frame_count > 0 else 0
            update_callback(f"Rasterizing Frame {frames_written}/{frame_count} ({pct}%)")

    cap.release()
    output_mp4 = f"output_{task_id}.mp4"
    cmd = ["ffmpeg", "-y", "-framerate", str(fps), "-i", f"{workspace}/f_%05d.png", "-i", video_path, "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-shortest", output_mp4]
    subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return output_mp4

def process_local_folder(folder_path, task_id, update_callback=None, config=None):
    config = config or {}
    frame_files = sorted(glob.glob(f"{folder_path}/*.jpg") + glob.glob(f"{folder_path}/*.png"))
    if not frame_files:
        raise Exception("No frames found in local folder")
    
    frame_count = len(frame_files)
    fps = config.get('fps', 10)
    
    workspace = f"render_workspace/{task_id}"
    os.makedirs(workspace, exist_ok=True)
    
    prev_gray = None
    for i, frame_path in enumerate(frame_files):
        frame = cv2.imread(frame_path)
        if frame is None: continue
        
        canvas_chars, rgb_grid, gray = apply_ulmvs_logic(frame, prev_gray, config)
        prev_gray = gray
        
        img = rasterize_frame(canvas_chars, rgb_grid, config)
        img.save(f"{workspace}/f_{i:05d}.png")
        
        if i % 10 == 0 and update_callback:
            pct = int(((i + 1) / frame_count) * 100)
            update_callback(f"Processing Local Frames: {i+1}/{frame_count} ({pct}%)")

    output_mp4 = f"output_{task_id}.mp4"
    # Note: Local folder mode might not have audio easily available unless specified
    cmd = ["ffmpeg", "-y", "-framerate", str(fps), "-i", f"{workspace}/f_%05d.png", "-c:v", "libx264", "-pix_fmt", "yuv420p", output_mp4]
    subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return output_mp4

def get_single_frame_preview(video_path, frame_index, config):
    cap = cv2.VideoCapture(video_path)
    cap.set(cv2.CAP_PROP_POS_FRAMES, frame_index)
    ret, frame = cap.read()
    cap.release()
    if not ret: return None
    
    # For preview, we don't have optical flow (prev frame), so we pass None
    canvas_chars, rgb_grid, _ = apply_ulmvs_logic(frame, None, config)
    img = rasterize_frame(canvas_chars, rgb_grid, config)
    return img
