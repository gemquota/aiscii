import os, subprocess, json, glob
from flask import Flask, request, send_file, Response, stream_with_context
import yt_dlp
from PIL import Image
import numpy as np

app = Flask(__name__)
[os.makedirs(f'static/{x}', exist_ok=True) for x in ['audio', 'frames']]

def educational_map(path):
    img = Image.open(path).convert('L').resize((60, 24))
    pix = np.array(img).astype(int)
    analysis = []
    frame = ""
    for y in range(0, 24, 2):
        row = ""
        for x in range(0, 60, 2):
            b = pix[y:y+2, x:x+2]
            d = np.mean(b)
            char = '#' if d > 120 else '.' if d > 30 else ' '
            row += char
            if d > 30: analysis.append({"x": x, "y": y, "d": float(d), "c": char})
        frame += row + chr(10)
    return frame, analysis[:5]

@app.route('/')
def index(): return send_file('index.html')

@app.route('/api/convert', methods=['POST'])
def convert():
    url = request.json['url']
    def gen():
        try:
            yield json.dumps({"msg": "DL...", "p": 10}) + chr(10)
            with yt_dlp.YoutubeDL({'format': 'best', 'outtmpl': 'v.%(ext)s', 'quiet': True}) as ydl: ydl.download([url])
            v = glob.glob("v.*")[0]
            yield json.dumps({"msg": "Audio...", "p": 30}) + chr(10)
            subprocess.run(['ffmpeg', '-y', '-i', v, '-q:a', '0', 'static/audio/a.mp3'], stderr=subprocess.DEVNULL)
            yield json.dumps({"msg": "Frames...", "p": 50}) + chr(10)
            subprocess.run(['ffmpeg', '-y', '-i', v, '-vf', 'fps=8', 'static/frames/%d.jpg'], stderr=subprocess.DEVNULL)
            paths = sorted(glob.glob('static/frames/*.jpg'), key=lambda x: int(os.path.basename(x).split('.')[0]))
            seq, meta = [], []
            for p in paths:
                f, m = educational_map(p); seq.append(f); meta.append(m)
            yield json.dumps({"msg": "Done!", "p": 100, "aud": "/static/audio/a.mp3", "seq": seq, "meta": meta}) + chr(10)
        except Exception as e: yield json.dumps({"msg": "Err"}) + chr(10)
    return Response(stream_with_context(gen()), mimetype='application/x-ndjson')

if __name__ == '__main__': app.run(host='0.0.0.0', port=5004)
