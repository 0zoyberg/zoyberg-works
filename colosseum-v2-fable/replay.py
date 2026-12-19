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
# Stat plaques (in-camera UI). Only these values are ever shown: an empty or "<fill>" value drops its plaque
# and the row is re-centred. Nothing is estimated.
STATS = [("TIME", "<fill>"), ("COST", "<fill>"), ("CODE", "1,526 lines"), ("PIECES", "2,308")]
VIDEO_NAME = os.environ.get("REPLAY_NAME", "replay_stats.mp4")
SOUND = os.environ.get("REPLAY_SOUND", "2")         # 2 = score played by the build itself, 1 = first pad/pulse version
AUDIO_ONLY = bool(os.environ.get("REPLAY_AUDIO_ONLY"))   # write the soundtrack and stop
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


def cam_pose(fr):
    if fr < BUILD_END:
        az = CAM_AZ0 + (CAM_AZ1 - CAM_AZ0) * smooth(fr / BUILD_END)
    else:
        az = CAM_AZ1 + 360.0 * smooth((fr - BUILD_END) / (ORBIT - 1))
    az, el, tgt = math.radians(az), math.radians(CAM_EL), Vector(CAM_TGT)
    loc = tgt + Vector((math.cos(az) * math.cos(el), math.sin(az) * math.cos(el), math.sin(el))) * CAM_DIST
    return loc, (tgt - loc).to_track_quat('-Z', 'Y')


# ---------------------------------------------------------------- stat plaques
# One row of plaques above the stage bar. All of it is geometry parented to the camera: no compositing.
SAFE = 7.2 * 0.04                                    # 4 % safe margin, in interface units
BAR_TOP = -2.92
PL_GAP_BAR, PL_GAP_MODEL = 0.08, 0.10                # clear space under the row / between the row and the plinth
PL_H_MAX, PL_W_MAX, PL_PAD, PL_R = 0.62, 1.90, 0.11, 0.09
PL_SLIDE, PL_STEP, PL_FADE = 0.15, 6, 6              # slide distance, frames between plaques, frames per plaque
VAL_MAX, LAB_SIZE = 0.25, 0.13


def stat_set(v):
    v = v.strip()
    return bool(v) and not (v.startswith("<") and v.endswith(">"))


def plinth_low():
    """Lowest point of the plinth over the whole shot, in interface units (the z = -10 plane)."""
    obs = [o for o in meshes if o.name.startswith("plinth")]
    low = 1e9
    for fr in range(0, TOTAL, 2):
        loc, quat = cam_pose(fr)
        inv = quat.to_matrix().inverted()
        for o in obs:
            mw = o.matrix_world
            for v in o.data.vertices:
                p = inv @ (mw @ v.co - loc)
                if p.z < -1.0:
                    low = min(low, p.y * 10.0 / -p.z)
    return low


def emit_alpha(name, rgb, strength):
    """Emission that can fade: mixed with a transparent shader, blended in the viewport engine."""
    m = bpy.data.materials.new(name)
    try:
        if m.node_tree is None:
            m.use_nodes = True
    except Exception:
        pass
    nt = m.node_tree
    nt.nodes.clear()
    e, t = nt.nodes.new("ShaderNodeEmission"), nt.nodes.new("ShaderNodeBsdfTransparent")
    mix, o = nt.nodes.new("ShaderNodeMixShader"), nt.nodes.new("ShaderNodeOutputMaterial")
    e.inputs[0].default_value, e.inputs[1].default_value = (*rgb, 1.0), strength
    mix.inputs[0].default_value = 0.0
    nt.links.new(t.outputs[0], mix.inputs[1])
    nt.links.new(e.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], o.inputs[0])
    for attr, val in (("surface_render_method", 'BLENDED'), ("blend_method", 'BLEND')):
        try:
            setattr(m, attr, val)
        except Exception:
            pass
    return {"mat": m, "emit": e, "mix": mix, "base": strength}


def round_rect(name, w, h, r, mat):
    pts = []
    for cx, cy, a0 in ((w / 2 - r, h / 2 - r, 0), (-w / 2 + r, h / 2 - r, 90), (-w / 2 + r, -h / 2 + r, 180), (w / 2 - r, -h / 2 + r, 270)):
        for k in range(9):
            a = math.radians(a0 + 90.0 * k / 8)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a), 0.0))
    me = bpy.data.meshes.new(name)
    me.from_pydata(pts, [], [tuple(range(len(pts)))])
    me.materials.append(mat)
    return me


def child(name, data, parent, z):
    o = bpy.data.objects.new(name, data)
    scene.collection.objects.link(o)
    o.parent, o.location = parent, (0.0, 0.0, z)       # same x, y origin for every part: draw order depends on z only
    try:
        o.visible_shadow = False
    except Exception:
        pass
    return o


def text_width(body, font):
    c = bpy.data.curves.new("ui_measure", 'FONT')
    c.body, c.size = body, 1.0
    if font:
        c.font = font
    o = bpy.data.objects.new("ui_measure", c)
    scene.collection.objects.link(o)
    bpy.context.view_layer.update()
    w = o.dimensions.x
    bpy.data.objects.remove(o)
    bpy.data.curves.remove(c)
    return w


def stat_parse(v):
    """'46 min' -> ('', 46.0, ' min', decimals, thousands comma); None when there is no number to count."""
    m = re.match(r"^(\D*?)(\d[\d,]*(?:\.\d+)?)(.*)$", v)
    if not m:
        return None
    num = m.group(2)
    return m.group(1), float(num.replace(",", "")), m.group(3), len(num.split(".")[1]) if "." in num else 0, "," in num


def stat_fmt(parsed, x):
    pre, _, suf, dec, comma = parsed
    k = 10 ** dec
    x = math.floor(x * k + 1e-9) / k
    return pre + (f"{x:,.{dec}f}" if comma else f"{x:.{dec}f}") + suf


MONO = None
for fp in ("/System/Library/Fonts/Menlo.ttc", "/System/Library/Fonts/Monaco.ttf", "/System/Library/Fonts/SFNSMono.ttf",
           "/System/Library/Fonts/Supplemental/Andale Mono.ttf", "C:/Windows/Fonts/consola.ttf",
           "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"):
    if os.path.exists(fp):
        try:
            MONO = bpy.data.fonts.load(fp)
            break
        except Exception:
            pass

PL_STATS = [(k.strip(), v.strip()) for k, v in STATS if stat_set(v)]
PL_KIND = {"PIECES": "live", "TIME": "linear", "COST": "linear"}      # everything else is static
plaques = []
if PL_STATS:
    n = len(PL_STATS)
    pl_w = min(PL_W_MAX, (7.2 - 2 * SAFE) / (n + (n - 1) / 4.0))
    pl_gap = pl_w / 4.0
    pl_y0 = BAR_TOP + PL_GAP_BAR
    PLINTH_LOW = plinth_low()
    pl_h = min(PL_H_MAX, PLINTH_LOW - PL_GAP_MODEL - pl_y0)
    if pl_h < 0.40:
        raise SystemExit(f"PLAQUES do not fit under the plinth (room for {pl_h:.2f} units only)")
    val_size = min(VAL_MAX, (pl_w - 2 * PL_PAD) / max(text_width(v, MONO) for _, v in PL_STATS))
    row_w = n * pl_w + (n - 1) * pl_gap
    for i, (key, val) in enumerate(PL_STATS):
        cx, cy = -row_w / 2 + pl_w / 2 + i * (pl_w + pl_gap), pl_y0 + pl_h / 2
        root = bpy.data.objects.new(f"ui_plaque_{key}", None)
        scene.collection.objects.link(root)
        root.parent, root.location = cam_ob, (cx, cy, -10.0)
        m_out, m_fill = emit_alpha(f"ui_pl_out_{key}", (0.80, 0.56, 0.22), 1.3), emit_alpha(f"ui_pl_fill_{key}", (0.05, 0.05, 0.055), 1.0)
        m_lab, m_val = emit_alpha(f"ui_pl_lab_{key}", (0.60, 0.60, 0.62), 1.7), emit_alpha(f"ui_pl_val_{key}", (1.0, 0.62, 0.18), 2.4)
        child(f"ui_pl_out_{key}", round_rect(f"ui_pl_out_{key}", pl_w + 0.028, pl_h + 0.028, PL_R + 0.014, m_out["mat"]), root, -0.03)
        child(f"ui_pl_fill_{key}", round_rect(f"ui_pl_fill_{key}", pl_w, pl_h, PL_R, m_fill["mat"]), root, -0.02)
        lab = bpy.data.curves.new(f"ui_pl_lab_{key}", 'FONT')
        lab.body, lab.size, lab.align_x, lab.space_character = key, LAB_SIZE, 'LEFT', 1.12
        lab.offset_x, lab.offset_y = -pl_w / 2 + PL_PAD, pl_h / 2 - 0.085 - LAB_SIZE * 0.72
        lab.materials.append(m_lab["mat"])
        child(f"ui_pl_lab_{key}", lab, root, 0.0)
        vc = bpy.data.curves.new(f"ui_pl_val_{key}", 'FONT')
        vc.body, vc.size = val, val_size
        if MONO:
            vc.font, vc.align_x, vc.offset_x = MONO, 'LEFT', -pl_w / 2 + PL_PAD
        else:                                            # no monospace font: right-align so the digits do not push the unit around
            vc.align_x, vc.offset_x = 'RIGHT', pl_w / 2 - PL_PAD
        vc.offset_y = -pl_h / 2 + 0.115
        vc.materials.append(m_val["mat"])
        child(f"ui_pl_val_{key}", vc, root, 0.0)
        plaques.append({"key": key, "final": val, "kind": PL_KIND.get(key, "static"), "parsed": stat_parse(val), "root": root, "cy": cy,
                        "text": vc, "mats": (m_out, m_fill, m_lab, m_val), "val": m_val})
    print(f"PLAQUES n={n} keys={[p['key'] for p in plaques]} skipped={[k for k, v in STATS if not stat_set(v)]} "
          f"w={pl_w:.3f} gap={pl_gap:.3f} h={pl_h:.3f} y={pl_y0:.3f}..{pl_y0 + pl_h:.3f} plinth_low={PLINTH_LOW:.3f} "
          f"clear={PLINTH_LOW - pl_y0 - pl_h:.3f} value_size={val_size:.3f} mono={'yes: ' + MONO.name if MONO else 'no, right-aligned'}")
else:
    print("PLAQUES none: every value in STATS is empty")


def set_plaques(fr, shown):
    locked = fr >= BUILD_END
    flash = 2.0 if BUILD_END <= fr < BUILD_END + 4 else 1.0
    for i, P in enumerate(plaques):
        a = smooth((fr - PL_STEP * i) / PL_FADE)                         # hidden at frame 0, then one plaque every PL_STEP frames
        P["root"].location.y = P["cy"] - PL_SLIDE * (1.0 - a)
        for m in P["mats"]:
            m["mix"].inputs[0].default_value = a
        P["val"]["emit"].inputs[1].default_value = P["val"]["base"] * flash
        ps = P["parsed"]
        if locked or P["kind"] == "static" or ps is None:
            body = P["final"]
        elif P["kind"] == "live":
            body = stat_fmt(ps, shown)
        else:
            body = stat_fmt(ps, ps[1] * fr / BUILD_END)
        P["text"].body = body
        if locked and fr == BUILD_END and P["kind"] == "live" and ps and int(ps[1]) != shown:
            print(f"PLAQUES WARNING {P['key']}: the scene shows {shown} pieces, STATS says {P['final']}")


# ------------------------------------------------------------ museum captions
# One fact at a time, top right, like the label next to a museum model. Each stays long enough to read;
# the only motion is a short fade. Facts about the real building, then two lines about this model.
CAPS = [(0, start[4], "footprint", "189 x 156 m"),
        (start[4], start[5], "arena", "87 x 55 m"),
        (start[5], start[6], "seating", "about 50,000 spectators"),
        (start[6], start[9], "outer wall", "240 arches: Tuscan, Ionic, Corinthian"),
        (start[9], start[10], "height", "48 m, four storeys"),
        (start[10], start[11], "1349", "an earthquake brings down the south side"),
        (start[11], BUILD_END, "this model", "813 pieces removed, 513 arches left standing"),
        (BUILD_END, BUILD_END + ORBIT // 2, "this model", "no downloaded assets, nothing modeled by hand"),
        (BUILD_END + ORBIT // 2, TOTAL + 1000, "the real one", "still standing after 1,946 years")]
CAP_FADE = 6
CAP_L, CAP_V = emit_alpha("ui_cap_label", (0.60, 0.60, 0.62), 1.6), emit_alpha("ui_cap_value", (0.95, 0.93, 0.88), 3.0)
cap_l = ui_text("ui_cap_l", "", 0.115, 3.3, 3.13, CAP_L["mat"], 'RIGHT')
cap_v = ui_text("ui_cap_v", "", 0.17, 3.3, 2.86, CAP_V["mat"], 'RIGHT')
cap_l.space_character = 1.2
if os.environ.get("REPLAY_CAPTIONS", "1") == "0":
    CAPS = []


def set_caption(fr):
    for f0, f1, lab, val in CAPS:
        if f0 <= fr < f1:
            a = min(smooth((fr - f0 + 1) / CAP_FADE), smooth((f1 - fr) / CAP_FADE))
            cap_l.body, cap_v.body = lab.upper(), val
            for m in (CAP_L, CAP_V):
                m["mix"].inputs[0].default_value = a
            return
    for m in (CAP_L, CAP_V):
        m["mix"].inputs[0].default_value = 0.0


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
    loc, quat = cam_pose(fr)
    cam_ob.location = loc
    cam_ob.rotation_euler = quat.to_euler()
    cur = stage_at(fr) if fr < BUILD_END else 13
    txt.body = LABELS[cur] if cur < 13 else "13  finished model   /   360 orbit"
    set_plaques(fr, shown)
    set_caption(fr)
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


def make_audio2(path):
    """Score played by the build itself (numpy, no samples). Every piece that lands plucks a note whose pitch is its
    height in the building: the line climbs as the walls go up, stops on the finished amphitheatre, and runs back
    down, dull and detuned, when the ruin pass takes the pieces away. A low drone, one soft drum per stage, taps for
    the pieces, rumble that follows how much is falling, and a short harp phrase over the orbit."""
    import numpy as np, wave
    SR = 44100
    dur = TOTAL / FPS + 0.3
    N = int(SR * dur)
    rng = np.random.default_rng(11)
    LAY = {k: np.zeros((N, 2)) for k in ("pluck", "taps", "drone", "perc", "ruin", "theme")}

    def tt(d):
        return np.arange(int(d * SR)) / SR

    def put(layer, sig, t0, gain=1.0, pan=0.0):
        i = int(t0 * SR)
        if 0 <= i < N:
            sig = sig[:N - i]
            LAY[layer][i:i + len(sig), 0] += sig * gain * np.cos((pan + 1) * np.pi / 4)
            LAY[layer][i:i + len(sig), 1] += sig * gain * np.sin((pan + 1) * np.pi / 4)

    def filt(x, hi, lo=0.0):
        X, f = np.fft.rfft(x), np.fft.rfftfreq(len(x), 1 / SR)
        g = 1 / (1 + (f / hi) ** 6)
        if lo > 0:
            g = g * (1 - 1 / (1 + (f / lo) ** 6))
        return np.fft.irfft(X * g, len(x))

    def hz(n):
        return 440.0 * 2 ** ((n - 69) / 12.0)

    cache = {}

    def pluck(n, kind="lyre"):
        key = (round(n, 2), kind)
        if key not in cache:
            d, dec0, dech, roll = {"lyre": (1.6, 2.2, 1.5, 1.1), "dull": (1.2, 3.5, 3.0, 1.9), "harp": (3.2, 1.0, 0.7, 1.2)}[kind]
            t, f0, sig = tt(d), hz(n), 0.0
            for h in range(1, 10):
                fh = f0 * h * (1 + 0.0004 * h * h)                     # a little string stiffness
                if fh > 9000:
                    break
                sig = sig + np.sin(2 * np.pi * fh * t) * np.exp(-t * (dec0 + dech * h + f0 / 400)) / h ** roll
            cache[key] = sig * np.minimum(1, t * 600)
        return cache[key]

    def pad(notes, d, cut):
        t, sig = tt(d), 0.0
        for n in notes:
            for det in (-0.05, 0.06):
                for h in range(1, 6):
                    sig = sig + np.sin(2 * np.pi * hz(n + det) * h * t + rng.uniform(0, 6.28)) / h
        return filt(sig, cut) * np.minimum(1, t / 0.6) * np.minimum(1, (d - t) / 0.6) / (len(notes) * 2)

    def drum(f0, f1, d, dec):
        t = tt(d)
        fr = f1 + (f0 - f1) * np.exp(-t * 25)
        return np.sin(2 * np.pi * np.cumsum(fr) / SR) * np.exp(-t * dec) * np.minimum(1, t * 1500)

    r0, r1, orb = RUIN0 / FPS, (RUIN0 + RUIN_N) / FPS, BUILD_END / FPS
    STEP = 0.15                                                        # sixteenth notes at 100 BPM
    land, rubble, fall = [], [], []                                    # (time, z, x)
    for o in meshes:
        n = o.name
        a, v = appear.get(n), vanish.get(n)
        z, x = base[n][0].z, base[n][0].x
        if a is not None and a >= 0 and n not in no_drop:
            (rubble if int(o["stage"]) == 10 else land).append(((a + DROP_F) / FPS, z, x))
        if v is not None and n not in swap:
            fall.append((v / FPS, z, x))
    zs = [e[1] for e in land]
    zmin, zmax = min(zs), max(zs)
    SCALE = [50, 53, 55, 57, 60, 62, 65, 67, 69, 72, 74, 77, 79, 81, 84, 86]      # D minor pentatonic, three octaves

    def degree(z):
        return int(round((z - zmin) / (zmax - zmin) * 11))

    def slots(events):
        d = {}
        for t, z, x in events:
            d.setdefault(int(t / STEP), []).append(z)
        return d

    # 1. the building plays: one plucked note per sixteenth, pitch = median height of the pieces landing in it
    ARP, ACC = (0, 2, 1, 3), (1.0, 0.42, 0.66, 0.42)
    for k, zl in sorted(slots(land).items()):
        note = SCALE[min(15, degree(float(np.median(zl))) + ARP[k % 4])]
        put("pluck", pluck(note), k * STEP + rng.uniform(-0.006, 0.006), ACC[k % 4] * (0.7 + 0.3 * min(1.0, len(zl) / 12)),
            0.25 * math.sin(k * 0.9))
    # 2. every single piece: a tiny stone tap, placed left/right by where the piece sits
    taps = []
    for _ in range(8):
        t = tt(0.06)
        nz = filt(rng.standard_normal(len(t)), rng.uniform(3500, 7000), rng.uniform(900, 1800))
        taps.append((nz * np.exp(-t * rng.uniform(70, 120)) + 0.6 * np.sin(2 * np.pi * rng.uniform(160, 260) * t) * np.exp(-t * 60))
                    * np.minimum(1, t * 4000))
    cnt = {k: len(v) for k, v in slots(land).items()}
    for t, z, x in land:
        put("taps", taps[int(rng.integers(8))], t, rng.uniform(0.6, 1.0) / math.sqrt(cnt[int(t / STEP)]), max(-0.7, min(0.7, x / 110.0)))
    # 3. drone: D pedal that opens up while the walls rise, thins out for the ruin, widens for the orbit
    da = r0 + 0.6
    ramp = np.clip(tt(da) / da, 0, 1)
    put("drone", pad((38, 45, 50), da, 350) * (1 - 0.7 * ramp) + pad((38, 45, 50), da, 1400) * ramp * 0.8, 0.0)
    put("drone", pad((38,), r1 - r0 + 0.6, 300), r0 - 0.3, 0.8)
    put("drone", pad((38, 45, 50), orb - r1 + 0.6, 700), r1 - 0.3, 0.8)
    put("drone", pad((38, 45, 50, 57, 62, 65), dur - orb + 0.3, 1800), orb - 0.3, 1.0)
    # 4. one soft drum where a stage starts, a deeper one with a breath of air where the orbit starts
    for s_, fr0 in start.items():
        if s_ != 10:
            put("perc", drum(95, 48, 0.7, 6), fr0 / FPS, 1.0)
    tc = tt(2.5)
    put("perc", drum(80, 36, 1.2, 4), orb, 1.3)
    put("perc", filt(rng.standard_normal(len(tc)), 8000, 2500) * np.exp(-tc * 2.4), orb, 0.22)
    # 5. ruin: the same notes run back down, dull and flat; rumble follows how much is falling; thuds on the ground
    for k, zl in sorted(slots(fall).items()):
        put("ruin", pluck(SCALE[degree(float(np.median(zl)))] - 0.3, "dull"), k * STEP + rng.uniform(-0.01, 0.01), 0.9,
            0.3 * math.sin(k * 1.3))
    if fall:
        hist, edges = np.histogram([e[0] for e in fall], bins=int(dur / 0.05), range=(0, dur))
        g = np.exp(-0.5 * (np.arange(-15, 16) / 5.0) ** 2)
        env = np.convolve(hist, g, mode="same")
        env = np.interp(np.arange(N) / SR, edges[:-1] + 0.025, env / max(env.max(), 1e-9))
        put("ruin", filt(rng.standard_normal(N), 140) * env, 0.0, 9.0)
        for t, z, x in sorted(fall)[::10]:
            put("ruin", drum(rng.uniform(60, 110), rng.uniform(32, 48), 0.6, rng.uniform(6, 11)), t + 0.8 * FALL_F / FPS,
                rng.uniform(0.5, 1.0), max(-0.7, min(0.7, x / 110.0)))
    rc = {k: len(v) for k, v in slots(rubble).items()}
    for t, z, x in rubble:
        put("ruin", drum(140, 70, 0.25, 18), t, 0.5 / math.sqrt(rc[int(t / STEP)]), max(-0.7, min(0.7, x / 110.0)))
    # 6. orbit: a slow harp phrase, up the D minor chord and home
    for k, n in enumerate((62, 69, 74, 77, 81)):
        put("theme", pluck(n, "harp"), orb + 0.25 + 0.5 * k, 1.0 - 0.06 * k, -0.2 + 0.1 * k)
    for k, n in enumerate((79, 77, 74, 72, 74)):
        put("theme", pluck(n, "harp"), orb + 3.0 + 0.5 * k, 0.85, 0.2 - 0.1 * k)

    # balance by numbers: each layer is set to a target RMS over the part where it actually sounds
    TARGET = {"pluck": -20, "taps": -33, "drone": -27, "perc": -25, "ruin": -20, "theme": -19}
    SEND = {"pluck": 0.35, "taps": 0.15, "drone": 0.10, "perc": 0.25, "ruin": 0.30, "theme": 0.50}
    dry, wet, rep_ = np.zeros((N, 2)), np.zeros((N, 2)), []
    for k, buf in LAY.items():
        act = np.abs(buf) > 1e-6
        if not act.any():
            continue
        rms = math.sqrt(float(np.mean(buf[act] ** 2)))
        buf *= 10 ** (TARGET[k] / 20) / rms
        dry += buf
        wet += buf * SEND[k]
        rep_.append(f"{k} {TARGET[k]} dB ({100 * act.mean():.0f} % of the time)")
    print("REPLAY sound layers:", "  |  ".join(rep_))
    ir_t = tt(2.2)                                                     # one room for everything: a stone hall
    out = dry.copy()
    for ch in range(2):
        ir = filt(rng.standard_normal(len(ir_t)), 6000, 200) * np.exp(-ir_t * 3.2)
        ir /= math.sqrt(float(np.sum(ir ** 2)))
        L = N + len(ir)
        out[:, ch] += 0.55 * np.fft.irfft(np.fft.rfft(wet[:, ch], L) * np.fft.rfft(ir, L), L)[:N]
    out = np.tanh(out * 1.6) / 1.6
    out *= 0.89 / np.max(np.abs(out))
    env = np.minimum(1, np.arange(N) / (0.05 * SR)) * np.minimum(1, (N - np.arange(N)) / (1.6 * SR))
    pcm = (out * env[:, None] * 32767).astype(np.int16)
    with wave.open(path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())
    return dur


AUDIO = os.path.join(OUT, "replay_audio2.wav" if SOUND == "2" else "replay_audio.wav")
print("REPLAY audio", f"{(make_audio2 if SOUND == '2' else make_audio)(AUDIO):.1f} s", os.path.basename(AUDIO))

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
frames = [] if AUDIO_ONLY else ([int(x) for x in PICK.split(",")] if PICK else list(range(0, TOTAL, STRIDE)))
for fr in frames:
    set_frame(fr)
    scene.render.filepath = os.path.join(tmp, f"f_{fr:04d}.jpg")
    bpy.ops.render.render(write_still=True)
if plaques and frames and max(frames) >= BUILD_END:
    shown_vals = {P["key"]: P["text"].body for P in plaques}
    ok = all(shown_vals[P["key"]] == P["final"] for P in plaques)
    print("PLAQUES final values:", "  |  ".join(f"{k} = {v}" for k, v in shown_vals.items()), "  ->", "match STATS" if ok else "DO NOT MATCH STATS")
print(f"REPLAY frames={len(frames)} of {TOTAL} ({TOTAL / FPS:.1f} s) ruin={RUIN0}-{RUIN0 + RUIN_N} orbit_from={BUILD_END} render_s={time.time() - t0:.1f}")

if STRIDE == 1 and not PICK and not AUDIO_ONLY:
    ff = shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg"
    res = subprocess.run([ff, "-y", "-loglevel", "error", "-framerate", str(FPS), "-i", os.path.join(tmp, "f_%04d.jpg"),
                          "-i", AUDIO, "-vf", "vignette=PI/5.5", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "16",
                          "-c:a", "aac", "-b:a", "256k", "-shortest", "-movflags", "+faststart",
                          os.path.join(OUT, VIDEO_NAME)], capture_output=True, text=True)
    if res.returncode == 0:
        shutil.rmtree(tmp, ignore_errors=True)
        print("REPLAY wrote", VIDEO_NAME)
    else:
        print("REPLAY ffmpeg failed, frames kept in", tmp, res.stderr[-400:])
