"""Render look shared by the stills and the video: cut-away side view, glass cup, dark coffee, #F4F2EE background.
Used from sim.py (inside Blender). The camera looks along +Y, walking direction x is to the right."""
import bpy, bmesh, math

BG = (0xF4 / 255, 0xF2 / 255, 0xEE / 255)

def _srgb_to_lin(c):
    return tuple(((v / 12.92) if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4) for v in c)

def _mat(name):
    m = bpy.data.materials.new(name); m.use_nodes = True
    return m, m.node_tree.nodes["Principled BSDF"]

def _set(bsdf, key, val):
    if key in bsdf.inputs: bsdf.inputs[key].default_value = val

def setup(scene, dom, cup_effector, flow_obj, R, HC, WALL, BOTTOM, half, zmin, zmax, res=1080, samples=64, cutaway=True, revolve=None, box=None):
    # ---- engine
    scene.render.engine = "CYCLES"
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        prefs.compute_device_type = "METAL"; prefs.get_devices()
        for dv in prefs.devices: dv.use = True
        scene.cycles.device = "GPU"
    except Exception as e:
        print("look: GPU not available, CPU render:", e)
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 12; scene.cycles.transmission_bounces = 12; scene.cycles.glossy_bounces = 6
    scene.cycles.caustics_refractive = False; scene.cycles.caustics_reflective = False
    scene.render.resolution_x = res; scene.render.resolution_y = res; scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "Standard"; scene.view_settings.look = "None"
    # ---- world = flat background colour
    w = bpy.data.worlds.new("W"); w.use_nodes = True; scene.world = w
    bgn = w.node_tree.nodes["Background"]; bgn.inputs[0].default_value = (*_srgb_to_lin(BG), 1); bgn.inputs[1].default_value = 1.0
    # ---- materials
    coffee, b = _mat("Coffee")
    _set(b, "Base Color", (0.035, 0.014, 0.007, 1)); _set(b, "Roughness", 0.25); _set(b, "IOR", 1.33)
    glass, b = _mat("Glass")
    _set(b, "Base Color", (0.80, 0.88, 0.92, 1)); _set(b, "Roughness", 0.02); _set(b, "IOR", 1.47)
    _set(b, "Transmission Weight", 1.0); _set(b, "Transmission", 1.0)
    dom.data.materials.clear(); dom.data.materials.append(coffee)
    for ps in dom.particle_systems: ps.settings.render_type = "NONE"
    # ---- visible cup = copy of the collision cup (the collision object itself is hidden from the render)
    cup_effector.hide_render = True
    flow_obj.hide_render = True          # the liquid source shape must not show (it sits where the coffee starts)
    prof = [(0, -BOTTOM), (R + WALL, -BOTTOM), (R + WALL, HC), (R, HC), (R, 0), (0, 0)]
    vis = revolve("CupGlass", prof, 192)
    for p in vis.data.polygons: p.use_smooth = False
    vis.data.materials.append(glass)
    # ---- cut-away: remove everything in front of the plane y = 0
    if cutaway:
        big = 10 * half
        cutter = box("Cutter", -big, big, -big, 0.0, zmin - big, zmax + big)
        cutter.hide_render = True; cutter.display_type = "WIRE"
        for ob in (dom, vis):
            bo = ob.modifiers.new("Cut", "BOOLEAN"); bo.operation = "DIFFERENCE"; bo.object = cutter
            try: bo.solver = "EXACT"
            except Exception: pass
    # ---- camera: orthographic side view
    cam_d = bpy.data.cameras.new("Cam"); cam_d.type = "ORTHO"
    cam_d.ortho_scale = 1.22 * max(2 * half, zmax - zmin)
    cam_d.clip_start = 0.01; cam_d.clip_end = 10
    cam = bpy.data.objects.new("Cam", cam_d); scene.collection.objects.link(cam)
    cam.location = (0.0, -1.0, 0.5 * (zmin + zmax)); cam.rotation_euler = (math.radians(90), 0, 0)
    scene.camera = cam
    # ---- lights: soft key from the upper left front, weak fill
    for name, loc, energy, size in (("Key", (-0.35, -0.6, 0.55), 6.0, 0.5), ("Fill", (0.5, -0.5, 0.1), 1.5, 0.6)):
        ld = bpy.data.lights.new(name, "AREA"); ld.energy = energy; ld.size = size
        lo = bpy.data.objects.new(name, ld); scene.collection.objects.link(lo); lo.location = loc
        con = lo.constraints.new("TRACK_TO"); con.target = vis; con.track_axis = "TRACK_NEGATIVE_Z"; con.up_axis = "UP_Y"
    return cam
