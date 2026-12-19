"""Render the film from the saved scene (lets several Blender processes share the work):
    blender -b smilodon.blend -P film.py -- 1 900 2      frames 1,3,5,...   (another process: -- 2 900 2)
    blender -b smilodon.blend -P film.py -- encode       PNG frames -> film/film.mp4 (H.264, 30 fps)
Frames that already exist are skipped, so an interrupted render simply resumes."""
import bpy, sys, os, time, subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
argv = sys.argv[sys.argv.index('--') + 1:]
FR = os.path.join(HERE, 'film', 'frames'); os.makedirs(FR, exist_ok=True)

if argv[0] == 'encode':
    missing = [f for f in range(1, 901) if not os.path.exists(os.path.join(FR, 'f_%04d.png' % f))]
    if missing: print('missing frames:', missing[:20], '...' if len(missing) > 20 else ''); sys.exit(1)
    subprocess.run(['/opt/homebrew/bin/ffmpeg', '-y', '-loglevel', 'error', '-framerate', '30', '-start_number', '1', '-i', os.path.join(FR, 'f_%04d.png'),
                    '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '15', '-preset', 'slow', '-movflags', '+faststart',
                    os.path.join(HERE, 'film', 'film.mp4')], check=True)
    print('film/film.mp4 written')
else:
    sc = bpy.context.scene; pat = os.path.join(FR, 'f_%04d.png')
    if argv[0] == 'preview':                      # half size, every 3rd frame: -- preview [first] [last]
        PV = os.path.join(HERE, 'film', 'preview'); os.makedirs(PV, exist_ok=True); pat = os.path.join(PV, 'p_%04d.png')
        a = int(argv[1]) if len(argv) > 1 else 1; b = int(argv[2]) if len(argv) > 2 else 900; step = 3
        sc.render.resolution_percentage = 50; sc.eevee.taa_render_samples = 12
    else:
        a, b = int(argv[0]), int(argv[1]); step = int(argv[2]) if len(argv) > 2 else 1
        sc.render.resolution_percentage = 100; sc.eevee.taa_render_samples = int(argv[3]) if len(argv) > 3 else 20
    t0 = time.time(); n = 0
    for f in (range(a, b + 1, step) if step > 0 else range(a, b - 1, step)):
        p = pat % f
        if os.path.exists(p): continue
        t = time.time(); sc.frame_set(f); sc.render.filepath = p; bpy.ops.render.render(write_still=True); n += 1
        print('[film] frame %d  %.1fs  (avg %.1fs)' % (f, time.time() - t, (time.time() - t0) / n), flush=True)
    print('[film] range done')
