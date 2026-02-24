import os, subprocess, json, glob
from flask import Flask, request, send_file, Response, stream_with_context
import yt_dlp
from PIL import Image
import numpy as np

app = Flask(__name__)
[os.makedirs(f'static/{x}', exist_ok=True) for x in ['audio', 'frames']]

def analyze_mass(block):
    b = block.astype(int)
    d = np.mean(b)
    if d < 30: return ' '
    if d < 120:
        xb = (b[0,1] + b[1,1]) - (b[0,0] + b[1,0])
        yb = (b[1,0] + b[1,1]) - (b[0,0] + b[0,1])
        if abs(yb) > abs(xb): return '9' if yb < -15 else '6'
        return 'K' if xb < -15 else 'R'
    return '#'

def deconstruct(path):
    img = Image.open(path).convert('L').resize((120, 45))
    pix = np.array(img)
    frame = ""
    for y in range(0, 45, 2):
        for x in range(0, 120, 2):
            frame += analyze_mass(pix[y:y+2, x:x+2])
        frame += chr(10)
    return frame

@app.route('/')
def index(): return send_file('index.html')

@app.route('/api/convert', methods=['POST'])
def convert():
    req = request.json
    def god_mode():
        try:
            yield json.dumps({"msg": "Engaging God Mode...", "p": 5}) + chr(10)
            opts = {'format': 'best', 'outtmpl': 'raw.%(ext)s', 'quiet': True}
            with yt_dlp.YoutubeDL(opts) as ydl: ydl.download([req['url']])
            raw = glob.glob("raw.*")[0]
            yield json.dumps({"msg": "Extracting Pure Audio...", "p": 25}) + chr(10)
            subprocess.run(['ffmpeg', '-y', '-i', raw, '-q:a', '0', 'static/audio/essence.mp3'], stderr=subprocess.DEVNULL)
            yield json.dumps({"msg": "Deconstructing Visuals...", "p": 50}) + chr(10)
            subprocess.run(['ffmpeg', '-y', '-i', raw, '-vf', 'fps=12', 'static/frames/%d.jpg'], stderr=subprocess.DEVNULL)
            paths = sorted(glob.glob('static/frames/*.jpg'), key=lambda x: int(os.path.basename(x).split('.')[0]))
            seq = [deconstruct(p) for p in paths]
            yield json.dumps({"msg": "Synthesis Complete.", "p": 100, "aud": "/static/audio/essence.mp3", "seq": seq}) + chr(10)
        except Exception as e: yield json.dumps({"msg": "Failure"}) + chr(10)
    return Response(stream_with_context(god_mode()), mimetype='application/x-ndjson')

if __name__ == '__main__': app.run(host='0.0.0.0', port=5002)
