import os
import subprocess
import json
import glob
import math
import colorsys
from flask import Flask, request, send_file, Response, stream_with_context
import yt_dlp
from PIL import Image, ImageDraw, ImageFont
import numpy as np
from scipy.fft import dctn
import cv2

app = Flask(__name__, static_folder='static')
os.makedirs('static/audio', exist_ok=True)
os.makedirs('static/frames', exist_ok=True)

# ============================================================
# Shared utilities
# ============================================================
def convolve2d(image, kernel):
    kh, kw = kernel.shape
    ph, pw = kh // 2, kw // 2
    padded = np.pad(image, ((ph, ph), (pw, pw)), mode='edge')
    h, w = image.shape
    result = np.zeros_like(image, dtype=np.float64)
    for i in range(kh):
        for j in range(kw):
            result += padded[i:i+h, j:j+w] * kernel[i, j]
    return result

def qangle4(a):
    deg = math.degrees(a) % 180
    if deg < 22.5 or deg >= 157.5: return 0
    elif deg < 67.5: return 1
    elif deg < 112.5: return 2
    else: return 3

SOBEL_X = np.array([[-1, 0, 1], [-2, 0, 2], [-1, 0, 1]], dtype=np.float64)
SOBEL_Y = np.array([[-1, -2, -1], [0, 0, 0], [1, 2, 1]], dtype=np.float64)
SCHARR_X = np.array([[-3, 0, 3], [-10, 0, 10], [-3, 0, 3]], dtype=np.float64)
SCHARR_Y = np.array([[-3, -10, -3], [0, 0, 0], [3, 10, 3]], dtype=np.float64)

# ============================================================
# A: Sobel Edge Detection
# ============================================================
A_DENSITY = ' .:-=+*#%@'
A_DIR_MED = {0: '-', 1: '/', 2: '|', 3: '\\'}
A_DIR_HEAVY = {0: '#', 1: '%', 2: 'M', 3: 'W'}

def convert_a(gray, w, h):
    gx, gy = convolve2d(gray, SOBEL_X), convolve2d(gray, SOBEL_Y)
    mag = np.sqrt(gx**2 + gy**2); ang = np.arctan2(gy, gx)
    mm = mag.max() if mag.max() > 0 else 1.0
    lines = []
    for y in range(h):
        line = ""
        for x in range(w):
            m = mag[y,x]/mm; b = gray[y,x]/255.0; d = qangle4(ang[y,x])
            if m < 0.1: line += A_DENSITY[int(b*(len(A_DENSITY)-1))]
            elif m < 0.35: line += A_DIR_MED[d]
            else: line += A_DIR_HEAVY[d]
        lines.append(line)
    return "\n".join(lines)

# ============================================================
# B: DCT Frequency-Domain
# ============================================================
B_SMOOTH = ' .oO0'; B_TEXTURE = '#%&$WM'; B_HORIZ = '=-~'; B_VERT = '|!I'

def convert_b(gray, w, h):
    bs, ch = 8, 14
    img = Image.fromarray(gray.astype(np.uint8)).resize((w*bs, h*ch))
    px = np.array(img, dtype=np.float64)
    lines = []
    for row in range(h):
        line = ""
        for col in range(w):
            y0, x0 = row*ch, col*bs
            block = px[y0:y0+ch, x0:x0+bs]
            if block.size == 0: line += ' '; continue
            if block.shape[0] < ch or block.shape[1] < bs:
                p = np.zeros((ch, bs)); p[:block.shape[0],:block.shape[1]] = block; block = p
            dct = dctn(block, type=2, norm='ortho')
            bri = max(0.0, min(1.0, dct[0,0]/(math.sqrt(ch*bs)*255)))
            mid = max(1, min(ch, bs)//3)
            le = np.sum(dct[0:mid,0:mid]**2)-dct[0,0]**2; he = np.sum(dct[mid:,mid:]**2)
            hoe = np.sum(dct[0:mid,mid:]**2); ve = np.sum(dct[mid:,0:mid]**2)
            tot = le+he+hoe+ve
            if tot < 100: line += B_SMOOTH[int(bri*(len(B_SMOOTH)-1))]
            else:
                e = {'s':le,'t':he,'h':hoe,'v':ve}; dm = max(e, key=e.get)
                if dm=='s': line += B_SMOOTH[int(bri*(len(B_SMOOTH)-1))]
                elif dm=='t': line += B_TEXTURE[int(bri*(len(B_TEXTURE)-1))]
                elif dm=='h': line += B_HORIZ[int(bri*(len(B_HORIZ)-1))]
                else: line += B_VERT[int(bri*(len(B_VERT)-1))]
        lines.append(line)
    return "\n".join(lines)

# ============================================================
# C: Floyd-Steinberg Dithering
# ============================================================
C_PAL = " .:-=+oO#@"
def _cal():
    densities = []
    font = ImageFont.load_default()
    for ch in C_PAL:
        img = Image.new('L', (10, 16), 0)
        ImageDraw.Draw(img).text((1, 1), ch, fill=255, font=font)
        densities.append(np.array(img).sum() / (np.array(img).size * 255.0))
    arr = np.array(densities)
    if arr.max() > arr.min(): arr = (arr - arr.min()) / (arr.max() - arr.min()) * 255
    else: arr = np.linspace(0, 255, len(C_PAL))
    return arr.astype(np.float64)
C_DENS = _cal()

def convert_c(gray, w, h):
    px = gray.copy().astype(np.float64)
    lines = []
    for y in range(h):
        line = ""
        for x in range(w):
            val = max(0.0, min(255.0, px[y,x]))
            idx = np.argmin(np.abs(C_DENS - val)); line += C_PAL[idx]
            err = val - C_DENS[idx]
            if x+1 < w: px[y,x+1] += err*7/16
            if y+1 < h:
                if x-1 >= 0: px[y+1,x-1] += err*3/16
                px[y+1,x] += err*5/16
                if x+1 < w: px[y+1,x+1] += err*1/16
        lines.append(line)
    return "\n".join(lines)

# ============================================================
# D: Optical Flow
# ============================================================
D_DENSITY = ' .:-=+o0O#@'
D_MOTION = {0: '>', 1: '/', 2: '^', 3: '\\', 4: '<', 5: '/', 6: 'v', 7: '\\'}

def convert_d(curr, prev, w, h):
    if prev is None:
        lines = []
        for y in range(h):
            line = ""
            for x in range(w): line += D_DENSITY[int(curr[y,x]/255.0*(len(D_DENSITY)-1))]
            lines.append(line)
        return "\n".join(lines)
    flow = cv2.calcOpticalFlowFarneback(prev, curr, None, 0.5, 3, 15, 3, 5, 1.2, 0)
    fm = np.sqrt(flow[:,:,0]**2+flow[:,:,1]**2); fa = np.arctan2(flow[:,:,1], flow[:,:,0])
    mx = fm.max() if fm.max() > 0 else 1.0
    lines = []
    for y in range(h):
        line = ""
        for x in range(w):
            b = curr[y,x]/255.0; mn = fm[y,x]/mx
            if mn < 0.1: line += D_DENSITY[int(b*(len(D_DENSITY)-1))]
            elif mn < 0.4:
                deg = math.degrees(fa[y,x]) % 360
                line += D_MOTION[int((deg+22.5)/45) % 8]
            else: line += ['~','=','-'][int(b*2)]
        lines.append(line)
    return "\n".join(lines)

# ============================================================
# E: HSV Color (returns colored data)
# ============================================================
E_SAT_S = '.->+O'; E_SAT_D = '%$&#@'

def convert_e(rgb, w, h):
    px = rgb.astype(np.float64) / 255.0
    lines = []
    for y in range(h):
        row = []
        for x in range(w):
            r, g, b = px[y, x]
            hu, s, v = colorsys.rgb_to_hsv(r, g, b)
            if s < 0.2: char = E_SAT_S[int(v*(len(E_SAT_S)-1))]
            else: char = E_SAT_D[int(v*(len(E_SAT_D)-1))]
            cr, cg, cb = colorsys.hsv_to_rgb(hu, s, max(0.3, v))
            row.append({"char": char, "color": f"#{int(cr*255):02x}{int(cg*255):02x}{int(cb*255):02x}"})
        lines.append(row)
    return lines

# ============================================================
# F: SSIM Codebook
# ============================================================
F_CW, F_CH = 8, 12; F_PR = [chr(i) for i in range(32, 127)]
def _bcb():
    patches = []; font = ImageFont.load_default()
    for ch in F_PR:
        img = Image.new('L', (F_CW, F_CH), 0)
        ImageDraw.Draw(img).text((0, 0), ch, fill=255, font=font)
        patches.append(np.array(img, dtype=np.float64) / 255.0)
    return np.array(patches)
F_CB = _bcb(); F_CBM = F_CB.mean(axis=(1,2)); F_CBV = F_CB.var(axis=(1,2))

def convert_f(gray, w, h):
    img = Image.fromarray(gray.astype(np.uint8)).resize((w*F_CW, h*F_CH))
    px = np.array(img, dtype=np.float64); C1, C2 = 0.01**2, 0.03**2
    lines = []
    for row in range(h):
        line = ""
        for col in range(w):
            y0, x0 = row*F_CH, col*F_CW
            patch = px[y0:y0+F_CH, x0:x0+F_CW]
            if patch.shape != (F_CH, F_CW):
                p = np.zeros((F_CH, F_CW)); sh, sw = min(patch.shape[0],F_CH), min(patch.shape[1],F_CW)
                p[:sh,:sw] = patch[:sh,:sw]; patch = p
            src = patch/255.0; mu, var = src.mean(), src.var()
            lum = (2*mu*F_CBM+C1)/(mu**2+F_CBM**2+C1)
            con = (2*np.sqrt(var)*np.sqrt(F_CBV)+C2)/(var+F_CBV+C2)
            cov = np.array([(src*F_CB[i]).mean()-mu*F_CBM[i] for i in range(len(F_CB))])
            stru = (cov+C2/2)/(np.sqrt(var)*np.sqrt(F_CBV)+C2/2)
            line += F_PR[np.argmax(lum*con*stru)]
        lines.append(line)
    return "\n".join(lines)

# ============================================================
# G: Entropy
# ============================================================
G_MAP = {(0,0):' ',(0,1):'.',(0,2):'o',(0,3):'O',(0,4):'0',
         (1,0):'.',(1,1):':',(1,2):'+',(1,3):'=',(1,4):'*',
         (2,0):';',(2,1):'#',(2,2):'%',(2,3):'$',(2,4):'@'}

def convert_g(gray, w, h):
    lines = []
    for y in range(h):
        line = ""
        for x in range(w):
            y0, y1 = max(0,y-1), min(h,y+2); x0, x1 = max(0,x-1), min(w,x+2)
            block = gray[y0:y1, x0:x1].flatten().astype(np.int32)
            bins = block // 16; counts = np.bincount(bins, minlength=16)
            probs = counts/counts.sum(); probs = probs[probs>0]
            entropy = -np.sum(probs*np.log2(probs))/4.0
            if entropy < 0.3: el = 0
            elif entropy < 0.65: el = 1
            else: el = 2
            bl = min(4, int(gray[y,x]/255.0*5))
            line += G_MAP.get((el, bl), '.')
        lines.append(line)
    return "\n".join(lines)

# ============================================================
# H: Contour Tracing
# ============================================================
H_FILL = ' .:`'; H_TANG = {0: '-', 1: '/', 2: '|', 3: '\\'}

def convert_h(gray_full, w, h):
    u8 = gray_full.astype(np.uint8)
    blurred = cv2.GaussianBlur(u8, (5,5), 0)
    thresh = cv2.adaptiveThreshold(blurred, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 11, 2)
    contours, _ = cv2.findContours(thresh, cv2.RETR_LIST, cv2.CHAIN_APPROX_NONE)
    small = cv2.resize(u8, (w, h))
    cell_h, cell_w = max(1, u8.shape[0]//h), max(1, u8.shape[1]//w)
    grid = [[H_FILL[min(len(H_FILL)-1, int(small[y,x]/255.0*len(H_FILL)))] for x in range(w)] for y in range(h)]
    for c in contours:
        if len(c) < 3: continue
        pts = c.squeeze()
        if pts.ndim != 2: continue
        for k in range(len(pts)):
            gx, gy = int(pts[k][0]/cell_w), int(pts[k][1]/cell_h)
            if 0 <= gx < w and 0 <= gy < h:
                pk, nk = (k-1)%len(pts), (k+1)%len(pts)
                dx, dy = float(pts[nk][0]-pts[pk][0]), float(pts[nk][1]-pts[pk][1])
                if abs(dx)<0.01 and abs(dy)<0.01: grid[gy][gx]='*'
                else:
                    deg = math.degrees(math.atan2(dy,dx)) % 180
                    if deg<22.5 or deg>=157.5: d=0
                    elif deg<67.5: d=1
                    elif deg<112.5: d=2
                    else: d=3
                    grid[gy][gx] = H_TANG[d]
    return "\n".join("".join(row) for row in grid)

# ============================================================
# I: Multi-Scale Pyramid
# ============================================================
I_COARSE = ' .oO@'; I_MED = ' -+=*#'; I_FINE = ' .:;%$&WM@'

def _gb(img, sigma=2.0):
    sz = int(4*sigma+0.5)|1; x = np.arange(sz)-sz//2
    k = np.exp(-x**2/(2*sigma**2)); k /= k.sum()
    b = np.apply_along_axis(lambda r: np.convolve(r, k, mode='same'), 1, img)
    return np.apply_along_axis(lambda c: np.convolve(c, k, mode='same'), 0, b)

def convert_i(gray, w, h):
    g0 = gray.astype(np.float64); g1 = _gb(g0)[::2,::2]; g2 = _gb(g1)[::2,::2]
    H, W = gray.shape
    up1 = np.repeat(np.repeat(g1,2,0),2,1)[:H,:W]; lap0 = np.abs(g0-up1)
    gh1, gw1 = g1.shape; up2 = np.repeat(np.repeat(g2,2,0),2,1)[:gh1,:gw1]
    lap1 = np.abs(g1-up2); lap1f = np.repeat(np.repeat(lap1,2,0),2,1)[:H,:W]
    fm = lap0.max() if lap0.max()>0 else 1.0; mm = lap1f.max() if lap1f.max()>0 else 1.0
    lines = []
    for y in range(H):
        line = ""
        for x in range(W):
            b = gray[y,x]/255.0; fe = lap0[y,x]/fm; me = lap1f[y,x]/mm
            ch = I_COARSE[int(b*(len(I_COARSE)-1))]
            if me > 0.15: ch = I_MED[int(b*(len(I_MED)-1))]
            if fe > 0.2: ch = I_FINE[int(b*(len(I_FINE)-1))]
            line += ch
        lines.append(line)
    return "\n".join(lines)

# ============================================================
# J: Gradient Field Vector
# ============================================================
J_FLAT = ' .oO@'
J_WEAK = {0:'~',1:',',2:':',3:'`'}; J_MOD = {0:'=',1:'/',2:'|',3:'\\'}; J_STRONG = {0:'#',1:'%',2:'M',3:'W'}

def convert_j(gray, w, h):
    gx, gy = convolve2d(gray, SCHARR_X), convolve2d(gray, SCHARR_Y)
    mag = np.sqrt(gx**2+gy**2); dirn = np.arctan2(gy, gx)
    mx = mag.max() if mag.max()>0 else 1.0
    coh = np.zeros_like(mag)
    for y in range(1,h-1):
        for x in range(1,w-1):
            cd = qangle4(dirn[y,x])
            nb = [qangle4(dirn[y-1,x]),qangle4(dirn[y+1,x]),qangle4(dirn[y,x-1]),qangle4(dirn[y,x+1])]
            coh[y,x] = sum(1 for n in nb if n==cd)/4.0
    lines = []
    for y in range(h):
        line = ""
        for x in range(w):
            b = gray[y,x]/255.0; mn = mag[y,x]/mx; d = qangle4(dirn[y,x])
            if mn>0.05 and coh[y,x]<0.25: line += J_FLAT[int(b*(len(J_FLAT)-1))]
            elif mn<0.05: line += J_FLAT[int(b*(len(J_FLAT)-1))]
            elif mn<0.15: line += J_WEAK[d]
            elif mn<0.4: line += J_MOD[d]
            elif mn<0.7: line += J_STRONG[d]
            else: line += '@'
        lines.append(line)
    return "\n".join(lines)

# ============================================================
# Variant registry
# ============================================================
VARIANTS = [
    {"id": "a", "name": "Sobel Edge Detection", "technique": "Sobel filters + directional strokes", "dep": "NumPy"},
    {"id": "b", "name": "DCT Frequency-Domain", "technique": "DCT block frequency analysis", "dep": "SciPy"},
    {"id": "c", "name": "Floyd-Steinberg Dithering", "technique": "Error-diffusion dithering", "dep": "Pillow"},
    {"id": "d", "name": "Optical Flow Motion", "technique": "Farneback optical flow", "dep": "OpenCV"},
    {"id": "e", "name": "HSV Color-Channel", "technique": "HSV color mapping + colored output", "dep": "colorsys"},
    {"id": "f", "name": "Patch Codebook (SSIM)", "technique": "SSIM patch matching", "dep": "Pillow + NumPy"},
    {"id": "g", "name": "Local Entropy Texture", "technique": "Shannon entropy texture mapping", "dep": "NumPy"},
    {"id": "h", "name": "Contour Tracing Strokes", "technique": "Adaptive threshold contour tracing", "dep": "OpenCV"},
    {"id": "i", "name": "Multi-Scale Pyramid", "technique": "Gaussian/Laplacian pyramid", "dep": "NumPy"},
    {"id": "j", "name": "Gradient Field Vector", "technique": "Scharr gradient + coherence filter", "dep": "NumPy"},
]


def convert_frame_all(frame_path, prev_gray, width=80):
    img_color = cv2.imread(frame_path)
    img_gray_full = cv2.cvtColor(img_color, cv2.COLOR_BGR2GRAY)
    ar = img_gray_full.shape[0] / img_gray_full.shape[1]
    h = int(ar * width * 0.5)
    gray = cv2.resize(img_gray_full, (width, h)).astype(np.float64)
    rgb = cv2.cvtColor(cv2.resize(img_color, (width, h)), cv2.COLOR_BGR2RGB)

    results = {}
    results['a'] = convert_a(gray, width, h)
    results['b'] = convert_b(gray, width, h)
    results['c'] = convert_c(gray, width, h)
    results['d'] = convert_d(gray.astype(np.uint8), prev_gray, width, h)
    results['e'] = convert_e(rgb, width, h)
    results['f'] = convert_f(gray, width, h)
    results['g'] = convert_g(gray, width, h)
    results['h'] = convert_h(img_gray_full, width, h)
    results['i'] = convert_i(gray, width, h)
    results['j'] = convert_j(gray, width, h)
    return results, gray.astype(np.uint8)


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
            for f in glob.glob("temp_video.*"): os.remove(f)
            for f in os.listdir('static/frames'): os.remove(os.path.join('static/frames', f))
            if os.path.exists('static/audio/track.mp3'): os.remove('static/audio/track.mp3')

            opts = {'format': 'best', 'outtmpl': 'temp_video.%(ext)s', 'quiet': True, 'force_keyframes_at_cuts': True}
            if start and end:
                opts['download_ranges'] = yt_dlp.utils.download_range_func(None, [(start, end)])
                yield json.dumps({"step": "download", "status": f"Downloading {start} to {end}...", "total_progress": 10}) + "\n"
            else:
                yield json.dumps({"step": "download", "status": "Downloading full video...", "total_progress": 10}) + "\n"

            with yt_dlp.YoutubeDL(opts) as ydl: ydl.download([url])
            downloaded_files = glob.glob("temp_video.*")
            if not downloaded_files: raise Exception("Failed to download video.")
            video_file = downloaded_files[0]

            yield json.dumps({"step": "audio", "status": "Extracting audio...", "total_progress": 25}) + "\n"
            subprocess.run(['ffmpeg', '-y', '-i', video_file, '-q:a', '0', '-map', 'a', 'static/audio/track.mp3'],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            yield json.dumps({"step": "frames", "status": "Extracting frames...", "total_progress": 35}) + "\n"
            fps = 10
            subprocess.run(['ffmpeg', '-y', '-i', video_file, '-vf', f'fps={fps}', 'static/frames/frame_%04d.jpg'],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

            frames = sorted([f for f in os.listdir('static/frames') if f.endswith('.jpg')])
            if not frames: raise Exception("Failed to extract frames.")
            total_frames = len(frames)
            all_sequences = {v['id']: [] for v in VARIANTS}
            prev_gray = None

            for i, frame in enumerate(frames):
                results, prev_gray = convert_frame_all(f'static/frames/{frame}', prev_gray)
                for vid, data in results.items():
                    all_sequences[vid].append(data)
                progress = 35 + int((i + 1) / total_frames * 60)
                yield json.dumps({"step": "converting", "status": f"Running 10 algorithms: Frame {i+1}/{total_frames}...", "total_progress": progress}) + "\n"

            yield json.dumps({
                "step": "done", "status": "Ready to play!", "total_progress": 100,
                "audio_url": "/static/audio/track.mp3",
                "sequences": all_sequences, "fps": fps, "variants": VARIANTS
            }) + "\n"
        except Exception as e:
            yield json.dumps({"step": "error", "status": f"ERROR: {str(e)}", "total_progress": 0}) + "\n"

    return Response(stream_with_context(generate()), mimetype='application/x-ndjson')


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000)
