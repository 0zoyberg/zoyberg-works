# Fix rounds per part (differences against the photos, as numbers)

| Part | Round | Difference found | Fix |
|---|---|---|---|
| Wall | 1 | brick colour ~35 % too dark; hero bricks sunk behind mortar; slits between mortar pieces | albedo x1.35, brick depth jitter 0.0065 -> 0.0045 cm, mortar jackets +0.004 cm |
| Wall | 2 | none measured above 5 % | - |
| Roof | 1 | curved braces ended 1.5 cm short of the rib | brace end moved to 1.74 cm from the wall, 7.42 cm above the spring line |
| Roof | 2 | boards took the rib material (cache bug) | material index kept |
| Engine | 1 | frame plates 0.3 cm above the front footplate; handrail 1.5x too thick; buffer faces too bright | plates cut at Y 1.62, rail radius 0.021 -> 0.014, buffer albedo halved |
| Platform | 1 | ballast ~half as dense as photo 09; fraction on the sign 20 % too small | 4200 -> 8200 stones per tile, digits 0.72 -> 0.90 |
| Platform | 2 | paving ~35 % too light against photos 02 and 06 | albedo 0.16 -> 0.095, less dust |
| Figures | 1 | shoulders level (no slope); hat brims thinner than the 0.0165 cm grid | slope 0.08 cm, brims 0.019 cm |
| Figures | 2 | belt and button line formed a cross | belt contrast 0.45 -> 0.72, separate buttons |
| Room | 1 | key light too weak, table grain hidden by dust noise | key x2.3, table dust 0.22 -> 0 |
| Steam | 1-3 | smallest eddies 7 cm, larger than the plume | flow scale 0.42 -> 2.0 (eddies from 1.5 cm) |

# Critic rounds (fresh subagent each time, sees only the stills, refs/ and the two lists)

## Round 1 - 5 problems
| # | Still | Problem | Fix made |
|---|---|---|---|
| 1 | ordinary | pier steam looked like carved wax, fully opaque core | five thin wisps from bed joints, density 80 -> 5.5, wider diffusion |
| 2 | magic | lamps glowed but lit nothing (globe shadowed its own light) | globe transparent to shadow rays, lantern throws a 104 degree cone; pool R/B 1.19 inside, 0.86 outside before the last +35 % |
| 3 | table | wall ends looked like stacked planks, courses 3x too coarse | real courses 0.102 cm high, 5 stretchers or half+4+half across the wall |
| 4 | ordinary | arch reveal looked like square mosaic, joints aligned | Flemish corner bond with closers, joints shifted a quarter brick each course |
| 5 | table | blotchy table, anonymous tins | grain stretched 12:1 and more, 5 scratches, 5 paint drops, tins with label, bare rim and a paint run |

## Round 2 - 5 problems
| # | Still | Problem | Fix made |
|---|---|---|---|
| 1 | ordinary | flat, even light; globes read as grey discs | daylight is a tight beam (2.6 degrees) above the glass, so the ribs cast stripes; globes lit neutral white with a pool. Found on the way: the light panels lay diagonally, not along the station |
| 2 | magic | engine front looked like clean plastic | rivets 0.032 -> 0.054 cm with worn tips, steel rims on the buffers, frost on the footplate, headlamp with lens rings and a bulb |
| 3 | ordinary | steam looked like a smudge on the lens | three strands from single bed joints, diffusion halved |
| 4 | table | ballast like embossed sheet with ruler-straight ends | stones up to 0.062 cm (was 0.088), 15 000 per tile, wandering edge +-0.3 cm that thins onto the board, brighter rail tops |
| 5 | ordinary | face and arch reveal looked like two materials | darker mortar, two darker brick tones, less dust |
| - | ordinary | orange and dark red in the arch gap | checked by ray cast: the Christmas tree in the room, seen through the far glass, and a buffer stop. Nothing magic |

## Round 3 - 5 problems
| # | Still | Problem | Fix made |
|---|---|---|---|
| 1 | table | bleached slab of light without rib shadows, hard front edge | beam 2.6 -> 0.8 degrees, panel shaped with clouds, a fade over 19 cm at the open end and a bar over every rib; ballast albedo roughly halved |
| 2 | ordinary | empty grey foreground | paving tones spread from 0.055 to 0.14 (was 0.074 to 0.112), dirt and dried puddles 1 to 2.5 cm wide |
| 3 | magic | engine snow like torn paper, wormy bare patches between rails | grid 0.03 -> 0.018 cm with rounded edges, headlamp light more than halved; track snow is either a real layer or bare |
| 4 | ordinary | steam began as blunt finger ends; warm spot in the arch | seeps from four joints 0.32 cm wide, fades in over 14 frames, leans out from the wall; card behind the far glass of hall B hides the tree lights |
| 5 | table | blotchy tabletop | grain lines about 0.25 cm apart running along the whole plank, smudges removed |

## Round 4 - 5 problems
| # | Still | Problem | Fix made |
|---|---|---|---|
| 1 | magic | track snow like an ironed sheet, scribble in the bare patch, snow cut-outs on the beam | snow rises 0.034 cm over every sleeper, bare patch shows brown sleepers and stones, engine snow only on the flat footplate |
| 2 | ordinary | train like a bar of soap | cab door outline, droplight, handrails, seams, wavering yellow edge (+-0.02 cm), dirt on the sill and streaks |
| 3 | ordinary | steam a grey rag with a blunt start | thread rises 1.7x faster, thinner, leans into the daylight; readable at frame 100 (checked) |
| 4 | ordinary | globes like paper discs that light nothing | opal falloff to the rim, wall light 3.7x stronger |
| 5 | table | track at the open ends like printed felt | no stones on the sleepers, darker sleepers and rail sides, 3.5x more stray stones |

## Round 5 - 5 problems (last round)
| # | Still | Problem | Fix made |
|---|---|---|---|
| 1 | ordinary | flat light on an empty floor, globes without a pool | fill nearly halved, cloud contrast raised, light falls off towards the lens, f/8, small light from each globe at its own wall |
| 2 | ordinary | steam like cobweb with a blunt forked tail | five joints, fades in over 22 frames, spreads wider with age. Density raised again after a test: at the lower value it could not be read at frame 100 |
| 3 | table | wall ends like cork | bare plywood ends: seven plies with glue between them |
| 4 | table | white patch in the window | it was the key light mirrored in the pane; reflection cut to 6 %, sky now has a gradient and less colour |
| 5 | table | bare black pins on the platforms | lamp posts with base, glue blob, two lamp heads, label box and a lean of about 1 degree; 1.55 cm from the lens at the closest (minimum 1.2) |

No critic has seen the result of round 5: the brief allows five rounds.
