#!/bin/sh
B=/Applications/Blender.app/Contents/MacOS/Blender
caffeinate -i $B -b anim.blend -P src/render_anim.py -- prev_frames BLENDER_EEVEE 540 16 1-360 2>&1 | grep -E "rror|line" ; ls prev_frames | wc -l
