# kstages.py — process frames (1080x1350): clay blockout, sculpted clay, wireframe, materials, glow on, rig with bones.
# Blender -b kraken_rigged_std.blend --python kstages.py -- [stage,stage,...] [scale]
# (stage 01 concept and stage 08 final are assembled by make_clips.sh from the concept sheet and a final frame)
import bpy, sys, os, math, subprocess
from mathutils import Vector
sys.path.insert(0, os.path.expanduser("~/zoyberg-work/kraken-fable"))
import kspec, kpost
W = kspec.W
a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
only = set(a[0].split(",")) if a and a[0] != "all" else None
scale = int(a[1]) if len(a) > 1 else 100
scn = bpy.context.scene; r = scn.render
r.resolution_x, r.resolution_y, r.resolution_percentage = 1080, 1350, scale
r.image_settings.file_format = 'PNG'; r.film_transparent = False; r.use_motion_blur = False; r.use_compositing = False
scn.view_settings.view_transform = 'Standard'; scn.view_settings.look = 'None'
os.makedirs(os.path.join(W, "stages"), exist_ok=True)

def eevee(samples=32):
    r.engine = 'BLENDER_EEVEE'; scn.eevee.taa_render_samples = samples; scn.eevee.use_raytracing = True
def cycles(samples=24):
    r.engine = 'CYCLES'; cy = scn.cycles
    cp = bpy.context.preferences.addons['cycles'].preferences; cp.compute_device_type = 'METAL'; cp.get_devices()
    for d in cp.devices: d.use = (d.type == 'METAL')
    cy.device = 'GPU'; cy.samples = samples; cy.use_denoising = True; cy.max_bounces = 3

wd = bpy.data.worlds.new("stage"); wd.use_nodes = True; nt = wd.node_tree; nt.nodes.clear()
bg = nt.nodes.new("ShaderNodeBackground"); wo = nt.nodes.new("ShaderNodeOutputWorld"); nt.links.new(bg.outputs[0], wo.inputs[0]); scn.world = wd
def world(col, strength): bg.inputs[0].default_value = (*col, 1); bg.inputs[1].default_value = strength

def simple_mat(name, col, rough=0.55, emit=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True; t = m.node_tree; t.nodes.clear()
    b = t.nodes.new("ShaderNodeBsdfPrincipled"); mo = t.nodes.new("ShaderNodeOutputMaterial"); t.links.new(b.outputs[0], mo.inputs[0])
    b.inputs["Base Color"].default_value = (*col, 1); b.inputs["Roughness"].default_value = rough
    b.inputs["Emission Color"].default_value = (*col, 1); b.inputs["Emission Strength"].default_value = emit
    return m
CLAY = simple_mat("st_clay", (0.55, 0.52, 0.50)); DARK = simple_mat("st_dark", (0.045, 0.047, 0.055), 0.45); BONE = simple_mat("st_bone", (0.15, 0.85, 1.0), 0.5, 1.5)
WIRE = simple_mat("st_wire", (0.50, 0.48, 0.47)); t = WIRE.node_tree
wf = t.nodes.new("ShaderNodeWireframe"); wf.use_pixel_size = True; wf.inputs["Size"].default_value = 0.7
mx = t.nodes.new("ShaderNodeMix"); mx.data_type = 'RGBA'; t.links.new(wf.outputs[0], mx.inputs[0])
mx.inputs[6].default_value = (0.74, 0.72, 0.70, 1); mx.inputs[7].default_value = (0.02, 0.03, 0.06, 1)
t.links.new(mx.outputs[2], next(n for n in t.nodes if n.type == "BSDF_PRINCIPLED").inputs["Base Color"])

lrig = bpy.data.objects.new("lrig", None); scn.collection.objects.link(lrig); SUNS = {}
for nm, rot in (("key", (55, 0, -40)), ("fill", (70, 0, 60)), ("rim", (120, 0, 170))):
    L = bpy.data.lights.new(nm, 'SUN'); L.angle = 0.3
    o = bpy.data.objects.new(nm, L); o.rotation_euler = [math.radians(x) for x in rot]; o.parent = lrig; scn.collection.objects.link(o); SUNS[nm] = L
def lights(key, fill, rim): SUNS["key"].energy, SUNS["fill"].energy, SUNS["rim"].energy = key, fill, rim

cam = bpy.data.objects.new("stcam", bpy.data.cameras.new("stcam")); scn.collection.objects.link(cam); scn.camera = cam
cam.data.lens = 50; cam.data.clip_end = 100
def aim(az=35.0, dist=4.25, elev=0.14, tgt=(0, 0, 0.90)):
    A = math.radians(az); T = Vector(tgt); pos = T + Vector((math.sin(A), -math.cos(A), elev)).normalized() * dist
    cam.location = pos; cam.rotation_euler = (T - pos).to_track_quat('-Z', 'Y').to_euler(); lrig.rotation_euler = (0, 0, A)
aim()

MESH = [o for o in scn.objects if o.type == 'MESH']
MODEL = ("skin", "suckers", "mucus", "eye_R", "eye_L", "cornea_R", "cornea_L", "lid_up_R", "lid_lo_R", "lid_up_L", "lid_lo_L")
def visible(names):
    for o in MESH: o.hide_render = o.name not in names
def ctrl(**kw):
    c = bpy.data.objects["CTRL"]
    for k, v in kw.items(): c[k] = v
    c.update_tag(); scn.frame_set(scn.frame_current)
def render(name, override=None):
    bpy.context.view_layer.material_override = override
    r.filepath = os.path.join(W, "stages", name + ".png"); bpy.ops.render.render(write_still=True); print("STAGE", name, flush=True)
def want(k): return only is None or k in only
scn.frame_set(8)
NOCORNEA = tuple(n for n in MODEL if not n.startswith("cornea"))

if want("02"):
    eevee(); world((0.10, 0.10, 0.11), 1.0); lights(3.0, 1.2, 2.5); visible(("blockout",)); render("02_clay_blockout", CLAY)
if want("03"):
    eevee(); world((0.10, 0.10, 0.11), 1.0); lights(3.0, 1.2, 2.5); visible(NOCORNEA); render("03_sculpted_clay", CLAY)
if want("04"):
    # base cage (268k quads) before the displacement subdivision; close on the head so single quads are a few pixels wide
    cp = cam.location.copy(); e = min((bpy.data.objects[n].matrix_world.translation for n in ("eye_R", "eye_L")), key=lambda v: (v - cp).length)
    aim(dist=1.55, tgt=(e.x * 0.7, e.y * 0.7, e.z + 0.05))
    cycles(32); world((0.10, 0.10, 0.11), 1.0); lights(3.0, 1.2, 2.5); visible(tuple("skin_base" if n == "skin" else n for n in NOCORNEA)); render("04_wireframe", WIRE)
    aim()
if want("05"):
    eevee(48); world((0.035, 0.037, 0.045), 1.0); lights(2.4, 0.9, 1.8); visible(MODEL); ctrl(glow=0.03, ignite=2.0, eyeglow=0.30, pupil=0.55); render("05_materials")
if want("06"):
    eevee(48); world((0.0, 0.004, 0.006), 1.0); lights(0.10, 0.04, 0.55); visible(MODEL); ctrl(glow=1.25, ignite=2.0, eyeglow=1.0, pupil=0.35)
    kpost.build_post(scn, bloom=0.6, vignette=0.3, dispersion=0.006, grain=0.0); render("06_glow_on"); r.use_compositing = False
if want("07"):
    eevee(); world((0.02, 0.022, 0.028), 1.0); lights(2.2, 0.8, 2.6); visible(NOCORNEA); render("_07_body", DARK)
    world((0, 0, 0), 0.0); lights(0, 0, 0); visible(("bones_viz",)); render("_07_bones", BONE)
    S = os.path.join(W, "stages")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", os.path.join(S, "_07_body.png"), "-i", os.path.join(S, "_07_bones.png"),
                    "-filter_complex", "[0][1]blend=all_mode=screen", os.path.join(S, "07_rig_bones.png")])
    for n in ("_07_body.png", "_07_bones.png"): os.remove(os.path.join(S, n))
print("STAGES DONE")
