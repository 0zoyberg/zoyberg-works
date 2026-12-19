# render_film.py - renders the film from smilodon.blend.
#   blender -b smilodon.blend -P render_film.py -- preview [A B]   50 %, every 3rd frame -> dev/preview/
#   blender -b smilodon.blend -P render_film.py -- full [A B]      100 %, frames A..B   -> film/frames/
#   blender -b smilodon.blend -P render_film.py -- encode          film/frames -> film/film.mp4 (H.264, 30 fps)
#   blender -b smilodon.blend -P render_film.py -- time F1 F2..    full-res timing of single frames -> dev/time/
# Existing frames are skipped, so a render can be resumed / split into chunks (fresh process per chunk keeps
# memory low on a 16 GB machine): see render_film.sh.
import bpy, sys, os, time, subprocess, shutil
HERE = os.path.dirname(os.path.abspath(bpy.data.filepath))
argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
mode = argv[0] if argv else 'preview'
nums = [int(a) for a in argv[1:] if a.isdigit()]
sc = bpy.context.scene
sc.camera = bpy.data.objects['CAM']
r = sc.render
r.image_settings.file_format = 'PNG'
r.image_settings.color_mode = 'RGB'
r.use_overwrite = False
r.use_placeholder = True


def ffmpeg():
    for c in ('/opt/homebrew/bin/ffmpeg', '/usr/local/bin/ffmpeg', shutil.which('ffmpeg') or ''):
        if c and os.path.exists(c):
            return c
    raise RuntimeError('ffmpeg not found')


def animate(out, prefix, pct, step, a, b):
    os.makedirs(out, exist_ok=True)
    r.resolution_percentage = pct
    sc.frame_step = step
    # keep the every-3rd grid aligned to frame 1 for any chunk start
    a = a + ((1 - a) % step)
    sc.frame_start, sc.frame_end = a, b
    r.filepath = os.path.join(out, prefix + '####')
    t0 = time.time(); bpy.ops.render.render(animation=True)
    print(f'RENDERED {mode} {a}-{b} in {time.time() - t0:.0f}s', flush=True)


if mode == 'time':
    r.resolution_percentage = 100
    out = os.path.join(HERE, 'dev', 'time'); os.makedirs(out, exist_ok=True)
    for f in nums:
        sc.frame_set(f)
        r.filepath = os.path.join(out, f'f_{f:04d}.png')
        t0 = time.time(); bpy.ops.render.render(write_still=True)
        print(f'TIME frame {f}: {time.time() - t0:.1f}s', flush=True)
elif mode == 'preview':
    a, b = (nums + [1, 900])[:2] if len(nums) >= 2 else (1, 900)
    animate(os.path.join(HERE, 'dev', 'preview'), 'p_', 50, 3, a, b)
elif mode == 'full':
    a, b = (nums[0], nums[1]) if len(nums) >= 2 else (1, 900)
    animate(os.path.join(HERE, 'film', 'frames'), 'f_', 100, 1, a, b)
elif mode == 'encode':
    frames = os.path.join(HERE, 'film', 'frames')
    missing = [f for f in range(1, 901) if not os.path.exists(os.path.join(frames, f'f_{f:04d}.png'))
               or os.path.getsize(os.path.join(frames, f'f_{f:04d}.png')) == 0]
    if missing:
        print('ENCODE missing frames:', missing[:20], len(missing), flush=True)
    else:
        mp4 = os.path.join(HERE, 'film', 'film.mp4'); tmp = os.path.join(HERE, 'film', 'film_tmp.mp4')
        subprocess.run([ffmpeg(), '-y', '-loglevel', 'error', '-framerate', '30', '-start_number', '1',
                        '-i', os.path.join(frames, 'f_%04d.png'), '-c:v', 'libx264', '-preset', 'slow', '-crf', '17',
                        '-pix_fmt', 'yuv420p', '-movflags', '+faststart', '-r', '30', tmp], check=True)
        os.replace(tmp, mp4)      # film.mp4 appears only when complete
        print('FILM written', mp4, flush=True)

sys.stdout.flush()
os._exit(0)   # Metal teardown sometimes hangs in background mode
