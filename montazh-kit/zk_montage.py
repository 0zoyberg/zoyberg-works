"""zk_montage.py - Zoyberg duel montage: two zk_camrig renders side by side,
motion-design layer (labels, live counters, stage chip, focus brackets, 360 dial,
punch zooms, final stat cards) and a synthesized sound track (clicks on every
piece, whooshes on camera moves, riser + impact on the finale, soft pad bed).

python3 zk_montage.py --left SRC --left-events events.json --left-label "FABLE 5.2" \
    --left-stats "lines=1864,min=52,usd=35" --right ... --out duel.mp4 [--stages stages.json]
SRC = cine.mp4 (from zk_camrig) or a folder of still_XXXX.png proxy frames.
"""
import argparse, json, os, glob, re, subprocess, math, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ap = argparse.ArgumentParser()
for side in ('left', 'right'):
    ap.add_argument(f'--{side}', required=True)
    ap.add_argument(f'--{side}-events', required=True)
    ap.add_argument(f'--{side}-label', required=True)
    ap.add_argument(f'--{side}-stats', default='')
ap.add_argument('--stages', default='', help='json list of stage names, index = stage number')
ap.add_argument('--title', default='SAME PROMPT')
ap.add_argument('--out', required=True)
ap.add_argument('--fps', type=int, default=30)
ap.add_argument('--crf', type=int, default=17)
ap.add_argument('--max-frames', type=int, default=0)
A = ap.parse_args()

W, H = 1080, 1350
CW = W // 2
FPS = A.fps
SR = 48000

FONT_DIRS = ['/usr/share/fonts/opentype/inter/', '/Library/Fonts/', '/System/Library/Fonts/Supplemental/']


def font(name, size):
    for d in FONT_DIRS:
        p = os.path.join(d, name)
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    mac = '/System/Library/Fonts/Supplemental/Arial Bold.ttf'
    if os.path.exists(mac):
        return ImageFont.truetype(mac, size)
    return ImageFont.truetype('DejaVuSans-Bold.ttf', size)


F_PILL = font('Inter-Bold.otf', 26)
F_SMALL = font('Inter-SemiBold.otf', 19)
F_MONO = font('Inter-Bold.otf', 30)
F_BIG = font('InterDisplay-Bold.otf', 76)
F_MID = font('Inter-SemiBold.otf', 24)
F_TITLE = font('InterDisplay-Bold.otf', 40)

STAGES = json.load(open(A.stages)) if A.stages else []


def parse_stats(s):
    d = {}
    for kv in s.split(','):
        if '=' in kv:
            k, v = kv.split('=', 1)
            d[k.strip()] = float(v)
    return d


class Source:
    def __init__(self, src):
        self.dir = os.path.isdir(src)
        if self.dir:
            fs = glob.glob(os.path.join(src, 'still_*.png'))
            self.frames = sorted((int(re.findall(r'(\d+)', os.path.basename(f))[0]), f) for f in fs)
            self.idx = [n for n, _ in self.frames]
            self.cache = (None, None)
        else:
            self.proc = subprocess.Popen(
                ['ffmpeg', '-v', 'error', '-i', src, '-vf', f'scale={CW}:{H}:flags=lanczos',
                 '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], stdout=subprocess.PIPE)
            self.last = None

    def get(self, f):
        if self.dir:
            import bisect
            i = max(0, bisect.bisect_right(self.idx, f) - 1)
            n, path = self.frames[i]
            if self.cache[0] != n:
                im = Image.open(path).convert('RGB').resize((CW, H), Image.LANCZOS)
                self.cache = (n, im)
            return self.cache[1].copy()
        buf = self.proc.stdout.read(CW * H * 3)
        if len(buf) == CW * H * 3:
            self.last = Image.frombuffer('RGB', (CW, H), buf, 'raw', 'RGB', 0, 1).copy()
        return self.last.copy()


sides = []
for side in ('left', 'right'):
    ev = json.load(open(getattr(A, f'{side}_events')))
    sides.append({
        'src': Source(getattr(A, side)), 'ev': ev,
        'label': getattr(A, f'{side}_label'), 'stats': parse_stats(getattr(A, f'{side}_stats')),
    })

EV = sides[0]['ev']
NF = EV['frames']
if A.max_frames:
    NF = min(NF, A.max_frames)
seg = {s['name']: (s['start'], s['end']) for s in EV['segments']}


def ease(x):
    x = min(1, max(0, x))
    return 1 - (1 - x) ** 3


def tick_state(ev, f):
    shown, stage = 0, ev['ticks'][0]['stage'] if ev['ticks'] else 0
    for t in ev['ticks']:
        if t['frame'] <= f:
            shown += t['count']; stage = t['stage']
        else:
            break
    return shown, stage


def pill(d, x, y, text, fnt, fg=(15, 15, 15), bg=(255, 255, 255), pad=(16, 8), anchor='mm', alpha=255):
    tw = d.textlength(text, font=fnt)
    asc, desc = fnt.getmetrics()
    h = asc + desc
    w = tw + 2 * pad[0]
    hh = h + 2 * pad[1]
    if anchor == 'mm':
        x0, y0 = x - w / 2, y - hh / 2
    else:
        x0, y0 = x, y
    d.rounded_rectangle([x0, y0, x0 + w, y0 + hh], radius=hh / 2, fill=bg + (alpha,))
    d.text((x0 + pad[0], y0 + pad[1]), text, font=fnt, fill=fg + (alpha,))
    return w, hh


def brackets(d, cx, cy, size, col=(255, 255, 255, 230), lw=3, L=0.28):
    s = size / 2
    l = size * L
    for sx in (-1, 1):
        for sy in (-1, 1):
            x, y = cx + sx * s, cy + sy * s
            d.line([(x, y), (x - sx * l, y)], fill=col, width=lw)
            d.line([(x, y), (x, y - sy * l)], fill=col, width=lw)


def fmt(v, kind):
    if kind == 'usd':
        return f'${v:,.0f}'
    if kind == 'min':
        return f'{int(v)} min'
    return f'{int(v):,}'


# punch-zoom moments (frame -> strength)
punch = {seg['push_face'][0]: 0.035, seg['to_torch'][0]: 0.025, seg['orbit360'][0]: 0.02,
         seg['crane_dusk'][0] + 2 * FPS: 0.06}


def punch_scale(f):
    s = 1.0
    for f0, k in punch.items():
        if 0 <= f - f0 < 8:
            s += k * (1 - (f - f0) / 8) ** 2
    return s


FINALE = seg['crane_dusk'][0] + 2 * FPS   # stat cards slam in
KEYS = [('lines', 'LINES OF CODE'), ('min', 'TIME'), ('usd', 'COST')]

ff = subprocess.Popen(['ffmpeg', '-y', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}',
                       '-r', str(FPS), '-i', '-', '-c:v', 'libx264', '-preset', 'medium', '-crf', str(A.crf),
                       '-pix_fmt', 'yuv420p', A.out + '.video.mp4'], stdin=subprocess.PIPE)

for f in range(NF):
    canvas = Image.new('RGB', (W, H))
    for i, sd in enumerate(sides):
        im = sd['src'].get(f)
        # per-column overlay
        ov = Image.new('RGBA', (CW, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(ov)
        ev = sd['ev']
        # top gradient for legibility
        # model pill
        pill(d, CW / 2, 70, sd['label'], F_PILL)
        # build counters (during build): pieces + lines ticking up
        shown, stage = tick_state(ev, f)
        total = max(1, ev['pieces'])
        frac = shown / total
        if f < seg['push_face'][0] + FPS:
            a = 255 if f < seg['push_face'][0] else int(255 * (1 - (f - seg['push_face'][0]) / FPS))
            name = STAGES[stage] if stage < len(STAGES) else f'STAGE {stage:02d}'
            pill(d, CW / 2, 122, f'{stage:02d}  {name}', F_SMALL, fg=(255, 255, 255), bg=(20, 20, 20), alpha=int(a * 0.85))
            lines = sd['stats'].get('lines', 0) * frac
            txt = f'{shown:,} pieces'
            if lines:
                txt += f'  ·  {int(lines):,} lines'
            pill(d, CW / 2, H - 70, txt, F_SMALL, fg=(255, 255, 255), bg=(20, 20, 20), alpha=int(a * 0.85))
        # focus brackets on face / torch
        fs = ev['focus_screen'][min(f, len(ev['focus_screen']) - 1)]
        for (s0, s1, key, lab) in ((seg['push_face'][0], seg['to_torch'][0] + 10, 0, 'FACE'),
                                   (seg['to_torch'][0] + 20, seg['pull_back'][0] + 15, 2, 'TORCH')):
            if s0 <= f < s1:
                u = (f - s0) / (s1 - s0)
                a = int(255 * min(1, u * 6, (1 - u) * 6))
                x, y = fs[key] * CW, fs[key + 1] * H
                if 0 < x < CW and 0 < y < H:
                    size = 300 - 90 * ease(u * 1.5)
                    brackets(d, x, y, size, col=(255, 255, 255, a))
                    d.text((x - size / 2, y + size / 2 + 8), lab, font=F_SMALL, fill=(255, 255, 255, a))
        # 360 dial
        o0, o1 = seg['orbit360']
        if o0 <= f < o1 + 10:
            u = min(1, (f - o0) / (o1 - o0))
            a = int(255 * min(1, (f - o0) / 8, (o1 + 10 - f) / 10))
            cx, cy, r = CW - 70, H - 90, 34
            d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=(255, 255, 255, a // 2), width=3)
            d.arc([cx - r, cy - r, cx + r, cy + r], -90, -90 + 360 * u, fill=(255, 255, 255, a), width=5)
            d.text((cx, cy), f'{int(360 * u)}°', font=F_SMALL, fill=(255, 255, 255, a), anchor='mm')
        # finale stat cards
        if f >= FINALE:
            for k, (key, lab) in enumerate(KEYS):
                if key not in sd['stats']:
                    continue
                fk = FINALE + k * 9
                if f < fk:
                    continue
                u = (f - fk) / 7
                sc_ = 1 + 0.6 * max(0, 1 - u) ** 2
                a = int(255 * min(1, u * 1.5))
                y = H * 0.36 + k * 150
                val = sd['stats'][key] * min(1, ease((f - fk) / 12))
                txt = fmt(val, key)
                fnt = font('InterDisplay-Bold.otf', int(76 * sc_))
                d.text((CW / 2 + 2, y + 3), txt, font=fnt, fill=(0, 0, 0, a // 2), anchor='mm')
                d.text((CW / 2, y), txt, font=fnt, fill=(255, 255, 255, a), anchor='mm')
                d.text((CW / 2, y + 52), lab, font=F_SMALL, fill=(255, 255, 255, int(a * 0.8)), anchor='mm')
        if f >= FINALE:   # darken behind cards
            dark = Image.new('RGBA', (CW, H), (0, 0, 0, int(110 * min(1, (f - FINALE) / 8))))
            im = Image.alpha_composite(im.convert('RGBA'), dark).convert('RGB')
        im = Image.alpha_composite(im.convert('RGBA'), ov).convert('RGB')
        canvas.paste(im, (i * CW, 0))
    d = ImageDraw.Draw(canvas)
    d.rectangle([CW - 2, 0, CW + 1, H], fill=(10, 10, 10))
    # opening title
    if f < 2 * FPS:
        a = min(1, (2 * FPS - f) / 10)
        ov = Image.new('RGBA', (W, H), (0, 0, 0, 0))
        dd = ImageDraw.Draw(ov)
        pill(dd, W / 2, 190, A.title, F_TITLE, alpha=int(255 * a), pad=(26, 12))
        canvas = Image.alpha_composite(canvas.convert('RGBA'), ov).convert('RGB')
    s = punch_scale(f)
    if s > 1.0001:
        cw, ch = int(W / s), int(H / s)
        canvas = canvas.crop(((W - cw) // 2, (H - ch) // 2, (W - cw) // 2 + cw, (H - ch) // 2 + ch)).resize((W, H), Image.BILINEAR)
    ff.stdin.write(canvas.tobytes())
    if f % 150 == 0:
        print('frame', f, flush=True)
ff.stdin.close(); ff.wait()

# ------------------------------------------------------------------ sound
N = int(NF / FPS * SR) + SR
L = np.zeros(N); R = np.zeros(N)
rng = np.random.default_rng(7)


def add(buf, start_s, sig, gain=1.0):
    i = int(start_s * SR)
    if i >= N:
        return
    n = min(len(sig), N - i)
    buf[i:i + n] += sig[:n] * gain


def click(pitch=2400, dur=0.07):
    t = np.arange(int(dur * SR)) / SR
    env = np.exp(-t * 90)
    s = np.sin(2 * np.pi * pitch * t) * env * 0.5
    s += rng.standard_normal(len(t)) * np.exp(-t * 400) * 0.35
    return s


def whoosh(dur=1.1, up=True):
    n = int(dur * SR)
    noise = rng.standard_normal(n)
    t = np.linspace(0, 1, n)
    env = np.sin(np.pi * t) ** 2
    # moving one-pole lowpass
    out = np.zeros(n); y = 0.0
    for k in range(n):
        c = 0.02 + 0.25 * (t[k] if up else 1 - t[k])
        y += c * (noise[k] - y); out[k] = y
    return out * env * 1.6


def impact():
    t = np.arange(int(2.2 * SR)) / SR
    f0 = 55 * np.exp(-t * 1.5) + 35
    s = np.sin(2 * np.pi * np.cumsum(f0) / SR) * np.exp(-t * 2.2)
    s += rng.standard_normal(len(t)) * np.exp(-t * 18) * 0.5
    return s * 0.9


def riser(dur=2.0):
    n = int(dur * SR); t = np.arange(n) / SR
    f = 200 + 1400 * (t / dur) ** 2
    s = np.sin(2 * np.pi * np.cumsum(f) / SR) * 0.15 + rng.standard_normal(n) * 0.12
    return s * (t / dur) ** 2


# clicks per tick, panned to each side
for i, sd in enumerate(sides):
    for k, t in enumerate(sd['ev']['ticks']):
        p = 1800 + 900 * (t['stage'] % 5) / 5 + rng.uniform(-150, 150)
        c = click(p)
        g = 0.32
        add(L, t['frame'] / FPS + 0.004 * i, c, g * (0.85 if i == 0 else 0.35))
        add(R, t['frame'] / FPS + 0.004 * i, c, g * (0.35 if i == 0 else 0.85))
# whooshes on camera moves
for name in ('push_face', 'to_torch', 'pull_back', 'orbit360', 'crane_dusk'):
    s0 = seg[name][0] / FPS
    w = whoosh(1.2 if name != 'orbit360' else 1.6, up=name != 'pull_back')
    add(L, s0 - 0.35, w, 0.5); add(R, s0 - 0.3, w, 0.5)
# orbit: soft tick every 30 degrees
o0, o1 = seg['orbit360']
for k in range(1, 12):
    tt = (o0 + (o1 - o0) * k / 12) / FPS
    c = click(900, 0.12)
    add(L, tt, c, 0.12); add(R, tt, c, 0.12)
# finale
add(L, FINALE / FPS - 2.0, riser(), 0.8); add(R, FINALE / FPS - 2.0, riser(), 0.8)
for k in range(3):
    im_ = impact() * (1.0 if k == 0 else 0.45)
    add(L, (FINALE + k * 9) / FPS, im_, 0.9); add(R, (FINALE + k * 9) / FPS, im_, 0.9)
# pad bed (A minor-ish, slow swell)
t = np.arange(N) / SR
pad = np.zeros(N)
for fq in (110, 164.8, 220, 261.6):
    pad += np.sin(2 * np.pi * fq * t + rng.uniform(0, 6)) * (0.5 + 0.5 * np.sin(2 * np.pi * 0.07 * t + fq))
env = np.clip(t / 3, 0, 1) * np.clip((NF / FPS + 0.5 - t) / 2, 0, 1)
pad *= env * 0.035
L += pad; R += pad
mx = max(np.abs(L).max(), np.abs(R).max(), 1e-6)
st = (np.stack([L, R], 1) / mx * 0.89 * 32767).astype(np.int16)
with wave.open(A.out + '.wav', 'wb') as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(st.tobytes())

subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', A.out + '.video.mp4', '-i', A.out + '.wav',
                '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k', '-shortest', A.out], check=True)
os.remove(A.out + '.video.mp4')
print('done', A.out)
