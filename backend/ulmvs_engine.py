import os
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import subprocess
import glob

# Constants
GRID_W, GRID_H = 120, 40
OUTPUT_W, OUTPUT_H = 1920, 1080
FONT_PATH = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf" # Fallback path
if not os.path.exists(FONT_PATH):
    # Try another common one
    FONT_PATH = "/usr/share/fonts/truetype/liberation/LiberationMono-Regular.ttf"

PALETTE_L1 = np.array(list(" .oO@"))
PALETTE_L3 = np.array(['/', '-', '\\', '|']) # Fixed: / - \ |
PALETTE_L4 = np.array(list("~=>"))

def get_font(size):
    try:
        return ImageFont.truetype(FONT_PATH, size)
    except:
        return ImageFont.load_default()

def process_video(video_path, update_callback=None):
    # 1. Setup
    if update_callback: update_callback("Initializing ULMVS Engine...")
    
    cap = cv2.VideoCapture(video_path)
    fps = cap.get(cv2.CAP_PROP_FPS)
    frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    
    # render_workspace setup
    workspace = "render_workspace"
    os.makedirs(workspace, exist_ok=True)
    # cleanup old frames
    for f in glob.glob(f"{workspace}/*.png"): os.remove(f)
    
    # Font setup calculation
    # We want 120x40 grid to fill 1920x1080.
    cell_w = OUTPUT_W // GRID_W
    cell_h = OUTPUT_H // GRID_H
    font = get_font(int(cell_h * 0.9))
    
    prev_gray = None
    frames_written = 0
    
    while True:
        ret, frame = cap.read()
        if not ret: break
        
        # --- LAYER 1: Foundation (Downsample & Tone) ---
        small = cv2.resize(frame, (GRID_W, GRID_H), interpolation=cv2.INTER_AREA)
        gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
        
        l1_indices = (gray / 255.0 * (len(PALETTE_L1) - 1)).astype(np.int8)
        canvas_chars = PALETTE_L1[l1_indices]
        
        # --- LAYER 2: Smoother (Constrained Floyd-Steinberg) ---
        fs_gray = gray.astype(np.float32)
        for y in range(GRID_H):
            for x in range(GRID_W):
                old_val = fs_gray[y, x]
                new_val = np.round(old_val / 64) * 64
                error = old_val - new_val
                if x + 1 < GRID_W: fs_gray[y, x+1] += error * 7/16
                if y + 1 < GRID_H:
                    if x - 1 >= 0: fs_gray[y+1, x-1] += error * 3/16
                    fs_gray[y+1, x] += error * 5/16
                    if x + 1 < GRID_W: fs_gray[y+1, x+1] += error * 1/16
        
        l2_indices = (np.clip(fs_gray, 0, 255) / 255.0 * (len(PALETTE_L1) - 1)).astype(np.int8)
        canvas_chars = PALETTE_L1[l2_indices]

        # --- LAYER 3: Inker (Scharr Gradients) ---
        gx = cv2.Scharr(gray, cv2.CV_64F, 1, 0)
        gy = cv2.Scharr(gray, cv2.CV_64F, 0, 1)
        mag = np.sqrt(gx**2 + gy**2)
        angle = np.arctan2(gy, gx) * 180 / np.pi
        
        edge_mask = mag > 500
        angle[angle < 0] += 180
        angle_idx = ((angle + 22.5) // 45).astype(np.int8) % 4
        
        l3_map = np.zeros_like(angle_idx)
        l3_map[angle_idx == 0] = 3 # |
        l3_map[angle_idx == 1] = 2 # \
        l3_map[angle_idx == 2] = 1 # -
        l3_map[angle_idx == 3] = 0 # /
        
        np.copyto(canvas_chars, PALETTE_L3[l3_map], where=edge_mask)

        # --- LAYER 4: Animator (Optical Flow) ---
        if prev_gray is not None:
            flow = cv2.calcOpticalFlowFarneback(prev_gray, gray, None, 0.5, 3, 15, 3, 5, 1.2, 0)
            magnitude, _ = cv2.cartToPolar(flow[..., 0], flow[..., 1])
            motion_mask = magnitude > 2.0
            
            l4_idx = np.zeros_like(gray, dtype=np.int8)
            l4_idx[magnitude > 2] = 0 # ~
            l4_idx[magnitude > 5] = 1 # =
            l4_idx[magnitude > 10] = 2 # >
            l4_idx = np.clip(l4_idx, 0, 2)
            
            np.copyto(canvas_chars, PALETTE_L4[l4_idx], where=motion_mask)
            
        prev_gray = gray

        # --- LAYER 5: Colorist (RGB Integration) ---
        rgb_grid = cv2.cvtColor(small, cv2.COLOR_BGR2RGB)
        
        # --- RASTERIZATION ---
        img = Image.new('RGB', (OUTPUT_W, OUTPUT_H), (0, 0, 0))
        draw = ImageDraw.Draw(img)
        
        for y in range(GRID_H):
            y_pos = y * cell_h
            for x in range(GRID_W):
                char = canvas_chars[y, x]
                if char == ' ': continue
                color = tuple(rgb_grid[y, x])
                draw.text((x * cell_w, y_pos), char, font=font, fill=color)
        
        out_path = f"{workspace}/frame_{frames_written:05d}.png"
        img.save(out_path)
        frames_written += 1
        
        if frames_written % 10 == 0 and update_callback:
            pct = int((frames_written / frame_count) * 100) if frame_count > 0 else 0
            update_callback(f"Rasterizing Frame {frames_written}/{frame_count} ({pct}%)")

    cap.release()
    
    # --- ENCODING ---
    if update_callback: update_callback("Encoding Final MP4...")
    output_mp4 = "output_cinematic.mp4"
    
    cmd = [
        "ffmpeg", "-y",
        "-framerate", str(fps),
        "-i", f"{workspace}/frame_%05d.png",
        "-i", video_path,
        "-map", "0:v", "-map", "1:a",
        "-c:v", "libx264", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k",
        "-shortest",
        output_mp4
    ]
    
    subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    
    return output_mp4
