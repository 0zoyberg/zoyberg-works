"""Camera, timing, render settings. Do not edit.
In a scene script:  import sys, os; sys.path.insert(0, os.getcwd()); import setup; setup.apply()
Then:  setup.render(1, 276)   or   setup.render(1, 276, folder="out/clay")
1 unit = 1 m. Shelf surface is Z = 0. The camera sits at the back of the fridge and looks out: +Y is the kitchen."""
import bpy, os, math
from mathutils import Vector

ROOT = os.path.dirname(os.path.abspath(__file__))
FRAMES, FPS = 276, 24
CAM, AIM = Vector((0.040, 0.050, 0.105)), Vector((-0.048, 0.40, 0.050))
HINGE = Vector((0.29, 0.50, 0.0))

def _keys(f, keys):
    if f <= keys[0][0]: return keys[0][1]
    for (a, x), (b, y) in zip(keys, keys[1:]):
        if f <= b:
            t = (f - a) / (b - a); t = t * t * (3 - 2 * t)
            return x + (y - x) * t if not isinstance(x, tuple) else tuple(p + (q - p) * t for p, q in zip(x, y))
    return keys[-1][1]

def door(f):
    """Opening angle in degrees. Rotate the closed door about HINGE around Z by minus this angle."""
    return _keys(f, [(2, 0.0), (12, 5.0), (18, 3.5), (38, 40.0), (46, 38.0), (226, 38.0), (252, 0.0)])

def lamp(f):
    """Fridge lamp 0..1. It clicks on when the door leaves its switch and off when it comes back."""
    return 1.0 if 8 <= f < 250 else 0.0

PAW = [(66, (-0.3, 0.66, -0.12)), (80, (-0.21, 0.5, 0.05)), (92, (-0.17, 0.44, 0.012)), (108, (-0.17, 0.44, 0.012)), (118, (-0.12, 0.36, 0.06)), (126, (-0.02, 0.33, 0.01)), (134, (-0.05, 0.36, 0.045)), (142, (0.0, 0.3, 0.012)), (150, (-0.05, 0.34, 0.05)), (160, (-0.055, 0.265, 0.03)), (170, (-0.055, 0.265, 0.022)), (202, (-0.19, 0.47, 0.024)), (216, (-0.3, 0.66, -0.12))]
def paw(f):
    """Centre of the paw pad. It lands on the shelf edge and waits, pats the wrong thing twice, then hooks the ham at 170 and drags it out."""
    return Vector(_keys(f, PAW))

def ham(f):
    """Offset of the ham slice from its start: it follows the paw from frame 170."""
    return Vector((0, 0, 0)) if f <= 170 else paw(f) - paw(170)

def apply():
    sc = bpy.context.scene
    old = bpy.data.objects.get("SHARED_CAM")
    if old: bpy.data.objects.remove(old, do_unlink=True)
    cam = bpy.data.objects.new("SHARED_CAM", bpy.data.cameras.new("SHARED_CAM"))
    sc.collection.objects.link(cam)
    cam.data.sensor_fit, cam.data.sensor_width, cam.data.lens, cam.data.clip_start = "HORIZONTAL", 36, 32, 0.005
    cam.location = CAM; cam.rotation_mode = "QUATERNION"
    cam.rotation_quaternion = (AIM - CAM).to_track_quat("-Z", "Y")
    sc.camera, sc.frame_start, sc.frame_end = cam, 1, FRAMES
    r = sc.render
    r.fps, r.resolution_x, r.resolution_y, r.resolution_percentage = FPS, 1080, 1350, 100
    r.engine = "CYCLES"; r.use_motion_blur, r.motion_blur_shutter = True, 0.5
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "METAL"; prefs.get_devices()
    for d in prefs.devices: d.use = d.type == "METAL"
    c = sc.cycles
    c.device, c.samples, c.use_adaptive_sampling = "GPU", 128, True
    c.use_denoising, c.denoiser = True, "OPENIMAGEDENOISE"
    return cam

def render(a, b, folder="out/frames", step=1):
    """Skips frames that already exist, so an interrupted render can be restarted."""
    sc = bpy.context.scene
    d = os.path.join(ROOT, folder); os.makedirs(d, exist_ok=True)
    sc.render.image_settings.file_format = "PNG"
    for f in range(a, b + 1, step):
        p = os.path.join(d, f"{f:04d}.png")
        if os.path.exists(p): continue
        sc.frame_set(f); sc.render.filepath = p
        bpy.ops.render.render(write_still=True)
