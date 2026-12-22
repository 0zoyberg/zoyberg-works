"""One Mantaflow (FLIP) run of coffee in a carried mug, simulated in the CUP'S FRAME.
usage:  Blender -b --python sim.py -- params.json
The cup is a static obstacle in a small domain; walking enters as scene gravity that changes every frame:
g_eff(t) = (-a_x(t), 0, -9.81 - a_z(t)),  a = cup acceleration from forcing.py.
Result JSON: spilled mL (drop of the in-cup volume, see SPILL METHOD below), first-spill step, per-frame traces.
"""
import bpy, bmesh, sys, os, json, time, math
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import forcing

P = json.load(open(sys.argv[sys.argv.index("--") + 1]))
RUN_ID = P["id"]
CUP = P["cup"]                         # {"name":..., "diam": m, "height": m}
R = CUP["diam"] / 2.0
HC = CUP["height"]
WALL = P.get("wall", 0.004)
BOTTOM = P.get("bottom", 0.006)
FILL = P["fill"]                       # liquid depth / inner height
H_LIQ = FILL * HC
DX = P.get("dx", 0.003)               # target cell size [m]
FPS = P.get("fps", 40)
MODE = P.get("mode", "walk")           # walk | impulse | still
GUTTER = P.get("gutter", 0.0125)       # free space around the cup where spilled liquid falls
HEAD = P.get("head", 0.03)             # free space above the rim
FLOOR = P.get("floor", 0.015)          # free space under the cup
CACHE = os.path.join(HERE, P.get("cache_dir", os.path.join("cache", RUN_ID)))
OUT = os.path.join(HERE, P.get("out", os.path.join("runs", RUN_ID + ".json")))
PPC = P.get("particle_number", 2) ** 3   # particles per full cell
SPILL_THRESH_ML = P.get("spill_thresh_ml", 0.1)

# ---------------- forcing ----------------
if MODE == "walk":
    F = forcing.walk_forcing(P["step_freq"], P.get("n_steps", 20), FPS, P.get("noise", "off"), P.get("seed", 0),
                             startup=P.get("startup", True), speed=P.get("speed"), settle=P.get("settle", 1.5),
                             ramp_steps=P.get("ramp_steps", 2))
elif MODE == "impulse":
    F = forcing.impulse_forcing(P.get("duration", 3.0), FPS, P.get("a0", 1.5), P.get("t0", 0.1), P.get("tau", 0.05))
elif MODE == "tilt":
    F = forcing.tilt_forcing(P["a_max"], FPS, P.get("t_ramp", 2.0), P.get("t_hold", 1.0), P.get("settle", 1.5))
else:
    F = forcing.impulse_forcing(P.get("duration", 3.0), FPS, 0.0)
NF = len(F["t"])

# ---------------- scene ----------------
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.fps = FPS
scene.frame_start = 1
scene.frame_end = NF
scene.use_gravity = True
scene.gravity = (0, 0, -forcing.G)

half = R + WALL + GUTTER
zmin, zmax = -(BOTTOM + FLOOR), HC + HEAD
# snap the domain to whole cells
nx = int(math.ceil(2 * half / DX)); nz = int(math.ceil((zmax - zmin) / DX))
half = nx * DX / 2.0; zmax = zmin + nz * DX
res_max = max(nx, nz)

def add_mesh(name, verts, faces):
    me = bpy.data.meshes.new(name); me.from_pydata(verts, [], faces); me.update()
    ob = bpy.data.objects.new(name, me); scene.collection.objects.link(ob)
    bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(me); bm.free()
    return ob

def box(name, x0, x1, y0, y1, z0, z1):
    v = [(x0,y0,z0),(x1,y0,z0),(x1,y1,z0),(x0,y1,z0),(x0,y0,z1),(x1,y0,z1),(x1,y1,z1),(x0,y1,z1)]
    f = [(0,1,2,3),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]
    return add_mesh(name, v, f)

def revolve(name, profile, seg=96):
    """closed solid of revolution; profile = list of (r, z), first and last on the axis (r = 0)"""
    verts, faces, rings = [], [], []
    for (r, z) in profile:
        if r == 0:
            rings.append([len(verts)]); verts.append((0, 0, z))
        else:
            start = len(verts)
            for i in range(seg):
                a = 2 * math.pi * i / seg
                verts.append((r * math.cos(a), r * math.sin(a), z))
            rings.append(list(range(start, start + seg)))
    for a, b in zip(rings, rings[1:]):
        for i in range(seg):
            j = (i + 1) % seg
            if len(a) == 1: faces.append((a[0], b[i], b[j]))
            elif len(b) == 1: faces.append((a[i], a[j], b[0]))
            else: faces.append((a[i], a[j], b[j], b[i]))
    return add_mesh(name, verts, faces)

dom = box("Domain", -half, half, -half, half, zmin, zmax)
cup = revolve("Cup", [(0, -BOTTOM), (R + WALL, -BOTTOM), (R + WALL, HC), (R, HC), (R, 0), (0, 0)])
liq = revolve("Coffee", [(0, -BOTTOM / 2), (R + WALL / 2, -BOTTOM / 2), (R + WALL / 2, H_LIQ), (0, H_LIQ)])

m = dom.modifiers.new("Fluid", "FLUID"); m.fluid_type = "DOMAIN"
d = m.domain_settings
d.domain_type = "LIQUID"
d.resolution_max = res_max
d.use_adaptive_timesteps = True
d.cfl_condition = P.get("cfl", 4.0)
d.timesteps_max = P.get("timesteps_max", 4)
d.timesteps_min = P.get("timesteps_min", 1)
d.time_scale = 1.0
d.simulation_method = P.get("method", "FLIP")
d.flip_ratio = P.get("flip_ratio", 1.0)
d.particle_number = P.get("particle_number", 2)
# COUNT mode: particles in every liquid cell and no resampling, so the number of particles is conserved and
# "how much left the cup" is simply counted (each particle stands for V0 / N0)
COUNT = P.get("particle_mode", "band") == "count"
d.particle_min = P.get("particle_min", 0 if COUNT else PPC)
d.particle_max = P.get("particle_max", 1000 if COUNT else 16)
d.particle_radius = P.get("particle_radius", 1.2 if COUNT else 1.4)   # Mantaflow volume knob, chosen on no-spill controls (log.md)
d.particle_randomness = 0.1
d.particle_band_width = P.get("band", 1000.0 if COUNT else 3.0)      # narrow-band FLIP (Blender default): best volume conservation in our tests (log.md)
d.use_fractions = P.get("fractions", False)   # fractional obstacles make the liquid collapse at this scale (log.md)
d.delete_in_obstacle = P.get("delete_in_obstacle", not COUNT)
d.use_mesh = bool(P.get("mesh", False))
if d.use_mesh:
    d.mesh_scale = P.get("mesh_scale", 2)
    d.mesh_particle_radius = P.get("mesh_particle_radius", 2.0)
    d.use_speed_vectors = False
d.use_diffusion = False
# open sides and bottom: liquid that leaves the cup falls out of the domain (it cannot pool or flow back)
OPEN = P.get("open_borders", True)
for side in ("front", "back", "left", "right", "bottom"):
    setattr(d, "use_collision_border_" + side, not OPEN)
d.use_collision_border_top = True
d.cache_type = "REPLAY"
d.cache_directory = CACHE
d.cache_frame_start = 1
d.cache_frame_end = NF
d.cache_data_format = "OPENVDB"
d.openvdb_cache_compress_type = "BLOSC"

m = cup.modifiers.new("Fluid", "FLUID"); m.fluid_type = "EFFECTOR"
m.effector_settings.effector_type = "COLLISION"
m.effector_settings.use_plane_init = False
m.effector_settings.surface_distance = P.get("obs_surface_distance", 0.0)

m = liq.modifiers.new("Fluid", "FLUID"); m.fluid_type = "FLOW"
fs = m.flow_settings
fs.flow_type = "LIQUID"; fs.flow_behavior = "GEOMETRY"
fs.use_initial_velocity = False; fs.use_plane_init = False
fs.surface_distance = P.get("flow_surface_distance", 0.0)

RENDER = P.get("render")            # {"frames": [...], "dir": "stills", "prefix": "x", "samples": 64}
if RENDER:
    import look
    cam = look.setup(scene, dom, cup, liq, R, HC, WALL, BOTTOM, half, zmin, zmax, res=RENDER.get("res", 1080),
               samples=RENDER.get("samples", 64), cutaway=RENDER.get("cutaway", True), revolve=revolve, box=box)
    os.makedirs(os.path.join(HERE, RENDER.get("dir", "stills")), exist_ok=True)
    RFRAMES = set(RENDER["frames"])
    # what the compositor needs to place the picture: metres across the square image, and the camera centre
    RENDER_META = dict(res=RENDER.get("res", 1080), ortho_scale_m=cam.data.ortho_scale, cam_x_m=cam.location[0], cam_z_m=cam.location[2],
                       domain_half_m=half, zmin_m=zmin, zmax_m=zmax, cup_R_m=R, cup_height_m=HC, wall_m=WALL, bottom_m=BOTTOM)
    if RENDER.get("skip_existing"):
        RFRAMES = {f for f in RFRAMES if not os.path.exists(os.path.join(HERE, RENDER.get("dir", "stills"), f"{RENDER.get('prefix', RUN_ID)}_{f:04d}.png"))}

# surface mesh export: the bake stores the liquid surface of the listed frames; render_mesh.py draws them later.
# (Rendering inside this process changes the run slightly, log.md step 3, so picture and numbers are kept apart.)
EXPORT = P.get("export_mesh")       # {"dir": "cache/<id>/mesh", "frames": "all" | [..]}
if EXPORT:
    EXDIR = os.path.join(HERE, EXPORT["dir"]); os.makedirs(EXDIR, exist_ok=True)
    EXFRAMES = None if EXPORT.get("frames", "all") == "all" else set(EXPORT["frames"])

if P.get("save_blend"):
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, P["save_blend"]))

# ---------------- run ----------------
V0_NOM = math.pi * R * R * H_LIQ * 1e6          # mL
cellvol = None
dmin = np.array([-half, -half, zmin])
ncell = np.array([nx, nx, nz])
tr = {k: [] for k in ("v_in", "v_above", "v_out", "v_col", "n", "n_out", "comx", "zf", "zb", "flux", "n_in")}
t_wall0 = time.time()
dg = bpy.context.evaluated_depsgraph_get()

def region_volume(idx_lin, mask, cv):
    if not mask.any(): return 0.0
    c = np.bincount(idx_lin[mask])
    c = c[c > 0]
    return float(np.minimum(1.0, c / PPC).sum() * cv * 1e6)

cell = None
for f in range(1, NF + 1):
    i = f - 1
    scene.gravity = (-float(F["ax"][i]), 0.0, -forcing.G - float(F["az"][i]))
    scene.frame_set(f)
    dg = bpy.context.evaluated_depsgraph_get()
    ev = dom.evaluated_get(dg)
    if cell is None:
        res = tuple(ev.modifiers["Fluid"].domain_settings.domain_resolution)
        cell = 2 * half / res[0]
        cellvol = cell ** 3
    ps = ev.particle_systems[0]
    n = len(ps.particles)
    if n == 0:
        for k in tr: tr[k].append(0.0)
        continue
    if f == 3:
        vz = np.empty(n * 3, dtype=np.float32); ps.particles.foreach_get("velocity", vz)
        print(f"[{RUN_ID}] velocity check: |v| mean {np.abs(vz).mean():.4f} max {np.abs(vz).max():.4f}", flush=True)
    co = np.empty(n * 3, dtype=np.float32); ps.particles.foreach_get("location", co)
    co = co.reshape(-1, 3).astype(np.float64)
    ve = np.empty(n * 3, dtype=np.float32); ps.particles.foreach_get("velocity", ve)
    ve = ve.reshape(-1, 3).astype(np.float64)
    ok = np.isfinite(co).all(axis=1) & (np.abs(co) < 10).all(axis=1)
    co = co[ok]; ve = ve[ok]
    r = np.hypot(co[:, 0], co[:, 1]); z = co[:, 2]
    ijk = np.clip(np.floor((co - dmin) / cell).astype(np.int64), 0, np.array(res) - 1)
    lin = (ijk[:, 0] * res[1] + ijk[:, 1]) * res[2] + ijk[:, 2]
    # out = beyond the cup's outer wall (any height): that liquid has left the cup and falls out of the open domain
    R_OUT = R + WALL + 0.5 * cell
    out = r > R_OUT
    inside = (z < HC) & (r < R + WALL / 2)
    above = ~(out | inside)             # above the rim plane or sitting on top of the wall: may still fall back in
    # volume carried by one particle: a full cell = PPC particles = one cell volume
    cnt_all = np.bincount(lin, minlength=1)
    vol_p = cellvol * np.minimum(1.0, cnt_all[lin] / PPC) / cnt_all[lin]
    vr = (co[:, 0] * ve[:, 0] + co[:, 1] * ve[:, 1]) / np.maximum(r, 1e-9)
    # outward flux index through a 2-cell shell just outside the outer wall. NOT a calibrated volume (it overstates
    # the pour tests 1.4-3.4x, log.md): used only as a diagnostic of when liquid is leaving
    shell = out & (r < R_OUT + 2 * cell)
    tr["flux"].append(float((vol_p[shell] * np.clip(vr[shell], 0, None)).sum() / (2 * cell) * 1e6))      # mL/s
    tr["v_in"].append(region_volume(lin, inside, cellvol))
    tr["v_above"].append(region_volume(lin, above, cellvol))
    tr["v_out"].append(region_volume(lin, out, cellvol))
    tr["n"].append(int(len(co))); tr["n_out"].append(int(out.sum())); tr["n_in"].append(int(len(co) - out.sum()))
    # liquid left in the cup = sum over grid columns of the surface height (top particle of the column),
    # for all particles within the cup radius. Independent of sloshing and of particle resampling.
    incup = r < R + WALL / 2
    col = ijk[incup, 0] * res[1] + ijk[incup, 1]
    ztop = np.full(res[0] * res[1], np.nan); order = np.argsort(z[incup])
    ztop[col[order]] = z[incup][order]                 # last write wins = highest z
    tr["v_col"].append(float(np.nansum(np.clip(ztop, 0, None)) * cell * cell * 1e6))
    cupm = ~out
    tr["comx"].append(float(co[cupm, 0].mean()) if cupm.any() else 0.0)
    fr = cupm & (co[:, 0] > 0.6 * R) & (np.abs(co[:, 1]) < 0.4 * R) & (r < R + WALL / 2)
    bk = cupm & (co[:, 0] < -0.6 * R) & (np.abs(co[:, 1]) < 0.4 * R) & (r < R + WALL / 2)
    tr["zf"].append(float(np.percentile(z[fr], 97)) if fr.sum() > 10 else 0.0)
    tr["zb"].append(float(np.percentile(z[bk], 97)) if bk.sum() > 10 else 0.0)
    if RENDER and f in RFRAMES:
        t_r = time.time()
        if RENDER.get("debug"):
            me = ev.data; vz = np.array([v.co.z for v in me.vertices]); vy = np.array([v.co.y for v in me.vertices])
            mi = np.bincount([p.material_index for p in me.polygons]) if len(me.polygons) else []
            print(f"[{RUN_ID}] mesh f{f}: verts {len(me.vertices)} polys {len(me.polygons)} z {vz.min():.4f}..{vz.max():.4f} y {vy.min():.4f}..{vy.max():.4f} mat slots {len(me.materials)} idx {list(mi)} mods {[m.type for m in dom.modifiers]}", flush=True)
        scene.render.filepath = os.path.join(HERE, RENDER.get("dir", "stills"), f"{RENDER.get('prefix', RUN_ID)}_{f:04d}.png")
        bpy.ops.render.render(write_still=True)
        print(f"[{RUN_ID}] rendered frame {f} in {time.time()-t_r:.1f}s", flush=True)
    if EXPORT and (EXFRAMES is None or f in EXFRAMES):
        me = ev.data; nv, nl, npoly = len(me.vertices), len(me.loops), len(me.polygons)
        vco = np.empty(nv * 3, dtype=np.float32); me.vertices.foreach_get("co", vco)
        vi = np.empty(nl, dtype=np.int32); me.loops.foreach_get("vertex_index", vi)
        lt = np.empty(npoly, dtype=np.int32); me.polygons.foreach_get("loop_total", lt)
        sm = np.empty(npoly, dtype=bool); me.polygons.foreach_get("use_smooth", sm)
        np.savez(os.path.join(EXDIR, f"m_{f:04d}.npz"), co=vco, vi=vi, lt=lt.astype(np.int8), smooth=np.array([bool(sm.any()) if npoly else False]))
    if P.get("dump_frames") and f in P["dump_frames"]:
        np.save(os.path.join(CACHE, f"parts_{f:04d}.npy"), co.astype(np.float32))
    if f % 100 == 0:
        print(f"[{RUN_ID}] frame {f}/{NF} n={n} v_in={tr['v_in'][-1]:.1f} v_out={tr['v_out'][-1]:.2f} t={time.time()-t_wall0:.1f}s", flush=True)
wall = time.time() - t_wall0

# ---------------- results ----------------
# SPILL METHOD (log.md):
#  * in-cup volume = sum over grid columns of the surface height (highest particle of each column inside the cup).
#  * deficit = in-cup volume at the start (mean of frames 2-6) minus at the end (mean of the last 0.5 s, liquid at rest).
#  * liquid "crossed the wall" if at any frame >= SPILL_THRESH_ML sits beyond the outer wall (particle count volume).
#  * spilled_ml = deficit if liquid crossed the wall, else 0 (then the deficit is solver volume drift -> drift_ml).
#    The solver's drift inside a spilling run is measured separately by a tall-wall twin run (same liquid and
#    forcing, wall too high to spill); the sweep reports deficit(run) - deficit(twin).
#  * first spill = first frame with >= SPILL_THRESH_ML beyond the outer wall; its step number counts from the start.
v_out = np.array(tr["v_out"]); v_col = np.array(tr["v_col"]); t = F["t"]
v_first = tr["v_in"][1] + tr["v_above"][1] + tr["v_out"][1] if NF > 1 else 0.0
col0 = float(v_col[1:6].mean()); col1 = float(v_col[-int(0.5 * FPS):].mean())
crossed = bool(v_out.max() >= SPILL_THRESH_ML)
spilled = max(0.0, col0 - col1) if crossed else 0.0
idx = np.nonzero(v_out >= SPILL_THRESH_ML)[0]
first_frame = int(idx[0]) + 1 if len(idx) else 0
first_t = float(t[idx[0]]) if len(idx) else None
first_step = 0
if first_t is not None and MODE == "walk":
    st = F["step_times"]
    first_step = int(min(np.searchsorted(st, first_t, side="right"), len(st) - 1))
# particle count bookkeeping (meaningful in COUNT mode): N0 = particles at frame 2, each stands for V0_NOM / N0
N0 = int(tr["n"][1]) if NF > 1 else 1
ml_per_particle = V0_NOM / max(N0, 1)
n_in = np.array(tr["n_in"], dtype=float)
left_ml = np.maximum(0.0, (N0 - n_in)) * ml_per_particle; left_ml[0] = 0.0     # liquid no longer in the cup, per frame
spilled_count = float(left_ml[-1])
out_ml = np.array(tr["n_out"], dtype=float) * ml_per_particle
if COUNT:
    # SPILL METHOD, COUNT mode (the one used for all results from step 2 on, log.md):
    #  * liquid has crossed the wall if at any frame >= SPILL_THRESH_ML of particles are beyond the outer wall
    #  * spilled mL = (particles no longer in the cup) x V0 / N0 if liquid crossed the wall, else 0
    #  * first spill = first frame with >= SPILL_THRESH_ML beyond the outer wall
    crossed = bool(out_ml.max() >= SPILL_THRESH_ML)
    spilled = spilled_count if crossed else 0.0
    idx = np.nonzero(out_ml >= SPILL_THRESH_ML)[0]
    first_frame = int(idx[0]) + 1 if len(idx) else 0
    first_t = float(t[idx[0]]) if len(idx) else None
    first_step = 0
    if first_t is not None and MODE == "walk":
        first_step = int(min(np.searchsorted(F["step_times"], first_t, side="right"), len(F["step_times"]) - 1))
res_out = dict(
    particle_mode=("count" if COUNT else "band"), n0=N0, ml_per_particle=ml_per_particle, spilled_count_ml=spilled_count,
    particles_lost_total=int(N0 - tr["n"][-1]), level_change_ml=float(col1 - col0), level_drift_ml=float((col1 - col0) + spilled_count),
    outside_peak_count_ml=float(out_ml.max()),
    id=RUN_ID, params=P, blender=bpy.app.version_string, mode=MODE,
    cup=dict(R=R, height=HC, wall=WALL), fill=FILL, liquid_depth=H_LIQ,
    volume_nominal_ml=V0_NOM, volume_measured_frame2_ml=v_first,
    volume_end_total_ml=float(tr["v_in"][-1] + tr["v_above"][-1] + tr["v_out"][-1]),
    slosh_freq_analytic_hz=forcing.slosh_freq(R, H_LIQ),
    grid=dict(resolution=list(res), cell_m=cell, domain=[2 * half, 2 * half, zmax - zmin]),
    fps=FPS, frames=NF, duration_walk_s=F["duration"], speed_mps=F.get("speed"),
    amp=F.get("amp"), noise_rms_x=F.get("noise_rms_x"), noise_rms_z=F.get("noise_rms_z"), step_cv=F.get("step_cv"),
    step_times=[float(x) for x in F["step_times"]],
    spilled_ml=spilled, crossed_wall=crossed, drift_ml=(0.0 if crossed else col0 - col1), col_volume_start_ml=col0, col_volume_end_ml=col1, raw_deficit_ml=col0 - col1,
    outside_peak_ml=float(v_out.max()), outside_end_ml=float(v_out[-1]), outflow_index=float(np.sum(tr["flux"]) / FPS),
    first_spill_frame=first_frame, first_spill_t=first_t, first_spill_step=first_step,
    spill_thresh_ml=SPILL_THRESH_ML, wall_seconds=wall, particles_start=int(tr["n"][1]), particles_end=int(tr["n"][-1]),
    trace=dict(t=[round(float(x), 5) for x in t], ax=[round(float(x), 4) for x in F["ax"]], az=[round(float(x), 4) for x in F["az"]],
               v_in=[round(x, 3) for x in tr["v_in"]], v_above=[round(x, 3) for x in tr["v_above"]],
               v_out=[round(x, 3) for x in tr["v_out"]], v_col=[round(x, 3) for x in tr["v_col"]], flux=[round(x, 3) for x in tr["flux"]], n_out=tr["n_out"], comx=[round(x, 6) for x in tr["comx"]],
               zf=[round(x, 5) for x in tr["zf"]], zb=[round(x, 5) for x in tr["zb"]], left_ml=[round(float(x), 3) for x in left_ml]),
)
if MODE == "walk":
    # per-step summary (always saved): in-cup volume at the end of each step, most liquid seen beyond the wall
    # during the step, highest surface at the front/back wall during the step
    st = F["step_times"]; top = np.maximum(np.array(tr["zf"]), np.array(tr["zb"]))
    ps_vcol, ps_out, ps_top = [], [], []
    for k in range(len(st) - 1):
        mk = np.nonzero((t >= st[k]) & (t < st[k + 1]))[0]
        ps_vcol.append(round(float(v_col[mk[-1]]), 2)); ps_out.append(round(float(v_out[mk].max()), 3)); ps_top.append(round(float(top[mk].max()) * 1000, 2))
    ps_left = [round(float(left_ml[np.nonzero((t >= st[k]) & (t < st[k + 1]))[0][-1]]), 3) for k in range(len(st) - 1)]
    res_out["per_step"] = dict(v_col_end_ml=ps_vcol, outside_max_ml=ps_out, surface_max_mm=ps_top, spilled_so_far_ml=ps_left)
res_out["geom"] = dict(domain_half_m=half, zmin_m=zmin, zmax_m=zmax, cup_R_m=R, cup_height_m=HC, wall_m=WALL, bottom_m=BOTTOM)
if RENDER:
    res_out["render_meta"] = RENDER_META
if P.get("trace_mode", "full") == "steps":
    del res_out["trace"]
os.makedirs(os.path.dirname(OUT), exist_ok=True)
json.dump(res_out, open(OUT, "w"))
print(f"[{RUN_ID}] DONE spilled={spilled:.2f} mL (count {spilled_count:.2f}, level deficit {col0-col1:+.2f}, N {N0}->{tr["n"][-1]}, crossed {crossed}, outside peak {v_out.max():.2f}) first_step={first_step} V0nom={V0_NOM:.1f} Vmeas={v_first:.1f} Vend={res_out['volume_end_total_ml']:.1f} wall={wall:.1f}s grid={res} cell={cell*1000:.2f}mm", flush=True)
