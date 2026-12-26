"""The low cat's motion as numbers, no scene. Prints one line per frame and the limits. Writes out/tests/motion_low.txt"""
import sys, os, math; sys.path.insert(0, os.getcwd()); import motion as m, setup
from mathutils import Vector
A, B = 50, 230; P = {f: m.pose(f) for f in range(A - 1, B + 2)}; HM = {f: m.head_matrix(f) for f in P}; H = {f: HM[f].to_translation() for f in P}; T = {f: P[f]["torso"].to_translation() for f in P}
c = lambda v: "%6.1f %6.1f %6.1f" % tuple(x * 100 for x in v); sp = lambda D, f: (D[f] - D[f - 1]).length * 100; S, SL, E, EL = ({f: P[f][k] for f in P} for k in ("shoulder", "shoulder_L", "elbow", "elbow_L"))
ang = lambda f, t="": math.degrees((P[f]["shoulder" + t] - P[f]["elbow" + t]).angle(P[f]["wrist" + t] - P[f]["elbow" + t]))
wrist = lambda f, t="": math.degrees((P[f]["wrist" + t] - P[f]["elbow" + t]).angle((P[f]["paw" + t].to_3x3() @ Vector((0, 1, 0)))))
turn = lambda f: math.degrees(HM[f].to_quaternion().rotation_difference(HM[f - 1].to_quaternion()).angle)
out = ["frame | right shoulder cm | speed | left shoulder cm | head cm | speed | head turn per frame | elbow R cm | angle, speed | elbow L angle | wrist bend R L | span R L (max 31.5)"]
for f in range(A, B + 1): out.append(f"{f:4d} |{c(S[f])} |{sp(S, f):5.2f} |{c(SL[f])} |{c(H[f])} |{sp(H, f):5.2f} |{turn(f):5.1f} |{c(E[f])} |{ang(f):6.1f} {sp(E, f):5.2f} |{ang(f, '_L'):6.1f} |{wrist(f):5.0f} {wrist(f, '_L'):5.0f} |{P[f]['span'] * 100:5.1f} {P[f]['span_L'] * 100:5.1f}")
R = lambda a, b: range(a, b + 1); lim = lambda n, v, mx: f"{'ok  ' if v <= mx else 'FAIL'} {n}: {v:.3f} (limit {mx})"; low = lambda n, v, mn: f"{'ok  ' if v >= mn else 'FAIL'} {n}: {v:.3f} (at least {mn})"
def bones(f, t): p = P[f]; return [(p["wrist" + t], p["elbow" + t], .0130, .0175), (p["elbow" + t], p["shoulder" + t], .0175, .027)]
def edge(f, t):
    """gap between the bare leg and the front trim or shelf, cm. Below 0: inside it"""
    g = 9
    for a, b, ra, rb in bones(f, t):
        for i in range(41):
            u = i / 40; q = a.lerp(b, u); r = ra + (rb - ra) * u; dy, dz = max(q.y - .460, 0), max(q.z, -.014 - q.z, 0); g = min(g, (math.hypot(dy, dz) if dy or dz else -.01) - r)
    return g * 100
def least(fn, a, b): k = min(R(a, b), key=fn); return fn(k), k
eR, eL = least(lambda f: edge(f, ""), 80, 210), least(lambda f: edge(f, "_L"), 72, 212)
res = [lim("right shoulder, fastest while leaning 104 to 126, cm per frame", max(sp(S, f) for f in R(104, 126)), .8), lim("right shoulder while leaning back 173 to 206", max(sp(S, f) for f in R(173, 206)), .8), lim("right shoulder, fastest 126 to 172", max(sp(S, f) for f in R(126, 172)), .25), lim("left shoulder, fastest 126 to 172", max(sp(SL, f) for f in R(126, 172)), .25),
       lim("head, fastest while it leans in 104 to 126", max(sp(H, f) for f in R(104, 126)), .8), lim("head, fastest 126 to 172", max(sp(H, f) for f in R(126, 172)), .25), lim("head turn, most degrees per frame 80 to 204", max(turn(f) for f in R(80, 204)), 1.5),
       low("head comes closer from 105 to 125, cm", (H[105].y - H[125].y) * 100, 4.0), lim("the same, not more than", (H[105].y - H[125].y) * 100, 5.0), f"     head rises from 105 to 125 by {(H[125].z - H[105].z) * 100:.1f} cm; tilt at 160 {m.pchip(160, m.H_TILT):.1f} degrees",
       lim("holding paw, farthest from its place 77 to 210, mm", max((P[f]["paw_L"].to_translation() - P[140]["paw_L"].to_translation()).length for f in R(77, 210)) * 1000, .5), lim("reaching paw against setup.paw, mm", max((P[f]["paw"].to_translation() - setup.paw(f)).length for f in R(A, B)) * 1000, .001),
       lim("reach used, right, cm", max(P[f]["span"] for f in R(56, 224)) * 100, 28.9), lim("reach used, left, cm", max(P[f]["span_L"] for f in R(56, 224)) * 100, 28.9), lim("elbow R, largest change of angle per frame", max(abs(ang(f) - ang(f - 1)) for f in R(57, 224)), 12), lim("elbow L, the same", max(abs(ang(f, "_L") - ang(f - 1, "_L")) for f in R(57, 224)), 12),
       lim("elbow R moves at most, cm per frame, 80 to 210", max(sp(E, f) for f in R(80, 210)), 2.5), f"     reaching shoulder at 170: {c(S[170])}, elbow {c(E[170])}, head {c(H[170])}; at 92: {c(S[92])}, head {c(H[92])}",
       low(f"bare reaching leg to trim, cm, least at {eR[1]}", eR[0], .8), "     at 92 112 118 122 126 134 142 150 160 170 186 200: " + " ".join(f"{edge(f, ''):.1f}" for f in (92, 112, 118, 122, 126, 134, 142, 150, 160, 170, 186, 200)), low(f"bare holding leg to trim, cm, least at {eL[1]}", eL[0], .8)]
os.makedirs("out/tests", exist_ok=True); open("out/tests/motion_low.txt", "w").write("\n".join(out + res) + "\n"); print("\n".join("N " + r for r in out[:1] + out[1::int(os.environ.get("EVERY", 6))] + res))
