# kprev.py — quick frames + contact sheet.  Blender -b kraken_shots_std.blend --python kprev.py -- <tag> <engine> <scale> <samples> <f1,f2,...> [cols]
import bpy, sys, os, time, subprocess
sys.path.insert(0, os.path.expanduser("~/zoyberg-work/kraken-fable"))
import kspec, kscene
a = sys.argv[sys.argv.index("--") + 1:]
tag, engine, scale, samples = a[0], a[1], int(a[2]), int(a[3]); frames = [int(x) for x in a[4].split(",")]; cols = int(a[5]) if len(a) > 5 else 4
scn = bpy.context.scene; kscene.setup_render(engine, samples, scale)
if os.environ.get("KNOMB"): scn.render.use_motion_blur = False
if os.environ.get("KNOVOL"):
    nt = scn.world.node_tree; [nt.links.remove(l) for l in list(nt.links) if l.to_socket.name == "Volume"]
if os.environ.get("KPOST"):
    import kpost; kpost.build_post(scn, bloom=float(os.environ.get("KBLOOM", 0.55)), keep_black=bool(os.environ.get("KBLACK")))
outs = []; times = []
for f in frames:
    scn.frame_set(f); scn.render.filepath = os.path.join(kspec.W, "renders", "prev_%s_%04d.png" % (tag, f))
    t = time.time(); bpy.ops.render.render(write_still=True); times.append(time.time() - t); outs.append(scn.render.filepath)
print("PREV times", ["%.1f" % t for t in times])
rows = (len(outs) + cols - 1) // cols
sheet = os.path.join(kspec.W, "renders", "sheet_%s.png" % tag)
subprocess.run(["ffmpeg", "-v", "error", "-y", "-pattern_type", "glob", "-i", os.path.join(kspec.W, "renders", "prev_%s_*.png" % tag),
                "-vf", "scale=360:-1,tile=%dx%d" % (cols, rows), "-frames:v", "1", sheet])
print("SHEET", sheet)
