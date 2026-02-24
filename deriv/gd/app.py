import os, subprocess, json, glob
from flask import Flask, request, send_file, Response, stream_with_context
import yt_dlp
from PIL import Image
import numpy as np

app = Flask(__name__)
[os.makedirs(f'static/{x}', exist_ok=True) for x in ['audio', 'frames']]

def fast_map(path):
    img = Image.open(path).convert('L').resize((100, 40))
    pix = np.array(img).astype(int)
    b1 = pix[0::2, 0::2]; b2 = pix[0::2, 1::2]; b3 = pix[1::2, 0::2]; b4 = pix[1::2, 1::2]
    density = (b1 + b2 + b3 + b4) / 4
    chars = np.full(density.shape, ' ', dtype=object)
    chars[density > 25] = '.'; chars[density > 100] = '#'; chars[density > 180] = '@'
    return chr(10).join(["".join(row) for row in chars])

@app.route('/')
def index(): return send_file('index.html')

@app.route('/api/convert', methods=['POST'])
def convert():
    url = request.json['url']
    def gen():
        try:
            yield json.dumps({"s": "DL", "p": 10}) + chr(10)
            with yt_dlp.YoutubeDL({'format': 'best', 'outtmpl': 'v.%(ext)s', 'quiet': True}) as ydl: ydl.download([url])
            v = glob.glob("v.*")[0]
            yield json.dumps({"s": "AUDIO", "p": 30}) + chr(10)
            subprocess.run(['ffmpeg', '-y', '-i', v, '-q:a', '0', 'static/audio/a.mp3'], stderr=subprocess.DEVNULL)
            yield json.dumps({"s": "FRAMES", "p": 50}) + chr(10)
            subprocess.run(['ffmpeg', '-y', '-i', v, '-vf', 'fps=15', 'static/frames/%d.jpg'], stderr=subprocess.DEVNULL)
            paths = sorted(glob.glob('static/frames/*.jpg'), key=lambda x: int(os.path.basename(x).split('.')[0]))
            seq = [fast_map(p) for p in paths]
            yield json.dumps({"s": "DONE", "p": 100, "aud": "/static/audio/a.mp3", "seq": seq}) + chr(10)
        except Exception as e: yield json.dumps({"s": "ERR"}) + chr(10)
    return Response(stream_with_context(gen()), mimetype='application/x-ndjson')

if __name__ == '__main__': app.run(host='0.0.0.0', port=5003)
