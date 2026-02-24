import os, subprocess, json, glob
from flask import Flask, request, send_file, Response, stream_with_context
import yt_dlp
from PIL import Image
import numpy as np

app = Flask(__name__)
[os.makedirs(f'static/{x}', exist_ok=True) for x in ['audio', 'frames']]

def contrast_map(path):
    img = Image.open(path).convert('L').resize((80, 30))
    pix = np.array(img).astype(int)
    frame = ""
    for y in range(0, 30, 2):
        for x in range(0, 80, 2):
            d = np.mean(pix[y:y+2, x:x+2])
            frame += "█" if d > 127 else " "
        frame += chr(10)
    return frame

@app.route('/')
def index(): return send_file('index.html')

@app.route('/api/convert', methods=['POST'])
def convert():
    url = request.json['url']
    def gen():
        try:
            yield json.dumps({"status": "Init..."}) + chr(10)
            with yt_dlp.YoutubeDL({'format': 'best', 'outtmpl': 'v.%(ext)s', 'quiet': True}) as ydl: ydl.download([url])
            v = glob.glob("v.*")[0]
            yield json.dumps({"status": "Audio..."}) + chr(10)
            subprocess.run(['ffmpeg', '-y', '-i', v, '-q:a', '0', 'static/audio/a.mp3'], stderr=subprocess.DEVNULL)
            yield json.dumps({"status": "Frames..."}) + chr(10)
            subprocess.run(['ffmpeg', '-y', '-i', v, '-vf', 'fps=10', 'static/frames/%d.jpg'], stderr=subprocess.DEVNULL)
            paths = sorted(glob.glob('static/frames/*.jpg'), key=lambda x: int(os.path.basename(x).split('.')[0]))
            seq = [contrast_map(p) for p in paths]
            yield json.dumps({"status": "Ready.", "aud": "/static/audio/a.mp3", "seq": seq}) + chr(10)
        except Exception as e: yield json.dumps({"status": "Err"}) + chr(10)
    return Response(stream_with_context(gen()), mimetype='application/x-ndjson')

if __name__ == '__main__': app.run(host='0.0.0.0', port=5007)
