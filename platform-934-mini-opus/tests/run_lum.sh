/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup -P tests/lum.py -- "$@" 2>&1 | grep RGB
