import os
import subprocess
import json
import glob
from flask import Flask, request, send_file, Response, stream_with_context
import yt_dlp
from PIL import Image
import numpy as np

app = Flask(__name__, static_folder='static')
os.makedirs('static/audio', exist_ok=True)
os.makedirs('static/frames', exist_ok=True)

COARSE = ' .oO@'
MEDIUM = ' -+=*#'
FINE = ' .:;%$&WM@'

def _gblur(img, sigma=2.0):
    sz = int(4*sigma+0.5)|1
    x = np.arange(sz)-sz//2
    k = np.exp(-x**2/(2*sigma**2)); k /= k.sum()
    b = np.apply_along_axis(lambda r: np.convolve(r, k, mode='same'), 1, img)
    return np.apply_along_axis(lambda c: np.convolve(c, k, mode='same'), 0, b)

def convert_i(image_path, width=80):
    img = Image.open(image_path).convert('L')
    h = int(img.height / img.width * width * 0.5)
    img = img.resize((width, h))
    px = np.array(img, dtype=np.float64)
    g0 = px; g1 = _gblur(g0)[::2,::2]; g2 = _gblur(g1)[::2,::2]
    H, W = px.shape
    up1 = np.repeat(np.repeat(g1,2,0),2,1)[:H,:W]
    lap0 = np.abs(g0 - up1)
    gh1, gw1 = g1.shape
    up2 = np.repeat(np.repeat(g2,2,0),2,1)[:gh1,:gw1]
    lap1 = np.abs(g1 - up2)
    lap1f = np.repeat(np.repeat(lap1,2,0),2,1)[:H,:W]
    fm = lap0.max() if lap0.max()>0 else 1.0
    mm = lap1f.max() if lap1f.max()>0 else 1.0
    lines = []
    for y in range(H):
        line = ""
        for x in range(W):
            b = px[y,x]/255.0; fe = lap0[y,x]/fm; me = lap1f[y,x]/mm
            ch = COARSE[int(b*(len(COARSE)-1))]
            if me > 0.15: ch = MEDIUM[int(b*(len(MEDIUM)-1))]
            if fe > 0.2: ch = FINE[int(b*(len(FINE)-1))]
            line += ch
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
                ascii_sequence.append(convert_i(f'static/frames/{frame}'))
                progress = 40 + int((i + 1) / total_frames * 55)
                yield json.dumps({"step": "converting", "status": f"Multi-scale pyramid: Frame {i+1}/{total_frames}...", "total_progress": progress}) + "\n"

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
