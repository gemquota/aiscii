import os
import subprocess
import json
import glob
import uuid
from flask import Flask, request, send_file, Response, stream_with_context
import yt_dlp
from PIL import Image, ImageDraw, ImageFont
import numpy as np

app = Flask(__name__, static_folder='static')
os.makedirs('static/audio', exist_ok=True)
os.makedirs('static/frames', exist_ok=True)
os.makedirs('static/rendered', exist_ok=True)

def get_char_3d(density, x_bias, y_bias):
    if density < 25: return ' '
    elif density < 75:
        if y_bias < -15: return "^" 
        if y_bias > 15: return "_"  
        if x_bias < -15: return "(" 
        if x_bias > 15: return ")"  
        return "-"
    elif density < 150:
        if y_bias < -20: return "9"
        if y_bias > 20: return "6"
        if x_bias < -20: return "K"
        if x_bias > 20: return "R"
        return "O"
    elif density < 200:
        if y_bias < -20: return "M"
        if y_bias > 20: return "W"
        return "#"
    else:
        return "@"

def image_to_ascii_3d(image_path, target_h=40, aspect_ratio=1.77, block_w=2, block_h=4):
    img = Image.open(image_path).convert('L')
    target_w = int(target_h * aspect_ratio * 1.66)
    img = img.resize((target_w * block_w, target_h * block_h))
    pixels = np.array(img)
    
    ascii_frame = []
    for y in range(0, pixels.shape[0], block_h):
        line = ""
        for x in range(0, pixels.shape[1], block_w):
            block = pixels[y:y+block_h, x:x+block_w]
            if block.size == 0: continue
            density = np.mean(block)
            mid_x, mid_y = block_w // 2, block_h // 2
            if mid_x > 0 and mid_y > 0:
                left, right = block[:, :mid_x], block[:, block_w-mid_x:]
                top, bottom = block[:mid_y, :], block[block_h-mid_y:]
                x_bias = (np.mean(right) - np.mean(left)) * 2
                y_bias = (np.mean(bottom) - np.mean(top)) * 2
            else:
                x_bias = y_bias = 0
            line += get_char_3d(density, x_bias, y_bias)
        ascii_frame.append(line)
    return "\n".join(ascii_frame)

@app.route('/')
def index():
    return send_file('index.html')

@app.route('/api/convert', methods=['POST'])
def convert():
    data = request.json
    url = data.get('url')
    start = data.get('start', '').strip()
    end = data.get('end', '').strip()
    block_w = int(data.get('block_w', 2))
    block_h = int(data.get('block_h', 4))
    target_h = int(data.get('target_h', 40))
    aspect_ratio = float(data.get('aspect_ratio', 1.777))
    reprocess_only = data.get('reprocess_only', False)
    export_only = data.get('export_only', False)
    
    def generate():
        session_id = str(uuid.uuid4())[:8]
        try:
            fps = 10
            if not reprocess_only and not export_only:
                yield json.dumps({"step": "init", "status": "Cleaning workspace...", "total_progress": 5}) + "\n"
                for f in os.listdir('static/frames'): 
                    try: os.remove(os.path.join('static/frames', f))
                    except: pass

                yield json.dumps({"step": "init", "status": "Preparing download...", "total_progress": 10}) + "\n"
                video_template = f'temp_video_{session_id}.%(ext)s'
                opts = {
                    'format': 'bestvideo[ext=mp4]+bestaudio[ext=m4a]/mp4',
                    'outtmpl': video_template,
                    'quiet': True,
                    'no_warnings': True,
                }
                if start and end: 
                    opts['download_ranges'] = yt_dlp.utils.download_range_func(None, [(start, end)])
                    opts['force_keyframes_at_cuts'] = True

                with yt_dlp.YoutubeDL(opts) as ydl: 
                    ydl.download([url])
                
                downloaded_files = glob.glob(f"temp_video_{session_id}.*")
                if not downloaded_files: raise Exception("Failed to download video.")
                video_file = downloaded_files[0]
                    
                yield json.dumps({"step": "audio", "status": "Extracting audio...", "total_progress": 20}) + "\n"
                subprocess.run(['ffmpeg', '-y', '-i', video_file, '-q:a', '0', '-map', 'a', 'static/audio/track.mp3'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                
                yield json.dumps({"step": "frames", "status": "Extracting frames...", "total_progress": 30}) + "\n"
                subprocess.run(['ffmpeg', '-y', '-i', video_file, '-vf', f'fps={fps}', 'static/frames/frame_%04d.jpg'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                
                try: os.remove(video_file)
                except: pass
            
            frames = sorted([f for f in os.listdir('static/frames') if f.endswith('.jpg')])
            if not frames: raise Exception("No frames found.")
            total_frames = len(frames)
            ascii_sequence = []
            
            for i, frame in enumerate(frames):
                ascii_sequence.append(image_to_ascii_3d(f'static/frames/{frame}', target_h=target_h, aspect_ratio=aspect_ratio, block_w=block_w, block_h=block_h))
                if (not reprocess_only and not export_only) or i % 10 == 0:
                    current_progress = 30 + int((i + 1) / total_frames * 40)
                    yield json.dumps({"step": "converting", "status": f"ASCII mapping: {i+1}/{total_frames}...", "total_progress": current_progress}) + "\n"
            
            output_video = None
            if export_only:
                yield json.dumps({"step": "exporting", "status": "Generating 1080P ASCII video...", "total_progress": 75}) + "\n"
                output_video = 'static/rendered/output_1080p.mp4'
                render_dir = 'static/rendered/temp_frames'
                os.makedirs(render_dir, exist_ok=True)
                for f in os.listdir(render_dir): 
                    try: os.remove(os.path.join(render_dir, f))
                    except: pass
                    
                font_path = "/usr/share/fonts/truetype/freefont/FreeMono.ttf"
                if not os.path.exists(font_path): font_path = "/usr/share/fonts/truetype/ubuntu/UbuntuMono-R.ttf"
                
                WIDTH, HEIGHT = 1920, 1080
                for i, ascii_text in enumerate(ascii_sequence):
                    img = Image.new('RGB', (WIDTH, HEIGHT), color=(0, 0, 0))
                    draw = ImageDraw.Draw(img)
                    lines = ascii_text.split('\n')
                    num_lines, chars_per_line = len(lines), len(lines[0]) if lines else 1
                    font_size_w = (WIDTH * 0.95 / chars_per_line) / 0.6
                    font_size_h = HEIGHT * 0.95 / num_lines
                    font_size = int(min(font_size_w, font_size_h))
                    if font_size < 1: font_size = 1
                    font = ImageFont.truetype(font_path, font_size)
                    try:
                        bbox = draw.multiline_textbbox((0, 0), ascii_text, font=font)
                        text_w, text_h = bbox[2] - bbox[0], bbox[3] - bbox[1]
                    except AttributeError: text_w, text_h = draw.multiline_textsize(ascii_text, font=font)
                    draw.multiline_text(((WIDTH - text_w) // 2, (HEIGHT - text_h) // 2), ascii_text, font=font, fill=(255, 255, 255), align="center")
                    img.save(os.path.join(render_dir, f'frame_{i:04d}.png'))
                    if i % 10 == 0: yield json.dumps({"step": "exporting", "status": f"Rendering 1080P: {i+1}/{total_frames}...", "total_progress": 75 + int((i+1)/total_frames*20)}) + "\n"
                
                subprocess.run(['ffmpeg', '-y', '-framerate', str(fps), '-i', f'{render_dir}/frame_%04d.png', '-i', 'static/audio/track.mp3', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-shortest', output_video], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                
            yield json.dumps({
                "step": "done", 
                "status": "Ready!", 
                "total_progress": 100,
                "audio_url": "/static/audio/track.mp3",
                "video_url": ("/" + output_video) if output_video else None,
                "ascii_frames": ascii_sequence if not export_only else [],
                "fps": fps
            }) + "\n"
        except Exception as e: 
            yield json.dumps({"step": "error", "status": f"ERROR: {str(e)}", "total_progress": 0}) + "\n"
        finally:
            for f in glob.glob(f"temp_video_{session_id}.*"):
                try: os.remove(f)
                except: pass

    return Response(stream_with_context(generate()), mimetype='application/x-ndjson')

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000)
