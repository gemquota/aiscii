import os
import subprocess
import json
import glob
import math
from flask import Flask, request, send_file, Response, stream_with_context
import yt_dlp
import cv2
import numpy as np

app = Flask(__name__, static_folder='static')
os.makedirs('static/audio', exist_ok=True)
os.makedirs('static/frames', exist_ok=True)

FILL = ' .:`'
TANG = {0: '-', 1: '/', 2: '|', 3: '\\'}

def convert_h(image_path, width=80):
    img = cv2.imread(image_path, cv2.IMREAD_GRAYSCALE)
    if img is None: return ""
    ar = img.shape[0] / img.shape[1]
    h = int(ar * width * 0.5)
    cell_h, cell_w = max(1, img.shape[0]//h), max(1, img.shape[1]//width)
    blurred = cv2.GaussianBlur(img, (5,5), 0)
    thresh = cv2.adaptiveThreshold(blurred, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 11, 2)
    contours, _ = cv2.findContours(thresh, cv2.RETR_LIST, cv2.CHAIN_APPROX_NONE)
    small = cv2.resize(img, (width, h))
    grid = [[FILL[min(len(FILL)-1, int(small[y,x]/255.0*len(FILL)))] for x in range(width)] for y in range(h)]
    for c in contours:
        if len(c) < 3: continue
        pts = c.squeeze()
        if pts.ndim != 2: continue
        for k in range(len(pts)):
            gx, gy = int(pts[k][0]/cell_w), int(pts[k][1]/cell_h)
            if 0 <= gx < width and 0 <= gy < h:
                pk, nk = (k-1)%len(pts), (k+1)%len(pts)
                dx, dy = float(pts[nk][0]-pts[pk][0]), float(pts[nk][1]-pts[pk][1])
                if abs(dx)<0.01 and abs(dy)<0.01: grid[gy][gx]='*'
                else:
                    deg = math.degrees(math.atan2(dy,dx)) % 180
                    if deg<22.5 or deg>=157.5: d=0
                    elif deg<67.5: d=1
                    elif deg<112.5: d=2
                    else: d=3
                    grid[gy][gx] = TANG[d]
    return "\n".join("".join(row) for row in grid)

@app.route('/')
def index():
    return send_file('index.html')


@app.route('/api/convert', methods=['POST'])
def convert():
    data = request.json
    url = data.get('url')
    start = data.get('start', '').strip()
    end = data.get('end', '').strip()

    def generate():
        try:
            yield json.dumps({"step": "init", "status": "Preparing download...", "total_progress": 5}) + "\n"

            for f in glob.glob("temp_video.*"):
                os.remove(f)
            for f in os.listdir('static/frames'):
                os.remove(os.path.join('static/frames', f))
            if os.path.exists('static/audio/track.mp3'):
                os.remove('static/audio/track.mp3')

            opts = {
                'format': 'best',
                'outtmpl': 'temp_video.%(ext)s',
                'quiet': True,
                'force_keyframes_at_cuts': True
            }

            if start and end:
                opts['download_ranges'] = yt_dlp.utils.download_range_func(None, [(start, end)])
                yield json.dumps({"step": "download", "status": f"Downloading {start} to {end}...", "total_progress": 10}) + "\n"
            else:
                yield json.dumps({"step": "download", "status": "Downloading full video...", "total_progress": 10}) + "\n"

            with yt_dlp.YoutubeDL(opts) as ydl:
                ydl.download([url])

            downloaded_files = glob.glob("temp_video.*")
            if not downloaded_files:
                raise Exception("Failed to download video.")
            video_file = downloaded_files[0]

            yield json.dumps({"step": "audio", "status": "Extracting audio...", "total_progress": 30}) + "\n"
            subprocess.run(['ffmpeg', '-y', '-i', video_file, '-q:a', '0', '-map', 'a', 'static/audio/track.mp3'],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

            yield json.dumps({"step": "frames", "status": "Extracting frames...", "total_progress": 40}) + "\n"
            fps = 10
            subprocess.run(['ffmpeg', '-y', '-i', video_file, '-vf', f'fps={fps}', 'static/frames/frame_%04d.jpg'],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

            frames = sorted([f for f in os.listdir('static/frames') if f.endswith('.jpg')])
            if not frames:
                raise Exception("Failed to extract frames.")

            total_frames = len(frames)
            ascii_sequence = []

            for i, frame in enumerate(frames):
                ascii_sequence.append(convert_h(f'static/frames/{frame}'))
                progress = 40 + int((i + 1) / total_frames * 55)
                yield json.dumps({"step": "converting", "status": f"Contour tracing: Frame {i+1}/{total_frames}...", "total_progress": progress}) + "\n"

            yield json.dumps({
                "step": "done",
                "status": "Ready to play!",
                "total_progress": 100,
                "audio_url": "/static/audio/track.mp3",
                "ascii_frames": ascii_sequence,
                "fps": fps
            }) + "\n"

        except Exception as e:
            yield json.dumps({"step": "error", "status": f"ERROR: {str(e)}", "total_progress": 0}) + "\n"

    return Response(stream_with_context(generate()), mimetype='application/x-ndjson')


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000)
