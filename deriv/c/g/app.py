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

CMAP = {
    (0,0):' ',(0,1):'.',(0,2):'o',(0,3):'O',(0,4):'0',
    (1,0):'.',(1,1):':',(1,2):'+',(1,3):'=',(1,4):'*',
    (2,0):';',(2,1):'#',(2,2):'%',(2,3):'$',(2,4):'@',
}

def convert_g(image_path, width=80):
    img = Image.open(image_path).convert('L')
    h = int(img.height / img.width * width * 0.5)
    img = img.resize((width, h))
    px = np.array(img, dtype=np.float64)
    lines = []
    for y in range(h):
        line = ""
        for x in range(width):
            y0, y1 = max(0, y-1), min(h, y+2)
            x0, x1 = max(0, x-1), min(width, x+2)
            block = px[y0:y1, x0:x1].flatten().astype(np.int32)
            bins = block // 16
            counts = np.bincount(bins, minlength=16)
            probs = counts / counts.sum()
            probs = probs[probs > 0]
            entropy = -np.sum(probs * np.log2(probs)) / 4.0
            if entropy < 0.3: el = 0
            elif entropy < 0.65: el = 1
            else: el = 2
            bl = min(4, int(px[y, x] / 255.0 * 5))
            line += CMAP.get((el, bl), '.')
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
                ascii_sequence.append(convert_g(f'static/frames/{frame}'))
                progress = 40 + int((i + 1) / total_frames * 55)
                yield json.dumps({"step": "converting", "status": f"Entropy texture mapping: Frame {i+1}/{total_frames}...", "total_progress": progress}) + "\n"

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
