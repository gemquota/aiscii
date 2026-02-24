import os
import subprocess
import json
import glob
import math
from flask import Flask, request, send_file, Response, stream_with_context
import yt_dlp
from PIL import Image
import numpy as np

app = Flask(__name__, static_folder='static')
os.makedirs('static/audio', exist_ok=True)
os.makedirs('static/frames', exist_ok=True)

SCHARR_X = np.array([[-3,0,3],[-10,0,10],[-3,0,3]], dtype=np.float64)
SCHARR_Y = np.array([[-3,-10,-3],[0,0,0],[3,10,3]], dtype=np.float64)
FLAT = ' .oO@'
WEAK = {0:'~',1:',',2:':',3:'`'}
MOD = {0:'=',1:'/',2:'|',3:'\\'}
STRONG = {0:'#',1:'%',2:'M',3:'W'}

def _conv(img, k):
    kh, kw = k.shape; ph, pw = kh//2, kw//2
    p = np.pad(img, ((ph,ph),(pw,pw)), mode='edge')
    H, W = img.shape; r = np.zeros_like(img, dtype=np.float64)
    for i in range(kh):
        for j in range(kw):
            r += p[i:i+H,j:j+W]*k[i,j]
    return r

def _qa(a):
    d = math.degrees(a) % 180
    if d<22.5 or d>=157.5: return 0
    elif d<67.5: return 1
    elif d<112.5: return 2
    else: return 3

def convert_j(image_path, width=80):
    img = Image.open(image_path).convert('L')
    h = int(img.height / img.width * width * 0.5)
    img = img.resize((width, h))
    px = np.array(img, dtype=np.float64)
    gx, gy = _conv(px, SCHARR_X), _conv(px, SCHARR_Y)
    mag = np.sqrt(gx**2+gy**2); dirn = np.arctan2(gy, gx)
    mx = mag.max() if mag.max()>0 else 1.0
    coh = np.zeros_like(mag)
    for y in range(1,h-1):
        for x in range(1,width-1):
            cd = _qa(dirn[y,x])
            nb = [_qa(dirn[y-1,x]),_qa(dirn[y+1,x]),_qa(dirn[y,x-1]),_qa(dirn[y,x+1])]
            coh[y,x] = sum(1 for n in nb if n==cd)/4.0
    lines = []
    for y in range(h):
        line = ""
        for x in range(width):
            b = px[y,x]/255.0; mn = mag[y,x]/mx; d = _qa(dirn[y,x])
            if mn>0.05 and coh[y,x]<0.25: line += FLAT[int(b*(len(FLAT)-1))]
            elif mn<0.05: line += FLAT[int(b*(len(FLAT)-1))]
            elif mn<0.15: line += WEAK[d]
            elif mn<0.4: line += MOD[d]
            elif mn<0.7: line += STRONG[d]
            else: line += '@'
        lines.append(line)
    return "\n".join(lines)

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
                ascii_sequence.append(convert_j(f'static/frames/{frame}'))
                progress = 40 + int((i + 1) / total_frames * 55)
                yield json.dumps({"step": "converting", "status": f"Gradient field mapping: Frame {i+1}/{total_frames}...", "total_progress": progress}) + "\n"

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
