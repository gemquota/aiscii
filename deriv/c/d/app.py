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

DENSITY = ' .:-=+o0O#@'
MOTION = {0: '>', 1: '/', 2: '^', 3: '\\', 4: '<', 5: '/', 6: 'v', 7: '\\'}

def frames_to_ascii_flow(frame_paths, width=80):
    results = []
    prev = None
    for path in frame_paths:
        gray = cv2.imread(path, cv2.IMREAD_GRAYSCALE)
        ar = gray.shape[0] / gray.shape[1]
        h = int(ar * width * 0.5)
        curr = cv2.resize(gray, (width, h))
        if prev is None:
            lines = []
            for y in range(h):
                line = ""
                for x in range(width):
                    line += DENSITY[int(curr[y,x]/255.0*(len(DENSITY)-1))]
                lines.append(line)
            results.append("\n".join(lines))
            prev = curr
            continue
        flow = cv2.calcOpticalFlowFarneback(prev, curr, None, 0.5, 3, 15, 3, 5, 1.2, 0)
        fm = np.sqrt(flow[:,:,0]**2 + flow[:,:,1]**2)
        fa = np.arctan2(flow[:,:,1], flow[:,:,0])
        mx = fm.max() if fm.max() > 0 else 1.0
        lines = []
        for y in range(h):
            line = ""
            for x in range(width):
                b = curr[y,x]/255.0; mn = fm[y,x]/mx
                if mn < 0.1: line += DENSITY[int(b*(len(DENSITY)-1))]
                elif mn < 0.4:
                    deg = math.degrees(fa[y,x]) % 360
                    line += MOTION[int((deg+22.5)/45) % 8]
                else: line += ['~','=','-'][int(b*2)]
            lines.append(line)
        results.append("\n".join(lines))
        prev = curr
    return results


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
            for f in glob.glob("temp_video.*"): os.remove(f)
            for f in os.listdir('static/frames'): os.remove(os.path.join('static/frames', f))
            if os.path.exists('static/audio/track.mp3'): os.remove('static/audio/track.mp3')

            opts = {'format': 'best', 'outtmpl': 'temp_video.%(ext)s', 'quiet': True, 'force_keyframes_at_cuts': True}
            if start and end:
                opts['download_ranges'] = yt_dlp.utils.download_range_func(None, [(start, end)])
                yield json.dumps({"step": "download", "status": f"Downloading {start} to {end}...", "total_progress": 10}) + "\n"
            else:
                yield json.dumps({"step": "download", "status": "Downloading full video...", "total_progress": 10}) + "\n"

            with yt_dlp.YoutubeDL(opts) as ydl: ydl.download([url])
            downloaded_files = glob.glob("temp_video.*")
            if not downloaded_files: raise Exception("Failed to download video.")
            video_file = downloaded_files[0]

            yield json.dumps({"step": "audio", "status": "Extracting audio...", "total_progress": 30}) + "\n"
            subprocess.run(['ffmpeg', '-y', '-i', video_file, '-q:a', '0', '-map', 'a', 'static/audio/track.mp3'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            yield json.dumps({"step": "frames", "status": "Extracting frames...", "total_progress": 40}) + "\n"
            fps = 10
            subprocess.run(['ffmpeg', '-y', '-i', video_file, '-vf', f'fps={fps}', 'static/frames/frame_%04d.jpg'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

            frames = sorted([f for f in os.listdir('static/frames') if f.endswith('.jpg')])
            if not frames: raise Exception("Failed to extract frames.")
            paths = [f'static/frames/{f}' for f in frames]
            total = len(frames)

            yield json.dumps({"step": "converting", "status": f"Computing optical flow for {total} frames...", "total_progress": 45}) + "\n"
            ascii_sequence = frames_to_ascii_flow(paths)
            for i in range(len(ascii_sequence)):
                progress = 45 + int((i+1)/total*50)
                yield json.dumps({"step": "converting", "status": f"Optical flow: Frame {i+1}/{total}...", "total_progress": progress}) + "\n"

            yield json.dumps({"step": "done", "status": "Ready to play!", "total_progress": 100,
                "audio_url": "/static/audio/track.mp3", "ascii_frames": ascii_sequence, "fps": fps}) + "\n"
        except Exception as e:
            yield json.dumps({"step": "error", "status": f"ERROR: {str(e)}", "total_progress": 0}) + "\n"

    return Response(stream_with_context(generate()), mimetype='application/x-ndjson')


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000)
