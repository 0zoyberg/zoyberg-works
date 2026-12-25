#!/bin/zsh
# usage: ./run.sh step.py [args]   one Blender at a time
cd "$(dirname "$0")"
/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python-exit-code 1 -P "$1" -- "${@:2}" 2>&1 | grep -vE '^$|DeprecationWarning|^  (s|n|bpy|m|sc|w)\.|Blender quit|^Blender 5|\| (Sample|Synchronizing|Updating|Loading|Initializing|Path Tracing|Denoising|Compositing|Finished|Rendering)' 
