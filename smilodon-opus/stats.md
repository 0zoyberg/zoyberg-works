# Smilodon fatalis - stats

| | |
|---|---|
| Lines of code | 3382 (build.py 564, render_stills.py 62, render_film.py 70, render_film.sh 12, masks.py 141, refgeo.py 127, make_stats.py 39, smil/accuracy.py 203, smil/body.py 238, smil/rig.py 214, smil/scene.py 544, smil/sculpt.py 449, smil/sdf.py 180, smil/skeleton.py 323, smil/skull.py 152, smil/timeline.py 64) |
| Bone objects | 193 bones + 2 sabres = 195 (605,608 verts) |
| Muscle blobs | 68 |
| Sculpt strokes | 158,018 (detail 18,018 + fur 52,000 + 34,000 + 30,000 + 24,000) |
| Final clay mesh | 983,054 vertices (constant topology, passes 04-06 are shape keys + attributes) |
| Full build (blender -b -P build.py) | 45 s, accuracy renders included (16 s) |
| Total wall-clock time of work | 3 h 39 min (17:39 - 21:18 EST, final film render excluded) |

## Accuracy per pass (silhouette IoU, mean of front / left / back / right)

| Pass | Accuracy | Build time |
|---|---|---|
| 00 skull | 27.1 % | - |
| 01 bones | 41.2 % | 1.4 s |
| 02 blobs | 50.9 % | 0.1 s |
| 03 forms | 91.2 % | 1.8 s |
| 04 detail | 91.4 % | 5.0 s |
| 05 fur | 90.9 % | 12.7 s |
| 06 paint | 90.9 % | 3.1 s |
| 07 alive | 90.9 % | 3.7 s (rig + walk) |

Final views: front 91.4 %, left 92.7 %, back 86.0 %, right 93.4 %.
Skull, bones and blobs score low by design: they are only the inner structure, compared against the full-body masks.

## Notes

- Scale: withers = 1.00 m. With the reference proportions this gives nose to tail tip 1.63 m (nose to tail base about 1.5 m; literature gives about 1.75 m for a 1 m tall S. fatalis, the reference cat is a little compact).
- Forms: an SDF sweep (super-elliptic sections) + generalized-cylinder legs fitted to the side / front masks, then trimmed by soft (blurred) silhouette templates; voxel remesh at 2.1 mm.
- Accuracy is measured from real EEVEE orthographic silhouette renders (private scene), crop to bbox, scale to the same width, centre alignment, IoU; overlays in accuracy_*.png (red = reference only, blue = model only).
- Everything is procedural: no downloaded assets, models, textures or image-to-3D.
