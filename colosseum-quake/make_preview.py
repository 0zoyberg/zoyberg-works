# 10 s preview from the final frames: 2.5 s of the grid, 6 s of the best run around the collapse, 1.5 s of the end.
import os, shutil, subprocess, wave
import numpy as np
segs = [(60, 135), (180 + 150, 180 + 330), (570 + 60, 570 + 105)]
d = "out/preview_frames"
shutil.rmtree(d, ignore_errors=True) if False else None
os.makedirs(d, exist_ok=True)
for f in os.listdir(d):
    os.unlink(os.path.join(d, f))
w = wave.open("out/audio.wav"); sr = w.getframerate()
a = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").reshape(-1, 2).astype(np.float32)
k, parts = 0, []
for s0, s1 in segs:
    for g in range(s0, s1):
        os.symlink(os.path.abspath(f"out/frames_final/f_{g:04d}.jpg"), f"{d}/p_{k:04d}.jpg"); k += 1
    seg = a[int(s0 / 30 * sr):int(s1 / 30 * sr)].copy()
    n = int(0.05 * sr); seg[:n] *= np.linspace(0, 1, n)[:, None]; seg[-n:] *= np.linspace(1, 0, n)[:, None]
    parts.append(seg)
out = np.concatenate(parts)
with wave.open("out/preview_audio.wav", "wb") as o:
    o.setnchannels(2); o.setsampwidth(2); o.setframerate(sr); o.writeframes(out.astype("<i2").tobytes())
subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-framerate", "30", "-i", f"{d}/p_%04d.jpg", "-i", "out/preview_audio.wav",
                "-vf", "scale=in_range=full:out_range=tv,format=yuv420p", "-color_range", "tv", "-c:v", "libx264", "-crf", "17", "-preset", "slow", "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
                "-shortest", "-movflags", "+faststart", "out/preview.mp4"], check=True)
print("preview frames", k, "=", k / 30, "s")
