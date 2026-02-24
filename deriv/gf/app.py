import os, subprocess, json, glob, random
from flask import Flask, request, send_file, Response, stream_with_context
import yt_dlp
from PIL import Image
import numpy as np

app = Flask(__name__)
[os.makedirs(f'static/{x}', exist_ok=True) for x in ['audio', 'frames']]

def glitch_map(path):
    img = Image.open(path).convert('L').resize((120, 45))
    pix = np.array(img).astype(int)
    frame = ""
    for y in range(0, 45, 2):
        for x in range(0, 120, 2):
            d = np.mean(pix[y:y+2, x:x+2])
            if random.random() < 0.01: char = random.choice("&$%#@!")
            else: char = "@" if d > 150 else "#" if d > 100 else "." if d > 30 else " "
            frame += char
        frame += chr(10)
    return frame

@app.route('/')
def index(): return send_file('index.html')

@app.route('/api/convert', methods=['POST'])
def convert():
    url = request.json['url']
    def gen():
        try:
            yield json.dumps({"m": "HACK...", "p": 10}) + chr(10)
            with yt_dlp.YoutubeDL({'format': 'best', 'outtmpl': 'v.%(ext)s', 'quiet': True}) as ydl: ydl.download([url])
            v = glob.glob("v.*")[0]
            yield json.dumps({"m": "Audio...", "p": 30}) + chr(10)
            subprocess.run(['ffmpeg', '-y', '-i', v, '-q:a', '0', 'static/audio/a.mp3'], stderr=subprocess.DEVNULL)
            yield json.dumps({"m": "Frames...", "p": 50}) + chr(10)
            subprocess.run(['ffmpeg', '-y', '-i', v, '-vf', 'fps=10', 'static/frames/%d.jpg'], stderr=subprocess.DEVNULL)
            paths = sorted(glob.glob('static/frames/*.jpg'), key=lambda x: int(os.path.basename(x).split('.')[0]))
            seq = [glitch_map(p) for p in paths]
            yield json.dumps({"m": "OK.", "p": 100, "aud": "/static/audio/a.mp3", "seq": seq}) + chr(10)
        except Exception as e: yield json.dumps({"m": "ERR"}) + chr(10)
    return Response(stream_with_context(gen()), mimetype='application/x-ndjson')

if __name__ == '__main__': app.run(host='0.0.0.0', port=5005)
