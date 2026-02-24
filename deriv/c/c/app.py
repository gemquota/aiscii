import os
import subprocess
import json
import glob
from flask import Flask, request, send_file, Response, stream_with_context
import yt_dlp
from PIL import Image, ImageDraw, ImageFont
import numpy as np

app = Flask(__name__, static_folder='static')
os.makedirs('static/audio', exist_ok=True)
os.makedirs('static/frames', exist_ok=True)

PALETTE = " .:-=+oO#@"

def _calibrate():
    densities = []
    font = ImageFont.load_default()
    for ch in PALETTE:
        img = Image.new('L', (10, 16), 0)
        ImageDraw.Draw(img).text((1, 1), ch, fill=255, font=font)
        densities.append(np.array(img).sum() / (np.array(img).size * 255.0))
    arr = np.array(densities)
    if arr.max() > arr.min():
        arr = (arr - arr.min()) / (arr.max() - arr.min()) * 255
    else:
        arr = np.linspace(0, 255, len(PALETTE))
    return arr.astype(np.float64)

CHAR_DENSITIES = _calibrate()

def convert_c(image_path, width=80):
    img = Image.open(image_path).convert('L')
    h = int(img.height / img.width * width * 0.5)
    img = img.resize((width, h))
    px = np.array(img, dtype=np.float64)
    lines = []
    for y in range(h):
        line = ""
        for x in range(width):
            val = max(0.0, min(255.0, px[y, x]))
            idx = np.argmin(np.abs(CHAR_DENSITIES - val))
            line += PALETTE[idx]
            err = val - CHAR_DENSITIES[idx]
            if x+1 < width: px[y, x+1] += err * 7/16
            if y+1 < h:
                if x-1 >= 0: px[y+1, x-1] += err * 3/16
                px[y+1, x] += err * 5/16
                if x+1 < width: px[y+1, x+1] += err * 1/16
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
                ascii_sequence.append(convert_c(f'static/frames/{frame}'))
                progress = 40 + int((i + 1) / total_frames * 55)
                yield json.dumps({"step": "converting", "status": f"Floyd-Steinberg dithering: Frame {i+1}/{total_frames}...", "total_progress": progress}) + "\n"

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
