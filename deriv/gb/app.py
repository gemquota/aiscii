import os, subprocess, json, glob
from flask import Flask, request, send_file, Response, stream_with_context
import yt_dlp
from PIL import Image
import numpy as np

app = Flask(__name__)
[os.makedirs(f'static/{x}', exist_ok=True) for x in ['audio', 'frames']]

def structural_char(density, xb, yb):
    if density < 25: return ' '
    if density < 100:
        if yb < -20: return '9'
        if yb > 20: return '6'
        if xb < -20: return 'K'
        if xb > 20: return 'R'
        return '.'
    return '#'

def map_ascii(path):
    img = Image.open(path).convert('L').resize((160, 60))
    pix = np.array(img).astype(int)
    lines = []
    for y in range(0, 60, 2):
        row = ""
        for x in range(0, 160, 2):
            block = pix[y:y+2, x:x+2]
            d = np.mean(block)
            xb = (block[0,1] + block[1,1]) - (block[0,0] + block[1,0])
            yb = (block[1,0] + block[1,1]) - (block[0,0] + block[0,1])
            row += structural_char(d, xb, yb)
        lines.append(row)
    return chr(10).join(lines)

@app.route('/')
def index(): return send_file('index.html')

@app.route('/api/convert', methods=['POST'])
def convert():
    req = request.json
    def pipeline():
        try:
            yield json.dumps({"status": "Downloading clip...", "progress": 10}) + chr(10)
            opts = {'format': 'best', 'outtmpl': 'v.%(ext)s', 'quiet': True}
            with yt_dlp.YoutubeDL(opts) as ydl: ydl.download([req['url']])
            vid = glob.glob("v.*")[0]
            yield json.dumps({"status": "Extracting audio track...", "progress": 30}) + chr(10)
            subprocess.run(['ffmpeg', '-y', '-i', vid, '-map', 'a', 'static/audio/s.mp3'], stderr=subprocess.DEVNULL)
            yield json.dumps({"status": "Analyzing structural frames...", "progress": 50}) + chr(10)
            subprocess.run(['ffmpeg', '-y', '-i', vid, '-vf', 'fps=10', 'static/frames/%d.jpg'], stderr=subprocess.DEVNULL)
            paths = sorted(glob.glob('static/frames/*.jpg'), key=lambda x: int(os.path.basename(x).split('.')[0]))
            seq = [map_ascii(p) for p in paths]
            yield json.dumps({"status": "Masterpiece Ready!", "progress": 100, "audio": "/static/audio/s.mp3", "ascii": seq}) + chr(10)
        except Exception as e: yield json.dumps({"status": "Error"}) + chr(10)
    return Response(stream_with_context(pipeline()), mimetype='application/x-ndjson')

if __name__ == '__main__': app.run(host='0.0.0.0', port=5001)
