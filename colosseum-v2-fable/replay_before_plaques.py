# Replay of the Colosseum build in one shot:
#   build (stages 1-9, intact amphitheatre) -> ruin pass (removed parts fall and crumble)
#   -> details -> stage -> full 360 degree orbit of the finished model.
# Uses the custom properties written by build.py: `stage`, `order`, `removed`.
#
#   /Applications/Blender.app/Contents/MacOS/Blender -b colosseum.blend -P replay.py
#   REPLAY_STRIDE=40        -> preview: render every 40th frame only, keep the frames, no video
#   REPLAY_FRAMES=310,330   -> preview: render just these frames

import bpy, math, os, re, shutil, subprocess, time
from mathutils import Vector

OUT = os.path.dirname(os.path.abspath(__file__))
STRIDE = int(os.environ.get("REPLAY_STRIDE", 1))
scene = bpy.context.scene

FPS = 30
STAGE_FRAMES = {1: 15, 2: 25, 3: 18, 4: 70, 5: 55, 6: 26, 7: 26, 8: 26, 9: 46,   # 9 includes a short hold on the intact building
                10: 84, 11: 36, 12: 45}
LABELS = {1: "01  plinth and plaza", 2: "02  hypogeum", 3: "03  foundation rings", 4: "04  inner rings and radial walls",
          5: "05  cavea", 6: "06  outer wall  storey 1", 7: "07  outer wall  storey 2", 8: "08  outer wall  storey 3",
          9: "09  attic", 10: "10  ruin pass", 11: "11  details", 12: "12  stage"}
ORBIT = 210               # frames of the closing 360 degree orbit
DROP_F, DROP_H = 6, 10.0  # building: each piece drops into place (frames, metres)
FALL_F = 13               # ruin: each removed piece falls, tilts and crumbles (frames)
CAM_AZ0, CAM_AZ1, CAM_EL, CAM_DIST, CAM_TGT = -128.0, -58.0, 33.0, 445.0, (0.0, -14.0, 0.0)

# ------------------------------------------------------------------ timeline
meshes = [o for o in scene.objects if o.type == 'MESH' and "stage" in o]
start, f = {}, 0
for s in sorted(STAGE_FRAMES):
    start[s] = f
    f += STAGE_FRAMES[s]
BUILD_END = f
TOTAL = BUILD_END + ORBIT
RUIN0, RUIN_N = start[10], STAGE_FRAMES[10]

appear, vanish, no_drop, swap = {}, {}, set(), set()
by_stage = {}
for o in meshes:
    by_stage.setdefault(int(o["stage"]), []).append(o)
for s, obs in by_stage.items():
    obs.sort(key=lambda o: o["order"])
    a0, span = start[s], STAGE_FRAMES[s] - DROP_F - 2
    if s == 9:
        span -= 20                                     # hold on the complete amphitheatre
    if s == 10:                                        # new ruin pieces land in the second half of the ruin pass
        a0, span = RUIN0 + 0.5 * RUIN_N, 0.5 * RUIN_N - DROP_F - 2
    for k, o in enumerate(obs):
        appear[o.name] = a0 + span * k / max(1, len(obs) - 1)
for o in by_stage.get(1, []):                          # the base board and plaza are there from the first frame
    if not o.name.startswith("plinth"):
        appear[o.name] = -100.0

# removed parts go in reverse build order (attic first), spread over the first 70 % of the ruin pass
removed = sorted((o for o in meshes if o.get("removed")), key=lambda o: -o["order"])
for k, o in enumerate(removed):
    vanish[o.name] = RUIN0 + 0.7 * (RUIN_N - FALL_F) * k / max(1, len(removed) - 1)
# a broken radial wall replaces its intact version on the same frame (swap, nothing falls)
rx = re.compile(r"radial_(?:ruin_)?([oi])\w*?_b(\d+)")
gone = {}
for o in removed:
    m = rx.match(o.name)
    if m:
        gone[(m.group(1), int(m.group(2)))] = o
for o in by_stage.get(10, []):
    m = rx.match(o.name) if o.name.startswith("radial_ruin") else None
    if m and (m.group(1), int(m.group(2))) in gone:
        old = gone[(m.group(1), int(m.group(2)))]
        appear[o.name] = vanish[old.name]
        no_drop.add(o.name)
        swap.add(old.name)

base = {o.name: (o.location.copy(), o.rotation_euler.copy(), o.scale.copy()) for o in meshes}
coll = bpy.data.collections.get("10_ruin_removed")
if coll:
    coll.hide_render = False                           # visibility is driven per object below

# ------------------------------------------------------------ camera + label
cam = bpy.data.cameras.new("cam_replay")
cam.lens, cam.clip_start, cam.clip_end = 50, 1.0, 4000.0
cam_ob = bpy.data.objects.new("cam_replay", cam)
scene.collection.objects.link(cam_ob)
scene.camera = cam_ob

def emit(name, rgb, strength=1.0):
    m = bpy.data.materials.new(name)
    try:
        if m.node_tree is None:
            m.use_nodes = True
    except Exception:
        pass
    m.node_tree.nodes.clear()
    e, o = m.node_tree.nodes.new("ShaderNodeEmission"), m.node_tree.nodes.new("ShaderNodeOutputMaterial")
    e.inputs[0].default_value, e.inputs[1].default_value = (*rgb, 1.0), strength
    m.node_tree.links.new(e.outputs[0], o.inputs[0])
    return m


def ui_obj(name, data, x, y, z=-10.0):
    o = bpy.data.objects.new(name, data)
    scene.collection.objects.link(o)
    o.parent, o.location = cam_ob, (x, y, z)
    try:
        o.visible_shadow = False
    except Exception:
        pass
    return o


def ui_text(name, body, size, x, y, mat, align='LEFT'):
    c = bpy.data.curves.new(name, 'FONT')
    c.body, c.size, c.align_x = body, size, align
    c.materials.append(mat)
    ui_obj(name, c, x, y)
    return c


def ui_rect(name, x0, x1, y0, y1, mat, z=-10.0):
    me = bpy.data.meshes.new(name)
    me.from_pydata([(x0, y0, 0), (x1, y0, 0), (x1, y1, 0), (x0, y1, 0)], [], [(0, 1, 2, 3)])
    me.materials.append(mat)
    ui_obj(name, me, 0.0, 0.0, z)
    return me


# in-camera interface (the frame is 7.2 x 7.2 units at 10 m in front of the lens)
INK, SOFT, GOLD = emit("ui_ink", (0.95, 0.93, 0.88), 3.0), emit("ui_soft", (0.60, 0.60, 0.62), 1.6), emit("ui_gold", (1.0, 0.62, 0.18), 3.2)
DIM, BAR = emit("ui_dim", (0.10, 0.10, 0.11)), emit("ui_bar", (0.012, 0.012, 0.014))
ui_text("ui_title", "COLOSSEUM", 0.36, -3.3, 3.08, INK)
ui_text("ui_sub", "rome, 80 AD   /   python + blender   /   build replay", 0.135, -3.3, 2.86, SOFT)
txt_count = ui_text("ui_count", "0", 0.36, 3.3, 3.08, GOLD, 'RIGHT')
ui_text("ui_count_sub", "pieces", 0.135, 3.3, 2.86, SOFT, 'RIGHT')
ui_rect("ui_bar", -3.7, 3.7, -3.7, -2.92, BAR, -10.05)
txt = ui_text("ui_stage", "", 0.19, -3.3, -3.16, INK)
NSEG = 13
seg_w = 6.6 / NSEG
segs = [ui_rect(f"ui_seg_{k}", -3.3 + k * seg_w, -3.3 + (k + 1) * seg_w - 0.05, -3.40, -3.33, DIM) for k in range(NSEG)]
for o in scene.objects:                    # the stage-grid label of build.py must not show up here
    if o.name.startswith("stage_label"):
        o.hide_render = True


def smooth(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def stage_at(fr):
    cur = 1
    for s in sorted(start):
        if fr >= start[s]:
            cur = s
    return cur


def set_frame(fr):
    shown = 0
    for o in meshes:
        n = o.name
        a, v = appear.get(n), vanish.get(n)
        loc0, rot0, sc0 = base[n]
        if a is None or fr < a:
            o.hide_render = True
            continue
        if v is not None and fr >= v:
            t = (fr - v) / FALL_F
            if n in swap or t >= 1.0:
                o.hide_render = True
                continue
            o.hide_render = False                      # falling: accelerate down, drift outwards, tilt, crumble
            out_dir = Vector((loc0.x, loc0.y, 0.0))
            if out_dir.length > 1e-3:
                out_dir.normalize()
            o.location = loc0 + out_dir * (7.0 * t) + Vector((0, 0, -(loc0.z + 4.0) * t * t))
            o.rotation_euler = (rot0.x + 0.7 * t, rot0.y, rot0.z)
            k = 1.0 - max(0.0, (t - 0.6) / 0.4)
            o.scale = sc0 * k
            continue
        o.hide_render = False
        shown += 1
        t = (fr - a) / DROP_F
        dz = DROP_H * (1 - t) ** 2 if (t < 1 and n not in no_drop) else 0.0
        o.location = (loc0.x, loc0.y, loc0.z + dz)
        o.rotation_euler, o.scale = rot0, sc0
    if fr < BUILD_END:
        az = CAM_AZ0 + (CAM_AZ1 - CAM_AZ0) * smooth(fr / BUILD_END)
    else:
        az = CAM_AZ1 + 360.0 * smooth((fr - BUILD_END) / (ORBIT - 1))
    az, el, tgt = math.radians(az), math.radians(CAM_EL), Vector(CAM_TGT)
    cam_ob.location = tgt + Vector((math.cos(az) * math.cos(el), math.sin(az) * math.cos(el), math.sin(el))) * CAM_DIST
    cam_ob.rotation_euler = (tgt - cam_ob.location).to_track_quat('-Z', 'Y').to_euler()
    cur = stage_at(fr) if fr < BUILD_END else 13
    txt.body = LABELS[cur] if cur < 13 else "13  finished model   /   360 orbit"
    txt_count.body = f"{shown:,}".replace(",", " ")
    for k, me in enumerate(segs):
        me.materials[0] = GOLD if k + 1 == cur else (INK if k + 1 < cur else DIM)


# --------------------------------------------------------------------- sound
def make_audio(path):
    """Soundtrack synthesised from scratch with numpy (no samples): pad chords, pulse, a tick per stage, rumble for the ruin."""
    import numpy as np, wave
    SR = 44100
    dur = TOTAL / FPS + 0.3
    N = int(SR * dur)
    rng = np.random.default_rng(7)
    mix = np.zeros((N, 2))

    def tt(d):
        return np.arange(int(d * SR)) / SR

    def put(sig, t0, gain=1.0, pan=0.0):
        i = int(t0 * SR)
        if 0 <= i < N:
            sig = sig[:N - i]
            mix[i:i + len(sig), 0] += sig * gain * np.cos((pan + 1) * np.pi / 4)
            mix[i:i + len(sig), 1] += sig * gain * np.sin((pan + 1) * np.pi / 4)

    def filt(x, hi, lo=0.0):
        X, f = np.fft.rfft(x), np.fft.rfftfreq(len(x), 1 / SR)
        g = 1 / (1 + (f / hi) ** 6)
        if lo > 0:
            g = g * (1 - 1 / (1 + (f / lo) ** 6))
        return np.fft.irfft(X * g, len(x))

    def hz(n):
        return 440.0 * 2 ** ((n - 69) / 12.0)

    def pad(notes, d, cut):
        t, s = tt(d), 0.0
        for n in notes:
            for det in (-0.06, 0.07):
                for h in range(1, 6):
                    s = s + np.sin(2 * np.pi * hz(n + det) * h * t + rng.uniform(0, 6.28)) / h
        return filt(s, cut) * np.minimum(1, t / 0.5) * np.minimum(1, (d - t) / 0.7) / (len(notes) * 2)

    def drum(f0, f1, d, dec):
        t = tt(d)
        fr = f1 + (f0 - f1) * np.exp(-t * 25)
        return np.sin(2 * np.pi * np.cumsum(fr) / SR) * np.exp(-t * dec) * np.minimum(1, t * 1500)

    def tick(f):
        t = tt(0.3)
        return (np.sin(2 * np.pi * f * t) + 0.3 * np.sin(4 * np.pi * f * t)) * np.exp(-t * 16) * np.minimum(1, t * 900)

    beat = 0.6                                           # 100 BPM
    r0, r1, orb = RUIN0 / FPS, (RUIN0 + RUIN_N) / FPS, BUILD_END / FPS
    chords = [(38, 45, 50, 53), (34, 41, 46, 50), (41, 48, 53, 57), (36, 43, 48, 52)]      # Dm  Bb  F  C
    k, t = 0, 0.0
    while t < dur - 0.8:
        d = min(4 * beat + 0.7, dur - t)
        ruin = r0 - 1.0 < t < r1 - 0.5
        notes = chords[k % 4] + ((chords[k % 4][1] + 12, chords[k % 4][3] + 12) if t >= orb - 0.2 else ())
        put(pad(notes, d, 450 if ruin else min(2200, 800 + 90 * k)), t, 0.16 if ruin else 0.34)
        t, k = t + 4 * beat, k + 1
    b = 0
    while b * beat < dur - 1.6:
        tb = b * beat
        if not (r0 - 0.3 < tb < r1):
            put(drum(110, 42, 0.5, 8), tb, 0.55)
            if tb > start[6] / FPS:
                put(drum(190, 120, 0.2, 22), tb + beat / 2, 0.22, 0.3)
        b += 1
    scale = [62, 65, 67, 69, 72, 74, 77, 79, 81, 84, 86, 89]
    for s_, fr0 in start.items():
        put(tick(hz(scale[(s_ - 1) % 12])), fr0 / FPS, 0.32, -0.4 + 0.07 * s_)
    d = r1 - r0 + 0.8                                    # ruin: low rumble swell + random impacts
    tr = tt(d)
    put(filt(rng.standard_normal(len(tr)), 150) * np.sin(np.pi * np.clip(tr / d, 0, 1)) ** 1.5, r0 - 0.2, 7.0)
    for _ in range(34):
        put(drum(rng.uniform(70, 130), rng.uniform(30, 50), 0.6, rng.uniform(6, 12)), rng.uniform(r0, r1 - 0.4),
            rng.uniform(0.15, 0.5), rng.uniform(-0.8, 0.8))
    tc = tt(2.5)                                         # orbit: one big hit with an airy tail
    put(drum(90, 34, 1.4, 4), orb, 0.8)
    put(filt(rng.standard_normal(len(tc)), 9000, 2500) * np.exp(-tc * 2.2), orb, 0.9)
    mix = np.tanh(mix * 1.15)
    mix *= 0.9 / np.max(np.abs(mix))
    env = np.minimum(1, np.arange(N) / (0.05 * SR)) * np.minimum(1, (N - np.arange(N)) / (1.3 * SR))
    pcm = (mix * env[:, None] * 32767).astype(np.int16)
    with wave.open(path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())
    return dur


AUDIO = os.path.join(OUT, "replay_audio.wav")
print("REPLAY audio", f"{make_audio(AUDIO):.1f} s")

# -------------------------------------------------------------------- render
scene.render.resolution_x = scene.render.resolution_y = 1080
scene.render.resolution_percentage = 100
scene.eevee.taa_render_samples = 32
scene.render.image_settings.file_format = 'JPEG'
scene.render.image_settings.quality = 93
tmp = os.path.join(OUT, "_replay")
os.makedirs(tmp, exist_ok=True)
t0 = time.time()
PICK = os.environ.get("REPLAY_FRAMES")
frames = [int(x) for x in PICK.split(",")] if PICK else list(range(0, TOTAL, STRIDE))
for fr in frames:
    set_frame(fr)
    scene.render.filepath = os.path.join(tmp, f"f_{fr:04d}.jpg")
    bpy.ops.render.render(write_still=True)
print(f"REPLAY frames={len(frames)} of {TOTAL} ({TOTAL / FPS:.1f} s) ruin={RUIN0}-{RUIN0 + RUIN_N} orbit_from={BUILD_END} render_s={time.time() - t0:.1f}")

if STRIDE == 1 and not PICK:
    ff = shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg"
    res = subprocess.run([ff, "-y", "-loglevel", "error", "-framerate", str(FPS), "-i", os.path.join(tmp, "f_%04d.jpg"),
                          "-i", AUDIO, "-vf", "vignette=PI/5.5", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "16",
                          "-c:a", "aac", "-b:a", "256k", "-shortest", "-movflags", "+faststart",
                          os.path.join(OUT, "replay.mp4")], capture_output=True, text=True)
    if res.returncode == 0:
        shutil.rmtree(tmp, ignore_errors=True)
        print("REPLAY wrote replay.mp4")
    else:
        print("REPLAY ffmpeg failed, frames kept in", tmp, res.stderr[-400:])
