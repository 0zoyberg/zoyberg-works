## Restart note

At about 19:53 this run (Opus 5.5) collided with another agent working in the shared folder `~/zoyberg-work/pharos-fable`: its own `build.py` replaced this run's script, and a test run hung on that foreign script. The collision was found at about 19:58. The run moved to `~/zoyberg-work/pharos-opus` at 19:59:40, and the script was rewritten there and reproduced the earlier state at 20:04:31. Time lost to the collision and restart: **about 11.5 min** (19:53 to 20:04:31). No outputs from the other folder were used.
