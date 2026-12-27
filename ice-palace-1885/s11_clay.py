# The same 240 frames in plain grey (Workbench, no textures), out/clay/, then out/clay.mp4. Resumes. Optional arguments after --: single frames for a test.
import sys,os,subprocess;sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import palace as P,bpy
P.setup(1080,1350,8,.1);S=P.S;S.render.engine='BLENDER_WORKBENCH';h=S.display.shading;h.light='STUDIO';h.color_type='SINGLE';h.single_color=(.62,.62,.62);h.show_shadows=True;h.shadow_intensity=.35;h.show_cavity=True;h.background_type='VIEWPORT';h.background_color=(.16,.16,.17);S.display.render_aa='5';S.view_settings.view_transform='Standard';S.view_settings.look='None';S.render.use_motion_blur=False
S.render.film_transparent=False
for o in S.objects:
    if o.name[:4] in('puff','fros','PUF0') or o.name.startswith('ground') or o.name.startswith('core'): o.hide_render=True
P.MIR.scale=(0,0,0)          # the mirrored copy of the burst is only for reflections
os.makedirs(P.R+'/out/clay',exist_ok=True);a=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [];T=P.render([int(x) for x in a] or list(range(1,241)),P.R+'/out/clay/f%04d.jpg','JPEG')
if all(os.path.exists(P.R+'/out/clay/f%04d.jpg'%f) for f in range(1,241)): subprocess.run(['ffmpeg','-v','error','-y','-framerate','24','-i',P.R+'/out/clay/f%04d.jpg','-vf','scale=in_range=pc:out_range=tv:out_color_matrix=bt709,format=yuv420p','-c:v','libx264','-crf','16','-color_range','tv','-color_primaries','bt709','-color_trc','bt709','-colorspace','bt709','-movflags','+faststart','-an',P.R+'/out/clay.mp4'],check=True);print('MP4')
