# kreplay.py — "build replay" of the finished kraken in one continuous take: blobs -> shape -> detail -> paint -> glow -> turntable.
# The model is NOT changed: the file is opened, vertex positions are blended in memory between three states of the same mesh
# (blob projection / smooth subdivided base / final beaded skin) and nothing is saved.
# Blender -b kraken_rigged_std.blend --python kreplay.py -- [step] [scale%] [f0] [f1]      -> replay/v_%04d.png + replay/info.json
import bpy, sys, os, math, json, time
import numpy as np
from mathutils import Vector
sys.path.insert(0, os.path.expanduser("~/zoyberg-work/kraken-fable"))
import kspec, kpost
W = kspec.W; OUT = os.path.join(W, "replay"); os.makedirs(OUT, exist_ok=True)
a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
STEP = int(a[0]) if a else 1; SCALE = int(a[1]) if len(a) > 1 else 100
N = 576; F0 = int(a[2]) if len(a) > 2 else 0; F1 = int(a[3]) if len(a) > 3 else N
ST = dict(blobs=(0, 84), shape=(84, 192), detail=(192, 336), paint=(336, 408), glow=(408, 456), turn=(456, 576))
VW, VH = 832, 820
T0 = time.time()
def log(*x): print("[%6.1fs]" % (time.time() - T0), *x, flush=True)
def prog(f, k): s, e = ST[k]; return min(1.0, max(0.0, (f - s) / float(e - s)))
def ss(x): x = np.clip(x, 0.0, 1.0); return x * x * (3 - 2 * x)
def back(x): x = np.clip(x, 0.0, 1.0) - 1.0; return 1 + 2.70158 * x ** 3 + 1.70158 * x ** 2
def lerp(p, q, t): return p + (q - p) * t

scn = bpy.context.scene; r = scn.render; D = bpy.data.objects
r.resolution_x, r.resolution_y, r.resolution_percentage = VW, VH, SCALE
r.image_settings.file_format = 'PNG'; r.image_settings.color_mode = 'RGB'; r.film_transparent = False; r.use_motion_blur = False
scn.view_settings.view_transform = 'Standard'; scn.view_settings.look = 'None'; scn.view_settings.exposure = 0; scn.view_settings.gamma = 1
r.engine = 'BLENDER_EEVEE'; scn.eevee.taa_render_samples = 16; scn.eevee.use_raytracing = True

# ---------------------------------------------------------------- world: one colour for lighting, another one seen by the camera
wd = bpy.data.worlds.new("replay"); wd.use_nodes = True; nt = wd.node_tree; nt.nodes.clear()
bgl = nt.nodes.new("ShaderNodeBackground"); bgc = nt.nodes.new("ShaderNodeBackground"); lp = nt.nodes.new("ShaderNodeLightPath")
mx = nt.nodes.new("ShaderNodeMixShader"); wo = nt.nodes.new("ShaderNodeOutputWorld")
nt.links.new(lp.outputs["Is Camera Ray"], mx.inputs[0]); nt.links.new(bgl.outputs[0], mx.inputs[1]); nt.links.new(bgc.outputs[0], mx.inputs[2]); nt.links.new(mx.outputs[0], wo.inputs[0])
scn.world = wd
def world(light, camcol): bgl.inputs[0].default_value = (*light, 1); bgc.inputs[0].default_value = (*camcol, 1)

lrig = bpy.data.objects.new("lrig", None); scn.collection.objects.link(lrig); SUNS = {}
for nm, rot in (("key", (55, 0, -40)), ("fill", (70, 0, 60)), ("rim", (120, 0, 170))):
    L = bpy.data.lights.new(nm, 'SUN'); L.angle = 0.3
    o = bpy.data.objects.new(nm, L); o.rotation_euler = [math.radians(x) for x in rot]; o.parent = lrig; scn.collection.objects.link(o); SUNS[nm] = L
cam = bpy.data.objects.new("rcam", bpy.data.cameras.new("rcam")); scn.collection.objects.link(cam); scn.camera = cam; cam.data.lens = 50; cam.data.clip_end = 100
def aim(az, dist=3.75, elev=0.14, tgt=(0, 0, 1.0)):
    A = math.radians(az); T = Vector(tgt); pos = T + Vector((math.sin(A), -math.cos(A), elev)).normalized() * dist
    cam.location = pos; cam.rotation_euler = (T - pos).to_track_quat('-Z', 'Y').to_euler(); lrig.rotation_euler = (0, 0, A)
C = D["CTRL"]
def ctrl(**kw):
    for k, v in kw.items(): C[k] = v
    C.update_tag()

# ---------------------------------------------------------------- meshes: read the three states
def co(me):
    P = np.empty(len(me.vertices) * 3, np.float32); me.attributes["position"].data.foreach_get("vector", P); return P.reshape(-1, 3)
def setco(me, P):
    me.attributes["position"].data.foreach_set("vector", np.ascontiguousarray(P, np.float32).ravel()); me.update()
def attr(me, n):
    A = np.empty(len(me.vertices), np.float32); me.attributes[n].data.foreach_get("value", A); return A
for n in ("skin", "suckers", "mucus"):
    for m in list(D[n].modifiers): D[n].modifiers.remove(m)          # rest pose only, the armature is not needed here
skin = D["skin"]; sme = skin.data; Pf = co(sme); wv = attr(sme, "k_wave")
base = D["skin_base"]; base.hide_viewport = False; base.hide_set(False); md = base.modifiers.new("ss", 'SUBSURF'); md.levels = 1; md.render_levels = 1
dg = bpy.context.evaluated_depsgraph_get(); dg.update()
tmp = bpy.data.meshes.new_from_object(base.evaluated_get(dg), depsgraph=dg); Ps = co(tmp); bpy.data.meshes.remove(tmp); base.modifiers.clear(); base.hide_viewport = True
assert Ps.shape == Pf.shape, (Ps.shape, Pf.shape)
log("skin states", Pf.shape, "max bead offset", float(np.abs(Pf - Ps).max()))

# blob centres: one per rig bone (root and lid bones skipped, they sit on other bones)
rig = D["rig"]; cen = []
for b in rig.data.bones:
    if b.name == "root" or b.name.startswith("lid"): continue
    cen.append(np.array(rig.matrix_world @ b.head_local))
cen.append(np.array(rig.matrix_world @ rig.data.bones["mantle_tip"].tail_local))
Cn = np.array(cen, np.float32); M = len(Cn)
own = np.empty(len(Ps), np.int32)
for i in range(0, len(Ps), 20000):
    d2 = ((Ps[i:i + 20000, None, :] - Cn[None]) ** 2).sum(-1); own[i:i + 20000] = d2.argmin(1)
dist = np.linalg.norm(Ps - Cn[own], axis=1); cnt = np.bincount(own, minlength=M)
rad = np.bincount(own, dist, M) / np.maximum(cnt, 1); bw = np.bincount(own, wv, M) / np.maximum(cnt, 1)
Pb = Cn[own] + (Ps - Cn[own]) / np.maximum(dist, 1e-6)[:, None] * rad[own][:, None].astype(np.float32)
alive = np.where(cnt > 0)[0]; order = alive[np.argsort(bw[alive], kind="stable")]; NB = len(order)
bstart = np.full(M, 9.0); bstart[order] = 0.03 + 0.84 * np.arange(NB) / NB
log("blobs", NB, "of", M, "radius", float(rad[alive].min()), float(rad[alive].max()))

ico = bpy.data.meshes.new("blob"); import bmesh
bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=3, radius=1.0); bm.to_mesh(ico); bm.free()
ico.polygons.foreach_set("use_smooth", [True] * len(ico.polygons))
clay = bpy.data.materials.new("replay_clay"); clay.use_nodes = True
pb_ = next(n for n in clay.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'); pb_.inputs["Base Color"].default_value = (0.55, 0.52, 0.50, 1); pb_.inputs["Roughness"].default_value = 0.55
ico.materials.append(clay); BLOBS = []
for i in order:
    o = bpy.data.objects.new("blob%03d" % i, ico); o.location = Cn[i].tolist(); scn.collection.objects.link(o); BLOBS.append((o, float(rad[i]), float(bstart[i])))

# suckers: every sucker grows out of its own centre
suck = D["suckers"]; kme = suck.data; Kf = co(kme); krnd = attr(kme, "sk_rnd"); kw = attr(kme, "k_wave")
sid = np.concatenate([[0], np.cumsum(np.diff(krnd) != 0)]).astype(np.int32); NS = int(sid.max()) + 1
sc = np.stack([np.bincount(sid, Kf[:, k], NS) for k in range(3)], 1) / np.bincount(sid, minlength=NS)[:, None]
Kc = sc[sid].astype(np.float32); swn = (np.bincount(sid, kw, NS) / np.bincount(sid, minlength=NS) - 0.3) / 0.7
sstart = 0.06 + 0.80 * np.argsort(np.argsort(swn, kind="stable")) / NS; kst = sstart[sid].astype(np.float32)
log("suckers", NS)
SMALL = {}
for n in ("eye_R", "eye_L", "cornea_R", "cornea_L", "lid_up_R", "lid_lo_R", "lid_up_L", "lid_lo_L", "mucus"):
    P = co(D[n].data); SMALL[n] = (P, P.mean(0, keepdims=True))

# ---------------------------------------------------------------- paint: every material gets a clay layer that is wiped away top-down
EDGES = []
for mn in ("kr_skin", "kr_sucker", "kr_eye", "kr_cornea", "kr_lid", "kr_mucus"):
    t = bpy.data.materials[mn].node_tree; out = next(n for n in t.nodes if n.type == 'OUTPUT_MATERIAL' and n.is_active_output)
    src = out.inputs["Surface"].links[0].from_socket; Nn = t.nodes.new; Lk = t.links.new
    cb = Nn("ShaderNodeBsdfPrincipled"); cb.inputs["Base Color"].default_value = (0.55, 0.52, 0.50, 1); cb.inputs["Roughness"].default_value = 0.55
    geo = Nn("ShaderNodeNewGeometry"); sep = Nn("ShaderNodeSeparateXYZ"); Lk(geo.outputs["Position"], sep.inputs[0])
    noi = Nn("ShaderNodeTexNoise"); noi.inputs["Scale"].default_value = 4.0; noi.inputs["Detail"].default_value = 3.0; Lk(geo.outputs["Position"], noi.inputs["Vector"])
    m1 = Nn("ShaderNodeMath"); m1.operation = 'MULTIPLY_ADD'; Lk(noi.outputs[0], m1.inputs[0]); m1.inputs[1].default_value = 0.36; Lk(sep.outputs[2], m1.inputs[2])
    edge = Nn("ShaderNodeValue"); edge.outputs[0].default_value = 99.0; EDGES.append(edge)
    m2 = Nn("ShaderNodeMath"); m2.operation = 'SUBTRACT'; Lk(m1.outputs[0], m2.inputs[0]); Lk(edge.outputs[0], m2.inputs[1])
    m3 = Nn("ShaderNodeMath"); m3.operation = 'DIVIDE'; m3.use_clamp = True; Lk(m2.outputs[0], m3.inputs[0]); m3.inputs[1].default_value = 0.05
    mix = Nn("ShaderNodeMixShader"); Lk(m3.outputs[0], mix.inputs[0]); Lk(cb.outputs[0], mix.inputs[1]); Lk(src, mix.inputs[2]); Lk(mix.outputs[0], out.inputs["Surface"])
kpost.build_post(scn, bloom=0.6, vignette=0.0, dispersion=0.0, grain=0.0)

for n in ("blockout", "skin_base", "bones_viz"): D[n].hide_render = True
state = {"skin": None, "suck": None}

def counters(f):
    pb, ps, pd = prog(f, "blobs"), prog(f, "shape"), prog(f, "detail")
    return dict(blobs=int((bstart <= pb).sum()) if f < ST["blobs"][1] else NB, nblobs=NB,
                quads=int(267904 * float(ss(ps))), suckers=int((sstart <= pd).sum()) if f >= ST["detail"][0] else 0, nsuckers=NS,
                polys=int(lerp(267904, 1329884, float(ss(pd)))) if f >= ST["detail"][0] else int(267904 * float(ss(ps))))

def apply(f):
    pb, ps, pd, pp, pg, pt = (prog(f, k) for k in ("blobs", "shape", "detail", "paint", "glow", "turn"))
    in_blobs = f < ST["shape"][0]
    for o, rd, st in BLOBS:
        o.hide_render = not in_blobs
        if in_blobs: s = rd * float(back((pb - st) / 0.07)) if pb > st else 0.0; o.scale = (s, s, s)
    skin.hide_render = in_blobs
    if not in_blobs:
        key = ("s", f) if f < ST["shape"][1] else (("d", f) if f < ST["detail"][1] else "final")
        if state["skin"] != key:
            if f < ST["shape"][1]: P = Pb + (Ps - Pb) * ss((ps * 1.35 - wv) / 0.35)[:, None]
            elif f < ST["detail"][1]: P = Ps + (Pf - Ps) * ss((pd * 1.35 - wv) / 0.35)[:, None]
            else: P = Pf
            setco(sme, P); state["skin"] = key
    for n, (P, c) in SMALL.items():
        g = float(back((pd - 0.86) / 0.12)) if n == "mucus" else float(back((ps - 0.50) / 0.16))
        vis = (pd > 0.86) if n == "mucus" else (ps > 0.50)
        D[n].hide_render = not vis
        if vis and state.get(n) != g: setco(D[n].data, c + (P - c) * g); state[n] = g
    suck.hide_render = f < ST["detail"][0]
    if not suck.hide_render:
        key = ("d", f) if f < ST["detail"][1] else "final"
        if state["suck"] != key:
            setco(kme, Kc + (Kf - Kc) * back((pd - kst) / 0.06)[:, None] * (pd > kst)[:, None]); state["suck"] = key
    e = 99.0 if f < ST["paint"][0] else (-99.0 if f >= ST["paint"][1] else lerp(2.45, -0.40, float(ss(pp))))
    for v in EDGES: v.outputs[0].default_value = e
    g = float(ss(pg)); pm = float(ss(pp))
    SUNS["key"].energy = lerp(lerp(3.0, 2.4, pm), 0.10, g); SUNS["fill"].energy = lerp(lerp(1.2, 0.9, pm), 0.04, g); SUNS["rim"].energy = lerp(lerp(2.5, 1.8, pm), 0.55, g)
    amb = lerp(lerp(0.10, 0.045, pm), 0.004, g); bgv = lerp(0.030, 0.010, g); world((amb, amb, amb * 1.1), (bgv, bgv, bgv * 1.12))
    if f < ST["glow"][0]: ctrl(glow=0.03, ignite=2.0, eyeglow=0.30, pupil=0.55)
    else: ctrl(glow=1.25, ignite=2.0 * min(1.0, pg * 1.05), eyeglow=lerp(0.30, 1.0, g), pupil=lerp(0.55, 0.35, g))
    r.use_compositing = f >= ST["paint"][0]
    aim(lerp(32.0, 18.0, f / float(ST["turn"][0])) if f < ST["turn"][0] else 18.0 + 360.0 * float(ss(pt) * 0.5 + pt * 0.5))
    scn.frame_set(f + 1)

json.dump({"N": N, "stages": ST, "frames": [counters(f) for f in range(N)]}, open(os.path.join(OUT, "info.json"), "w"))
log("setup done")
FR = [int(x) for x in os.environ["KFRAMES"].split(",")] if os.environ.get("KFRAMES") else range(F0, F1, STEP)
for f in FR:
    fp = os.path.join(OUT, "v_%04d.png" % f)
    if os.path.exists(fp): continue
    t1 = time.time(); apply(f); r.filepath = fp; bpy.ops.render.render(write_still=True); print("FRAME %d %.1fs" % (f, time.time() - t1), flush=True)
log("REPLAY DONE")
