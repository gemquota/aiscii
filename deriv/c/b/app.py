import os
import subprocess
import json
import glob
import math
from flask import Flask, request, send_file, Response, stream_with_context
import yt_dlp
from PIL import Image
import numpy as np
from scipy.fft import dctn

app = Flask(__name__, static_folder='static')
os.makedirs('static/audio', exist_ok=True)
os.makedirs('static/frames', exist_ok=True)

SMOOTH = ' .oO0'
TEXTURE = '#%&$WM'
HORIZ = '=-~'
VERT = '|!I'

def convert_b(image_path, width=80, bs=8):
    img = Image.open(image_path).convert('L')
    h = int(img.height / img.width * width * 0.5)
    ch = int(bs * 1.8)
    img = img.resize((width * bs, h * ch))
    px = np.array(img, dtype=np.float64)
    lines = []
    for row in range(h):
        line = ""
        for col in range(width):
            y0, x0 = row*ch, col*bs
            block = px[y0:y0+ch, x0:x0+bs]
            if block.size == 0: line += ' '; continue
            if block.shape[0] < ch or block.shape[1] < bs:
                p = np.zeros((ch, bs)); p[:block.shape[0],:block.shape[1]] = block; block = p
            d = dctn(block, type=2, norm='ortho')
            bri = max(0.0, min(1.0, d[0,0]/(math.sqrt(ch*bs)*255)))
            mid = max(1, min(ch, bs)//3)
            le = np.sum(d[0:mid,0:mid]**2) - d[0,0]**2
            he = np.sum(d[mid:,mid:]**2)
            hoe = np.sum(d[0:mid,mid:]**2)
            ve = np.sum(d[mid:,0:mid]**2)
            tot = le+he+hoe+ve
            if tot < 100: line += SMOOTH[int(bri*(len(SMOOTH)-1))]
            else:
                e = {'s':le,'t':he,'h':hoe,'v':ve}
                dm = max(e, key=e.get)
                if dm=='s': line += SMOOTH[int(bri*(len(SMOOTH)-1))]
                elif dm=='t': line += TEXTURE[int(bri*(len(TEXTURE)-1))]
                elif dm=='h': line += HORIZ[int(bri*(len(HORIZ)-1))]
                else: line += VERT[int(bri*(len(VERT)-1))]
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
                ascii_sequence.append(convert_b(f'static/frames/{frame}'))
                progress = 40 + int((i + 1) / total_frames * 55)
                yield json.dumps({"step": "converting", "status": f"DCT frequency mapping: Frame {i+1}/{total_frames}...", "total_progress": progress}) + "\n"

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
