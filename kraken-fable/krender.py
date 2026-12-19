# krender.py — final render of one shot.  Blender -b kraken_shots_std.blend --python krender.py -- <shot> [first_frame last_frame]
# Shots 2 and 3 (eye macro, tentacle close-up): Cycles Metal, 12 samples + OIDN. Shots 1, 4, 5 (wide): EEVEE raytracing + volumetrics, 16 samples.
# Frames already on disk are skipped, so the render can be resumed.
import bpy, sys, os, time
sys.path.insert(0, os.path.expanduser("~/zoyberg-work/kraken-fable"))
import kspec, kscene, kanim, kpost
a = sys.argv[sys.argv.index("--") + 1:]; shot = int(a[0]); f0, f1 = kanim.SH[shot]
if len(a) > 2: f0, f1 = int(a[1]), int(a[2])
scn = bpy.context.scene
CYC = shot in (2, 3)
kscene.setup_render('CYCLES' if CYC else 'EEVEE', 12 if CYC else 16, 100)
if shot == 2:                                             # eye macro: no water haze between lens and eye (30 cm), saves half the time
    nt = scn.world.node_tree; [nt.links.remove(l) for l in list(nt.links) if l.to_socket.name == "Volume"]
kpost.build_post(scn, bloom=0.22 if shot == 2 else 0.55, keep_black=(shot == 2))
out = os.path.join(kspec.W, "frames", "shot%d" % shot); os.makedirs(out, exist_ok=True)
T = time.time(); n = 0
for f in range(f0, f1 + 1):
    fp = os.path.join(out, "%04d.png" % f)
    if os.path.exists(fp): continue
    if shot == 5 and f >= kanim.IMPACT: continue          # cut to black on impact: these frames are black in the edit
    scn.frame_set(f); scn.render.filepath = fp; t = time.time(); bpy.ops.render.render(write_still=True); n += 1
    print("FRAME %d %.1fs" % (f, time.time() - t), flush=True)
print("SHOT %d DONE frames %d seconds %.1f" % (shot, n, time.time() - T), flush=True)
with open(os.path.join(kspec.W, "logs", "render_times.txt"), "a") as fh: fh.write("shot %d frames %d seconds %.1f\n" % (shot, n, time.time() - T))
