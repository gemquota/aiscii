import os, subprocess, json, glob
from flask import Flask, request, send_file, Response, stream_with_context
import yt_dlp
from PIL import Image
import numpy as np

app = Flask(__name__)
os.makedirs('static/audio', exist_ok=True)
os.makedirs('static/frames', exist_ok=True)

def get_char_3d(density, xb, yb):
    if density < 25: return ' '
    elif density < 75:
        if yb < -15: return "^"
        if yb > 15: return "_"
        if xb < -15: return "("
        if xb > 15: return ")"
        return "-"
    elif density < 150:
        if yb < -20: return "9"
        if yb > 20: return "6"
        if xb < -20: return "K"
        if xb > 20: return "R"
        return "O"
    elif density < 200:
        if yb < -20: return "M"
        if yb > 20: return "W"
        return "#"
    else: return "@"

def process_frame(path, width=80):
    img = Image.open(path).convert('L')
    aspect = img.height / img.width
    h = int(aspect * width * 0.5)
    img = img.resize((width * 2, h * 2))
    pix = np.array(img).astype(int)
    rows = []
    for y in range(0, pix.shape[0], 2):
        line = ""
        for x in range(0, pix.shape[1], 2):
            try:
                b = pix[y:y+2, x:x+2]
                d = np.mean(b)
                xb = (b[0,1] + b[1,1]) - (b[0,0] + b[1,0])
                yb = (b[1,0] + b[1,1]) - (b[0,0] + b[0,1])
                line += get_char_3d(d, xb, yb)
            except: line += " "
        rows.append(line)
    return chr(10).join(rows)

@app.route('/')
def index(): return send_file('index.html')

@app.route('/api/convert', methods=['POST'])
def convert():
    d = request.json
    url = d.get('url')
    def gen():
        try:
            yield json.dumps({"step": "init", "status": "Downloading...", "total_progress": 10}) + chr(10)
            with yt_dlp.YoutubeDL({'format': 'best', 'outtmpl': 'v.%(ext)s', 'quiet': True}) as ydl: ydl.download([url])
            vid = glob.glob("v.*")[0]
            yield json.dumps({"step": "audio", "status": "Audio...", "total_progress": 30}) + chr(10)
            subprocess.run(['ffmpeg', '-y', '-i', vid, '-q:a', '0', 'static/audio/a.mp3'], stderr=subprocess.DEVNULL)
            yield json.dumps({"step": "frames", "status": "Frames...", "total_progress": 50}) + chr(10)
            subprocess.run(['ffmpeg', '-y', '-i', vid, '-vf', 'fps=10', 'static/frames/%d.jpg'], stderr=subprocess.DEVNULL)
            paths = sorted(glob.glob('static/frames/*.jpg'), key=lambda x: int(os.path.basename(x).split('.')[0]))
            seq = [process_frame(p) for p in paths]
            yield json.dumps({"step": "done", "status": "Done!", "total_progress": 100, "audio_url": "/static/audio/a.mp3", "ascii_frames": seq, "fps": 10}) + chr(10)
        except Exception as e: yield json.dumps({"step": "error", "status": str(e)}) + chr(10)
    return Response(stream_with_context(gen()), mimetype='application/x-ndjson')

if __name__ == '__main__': app.run(host='0.0.0.0', port=5000)
