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

CW, CH = 8, 12
PRINTABLE = [chr(i) for i in range(32, 127)]

def _build_cb():
    patches = []
    font = ImageFont.load_default()
    for ch in PRINTABLE:
        img = Image.new('L', (CW, CH), 0)
        ImageDraw.Draw(img).text((0, 0), ch, fill=255, font=font)
        patches.append(np.array(img, dtype=np.float64) / 255.0)
    return np.array(patches)

CB = _build_cb()
CB_MEAN = CB.mean(axis=(1, 2))
CB_VAR = CB.var(axis=(1, 2))

def convert_f(image_path, width=80):
    img = Image.open(image_path).convert('L')
    h = int(img.height / img.width * width * 0.5)
    img = img.resize((width * CW, h * CH))
    px = np.array(img, dtype=np.float64)
    C1, C2 = 0.01**2, 0.03**2
    lines = []
    for row in range(h):
        line = ""
        for col in range(width):
            y0, x0 = row*CH, col*CW
            patch = px[y0:y0+CH, x0:x0+CW]
            if patch.shape != (CH, CW):
                p = np.zeros((CH, CW)); sh, sw = min(patch.shape[0],CH), min(patch.shape[1],CW)
                p[:sh,:sw] = patch[:sh,:sw]; patch = p
            src = patch / 255.0
            mu, var = src.mean(), src.var()
            lum = (2*mu*CB_MEAN+C1)/(mu**2+CB_MEAN**2+C1)
            con = (2*np.sqrt(var)*np.sqrt(CB_VAR)+C2)/(var+CB_VAR+C2)
            cov = np.array([(src*CB[i]).mean()-mu*CB_MEAN[i] for i in range(len(CB))])
            stru = (cov+C2/2)/(np.sqrt(var)*np.sqrt(CB_VAR)+C2/2)
            line += PRINTABLE[np.argmax(lum*con*stru)]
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
                ascii_sequence.append(convert_f(f'static/frames/{frame}'))
                progress = 40 + int((i + 1) / total_frames * 55)
                yield json.dumps({"step": "converting", "status": f"SSIM patch matching: Frame {i+1}/{total_frames}...", "total_progress": progress}) + "\n"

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
