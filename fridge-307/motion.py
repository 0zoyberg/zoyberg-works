"""Pose of the cat for any frame. Shared by the grey boxes, the final rig and every collision check.
The pad centre of the reaching paw is always setup.paw(f). The body does not hang on it: the torso stands first, the shoulders sit in the torso,
and each elbow is solved between its shoulder and its paw as a two-bone chain. Bone lengths never change.
Local paw axes: +X right side of the cat's paw, +Y forward to the toe tips, +Z up. Origin = centre of the big pad."""
import math
from mathutils import Vector, Matrix, Quaternion
import setup, layout as L

MM = 0.001
# rest skeleton in paw space, metres
SOLE = -0.0116                                  # lowest point of the pads
WRIST = Vector((0, -0.036, 0.0205))
FOREARM, HUMERUS = 0.165, 0.150
REST_EL = math.radians(20)                      # elevation of the leg in the modelled pose
ELBOW = WRIST + FOREARM * Vector((0, -math.cos(REST_EL), math.sin(REST_EL)))
SHOULDER = ELBOW + HUMERUS * Vector((0, -math.cos(REST_EL), math.sin(REST_EL)))
#            knuckle (joint)              tip                     name; II is the inner toe, V the outer
TOES_1 = {                                        # the toes of the first film: the ham was simulated under their claws, so the new claws have to end in the same places
    "II":  (Vector((-0.0096, -0.0016, 0.0040)), Vector((-0.0144, 0.0109, -0.0046))),
    "III": (Vector((-0.0046, 0.0024, 0.0058)), Vector((-0.0062, 0.0194, -0.0043))),
    "IV":  (Vector((0.0048, 0.0020, 0.0058)), Vector((0.0066, 0.0187, -0.0044))),
    "V":   (Vector((0.0098, -0.0028, 0.0038)), Vector((0.0147, 0.0091, -0.0047))),
}

TOES = {                                          # the low cat: short round toes, close together (the same numbers as in leg.TOE)
    "II":  (Vector((-0.0062, -0.0016, 0.0030)), Vector((-0.0088, 0.0086, -0.0039))),
    "III": (Vector((-0.0030, 0.0010, 0.0052)), Vector((-0.0038, 0.0134, -0.0036))),
    "IV":  (Vector((0.0031, 0.0008, 0.0052)), Vector((0.0040, 0.0129, -0.0037))),
    "V":   (Vector((0.0063, -0.0024, 0.0028)), Vector((0.0092, 0.0075, -0.0040))),
}

def pchip(f, keys):
    """Smooth curve through (frame, value) with no overshoot and no stop at every key."""
    if f <= keys[0][0]: return keys[0][1]
    if f >= keys[-1][0]: return keys[-1][1]
    n = len(keys)
    h = [keys[i + 1][0] - keys[i][0] for i in range(n - 1)]
    d = [(keys[i + 1][1] - keys[i][1]) / h[i] for i in range(n - 1)]
    m = [0.0] * n
    for i in range(1, n - 1):
        if d[i - 1] * d[i] > 0:
            a, b = 2 * h[i] + h[i - 1], h[i] + 2 * h[i - 1]
            m[i] = (a + b) / (a / d[i - 1] + b / d[i])
    for i in range(n - 1):
        if f <= keys[i + 1][0]:
            t = (f - keys[i][0]) / h[i]
            t2, t3 = t * t, t * t * t
            return ((2 * t3 - 3 * t2 + 1) * keys[i][1] + (t3 - 2 * t2 + t) * h[i] * m[i]
                    + (-2 * t3 + 3 * t2) * keys[i + 1][1] + (t3 - t2) * h[i] * m[i + 1])

# paw pitch in degrees: + toes up, - toes hang down. The wrist leads: it is already lifting before the pad leaves the glass.
PITCH = [(62, -72), (70, -62), (80, -30), (87, 2), (92, 11), (96, 13), (100, 10.5), (104, 12), (108, 1), (113, -26), (118, -30),
         (123, 0), (126, 8), (129, -4), (134, -26), (139, 0), (142, 8), (145, -6), (150, -26), (156, -8), (161, -2), (166, -4),
         (170, -8), (178, -13), (190, -12), (197, -7), (203, 6), (206, 9), (210, -26), (216, -72)]
YAW = [(66, 28), (80, 10), (92, 3), (108, 3), (118, -3), (126, -8), (134, -4), (142, -7), (150, -4), (160, -4), (170, -4), (202, -2), (216, 28)]
ROLL = [(80, 0), (92, 0), (96, 2.5), (101, -2.5), (106, 1.5), (110, 0), (118, 5), (126, -4), (129, -3), (134, 5), (142, -4), (145, -3), (150, 6), (160, 0), (216, 0)]
# toe joint in degrees: + up, - curled down
TOE = [(62, -14), (72, -20), (80, -16), (87, 13), (91, 9), (95, 1), (106, 0), (111, -14), (117, -20), (122, 12), (126, 8), (129, 1),
       (133, -18), (138, 9), (142, 7), (145, 0), (149, -20), (155, 6), (160, 12), (164, 6), (168, -12), (172, -20), (196, -18), (204, -6), (211, -20), (218, -14)]
SPREAD = [(80, 0.0), (87, 0.55), (92, 1.0), (97, 0.62), (108, 0.50), (114, 0.0), (121, 0.45), (126, 0.72), (130, 0.35), (134, 0.05), (138, 0.6),
          (142, 1.1), (146, 0.4), (150, 0.05), (156, 0.6), (162, 1.0), (170, 1.05), (185, 0.7), (216, 0.0)]
CLAW = [(163.5, 0.0), (167, 0.75), (170, 1.0), (210, 1.0), (222, 0.0)]
TWITCH = [(101.5, 0.0), (103, 1.0), (104.2, 0.25), (105.2, 0.8), (107, 0.0)]     # one toe, while waiting
STAND = [(90.5, 0.0), (92.5, 1.0), (108.5, 1.0), (111, 0.0), (124.3, 0.0), (126, 1.0), (128.6, 1.0), (130.5, 0.0), (140.3, 0.0), (142, 1.0), (144.6, 1.0),
         (146.5, 0.0), (164, 0.0), (168, 1.0), (196, 1.0), (202, 0.0)]       # 1 = the toes look for the ground, each one on its own
LAG = 2.5                                         # toes run this many frames behind the wrist
FAN = {"II": 15.0, "III": 1.8, "IV": -2.0, "V": -16.0}     # degrees at spread 1

SPREAD_N = [(80, 0.0), (90, .18), (108, .15), (114, 0.0), (126, .20), (134, 0.0), (142, .25), (150, 0.0), (156, .1), (163, .75), (168, 1.0), (185, .85), (200, .6), (212, 0.0)]      # the low cat spreads its toes only at the hook
HOOK = [(158, 0.0), (166, 1.0), (200, 1.0), (210, 0.0)]                          # 1 = every claw ends where the claws of the first film end
OPEN = [(156, 0.0), (166, 1.0), (200, 1.0), (211, 0.0)]                         # the paw opens for the hook and stays open while it pulls
FAN_N = {"II": 6.0, "III": 1.0, "IV": -1.0, "V": -6.0}

def heading(f):
    """Horizontal direction of the paw. Taken from a far point so it never spins when the paw is under the elbow."""
    d = setup.paw(f) - Vector((-0.40, 0.95, 0)); a = math.atan2(d.y, d.x)
    a += math.radians(pchip(f, YAW))
    return Vector((math.cos(a), math.sin(a), 0))

def paw_matrix(f):
    y = heading(f); z = Vector((0, 0, 1)); x = y.cross(z)
    R = Matrix((x, y, z)).transposed().to_4x4()
    R = R @ Matrix.Rotation(math.radians(pchip(f, PITCH)), 4, "X") @ Matrix.Rotation(math.radians(pchip(f, ROLL)), 4, "Y")
    return Matrix.Translation(setup.paw(f)) @ R

def _frame(o, along, up):
    y = along.normalized(); x = y.cross(up).normalized(); z = x.cross(y)
    M = Matrix((x, y, z)).transposed().to_4x4(); M.translation = o
    return M

def ham_top(x, y, f):
    """top of the ham if this point is over it. The slice has a straight fold on the side of the wrong pats."""
    dx, dy = x - L.HAM_C[0] - setup.ham(f).x, y - L.HAM_C[1] - setup.ham(f).y; a, b = dx * .80 + dy * .60, -dx * .60 + dy * .80
    if a > 0.033 or (min(a, 0) / 0.046) ** 2 + (b / 0.046) ** 2 > 1: return None
    if f >= 204: return None                                 # off the shelf it hangs from the claws and carries nothing
    return max((L.ground(x, y) or -1), L.PLATE_IN + setup.ham(f).z) + L.HAM_T - 0.02 * max(0, (f - 196) / 8)
def floor_z(x, y, f):
    g, h = L.ground(x, y), ham_top(x, y, f)
    return max(-9 if g is None else g, -9 if h is None else h)

def _toe(a, fan, flex):
    return Matrix.Translation(a) @ Matrix.Rotation(math.radians(fan), 4, "Z") @ Matrix.Rotation(math.radians(flex), 4, "X") @ Matrix.Translation(-a)
def toe_contact(P, a, b, fan, flex, f, press=0.0010, extra=0.0):
    """A toe that meets glass, plate or ham is pushed up by it, it never goes through. While the paw stands, every toe also reaches down to its own ground."""
    pts = [Vector((b.x, b.y - 0.004, SOLE)), Vector((b.x, b.y + 0.001, SOLE + 0.0006)), Vector((b.x, b.y + 0.0042, SOLE + 0.0040))]
    def deep(k):
        M = P @ _toe(a, fan, k); w = [M @ p for p in pts]
        return max(floor_z(q.x, q.y, f) - press - q.z for q in w)
    lo, hi = -34.0, 60.0
    for _ in range(18):
        mid = (lo + hi) / 2
        if deep(mid) > 0: lo = mid
        else: hi = mid
    down = flex + (hi - flex) * pchip(f, STAND) + extra
    return max(down, hi) if deep(down) > 0 else down


# ---------------------------------------------------------------- the body: a small cat on its hind legs, the chin just clears the shelf edge
# Torso axes: +X the cat's right, +Y forward (into the fridge), +Z up. Origin: the middle between the two shoulder joints, below the edge.
HALF = 0.0460                                     # half the distance between the shoulder joints
OX = [(50, -.094), (105, -.0945), (125, -.0935), (172, -.0935), (204, -.0955), (226, -.097)]
OY = [(50, .612), (66, .610), (78, .608), (104, .608), (125, .5730), (146, .5730), (164, .5650), (172, .5640), (190, .576), (204, .600), (226, .612)]
OZ = [(50, -.300), (56, -.205), (58, -.193), (63, -.190), (70, -.080), (77, -.030), (82, -.033), (104, -.033), (125, -.0240), (146, -.0240), (164, -.0300), (172, -.0300), (198, -.044), (206, -.058), (212, -.092), (218, -.165), (226, -.290)]
LEAN = [(50, 0), (105, 0), (125, 8), (172, 8), (204, 0), (226, 0)]                                             # degrees, + = chest forward
TURN = [(50, 6), (105, 6), (125, 9), (172, 9), (204, 4), (226, 4)]                                             # which way the chest faces: towards the ham
SLIDE_R = [(66, .0), (84, .002), (105, .002), (114, .004), (134, .006), (150, .006), (164, .008), (172, .008), (200, .0), (226, .0)]       # shoulder blade, metres along the reach
SLIDE_L = [(66, .0), (226, .0)]
def torso(f):
    a = math.radians(pchip(f, TURN)); d = Vector((math.sin(a), -math.cos(a), 0)); r = Vector((-math.cos(a), -math.sin(a), 0))
    M = Matrix((r, d, Vector((0, 0, 1)))).transposed().to_4x4() @ Matrix.Rotation(-math.radians(pchip(f, LEAN)), 4, "X")
    M.translation = Vector((pchip(f, OX), pchip(f, OY), pchip(f, OZ))); return M
def shoulder(f, side, W):
    """the joint keeps its place in the chest; only the blade slides, 1 cm at most, along the reach"""
    T = torso(f); S0 = T @ Vector((HALF * side, 0, 0)); s = pchip(f, SLIDE_R if side > 0 else SLIDE_L); d = (W - S0).normalized() + Vector((0, 0, .45)); return S0 + d.normalized() * s
# where the elbow points (x, y, z). At rest down and back below the edge; over the edge there is no room below, so it goes out and up, as cats do it
ELB_R = [(60, (-.25, -.25, -1)), (68, (-.35, -.15, -1)), (76, (-.55, .35, -.80)), (84, (-.34, .40, -.80)), (92, (-.22, .35, -.80)), (99, (-.22, .35, -.80)), (105, (-.60, .30, -.52)), (111, (-.90, .15, .08)), (119, (-.70, 0, .71)), (126, (-.66, 0, .75)),
         (134, (-.62, 0, .78)), (142, (-.62, 0, .78)), (150, (-.60, 0, .80)), (160, (-.64, 0, .77)), (172, (-.68, 0, .73)), (180, (-.70, .05, .71)), (187, (-.74, .15, .65)), (193, (-.97, .25, .10)), (198, (-.85, .32, -.45)), (203, (-.60, .32, -.75)), (211, (-.35, -.1, -1)), (226, (-.25, -.25, -1))]
ELB_L = [(56, (.10, -.10, -1)), (60, (.15, .0, -1)), (67, (.45, .30, -1)), (212, (.45, .30, -1)), (219, (.20, .05, -1)), (226, (.10, -.10, -1))]
def limb(f, S, W, side):
    """two bones between shoulder and wrist"""
    d = W - S; n = d.length; reach = FOREARM + HUMERUS - .0005; n_ = min(n, reach); d = d / n; K = ELB_R if side > 0 else ELB_L
    D = Vector([pchip(f, [(k, v[i]) for k, v in K]) for i in range(3)]); bend = (D - D.dot(d) * d).normalized()
    x = (HUMERUS ** 2 - FOREARM ** 2 + n_ * n_) / (2 * n_); h = math.sqrt(max(HUMERUS ** 2 - x * x, 0)); return S + d * x + bend * h, bend.cross(d).normalized(), n
def bone_frame(o, along, right):
    y = along.normalized(); x = (right - right.dot(y) * y).normalized(); M = Matrix((x, y, x.cross(y))).transposed().to_4x4(); M.translation = o; return M

# the holding paw: it comes up from below beside the head, lands on the trim, takes weight and stays until it lets go
HOLD = Vector((.006, .4545, .0112))
LX = [(50, .004), (64, .010), (70, .010), (73.5, HOLD.x), (210, HOLD.x), (214, .010), (219, .012), (226, .008)]
LY = [(50, .625), (62, .578), (67.5, .540), (70.6, .491), (72.0, .470), (73.6, HOLD.y), (210, HOLD.y), (213, .476), (217, .545), (226, .630)]
LZ = [(50, -.300), (62, -.170), (67.5, -.055), (70.6, .012), (72.1, .025), (73.6, .0124), (75, .0108), (76.8, HOLD.z), (210, HOLD.z), (212.5, .024), (217, -.080), (226, -.260)]
L_PITCH = [(56, -58), (66, -50), (70, -26), (73.6, 14), (77, 25), (208.5, 25), (212.5, -16), (218, -60)]
L_YAW = [(50, 2), (73, -3), (210, -3), (226, 2)]
L_TOE = [(65, -18), (70, -8), (72, 10), (75, 2), (81, -4), (110, -4), (124, -9), (172, -9), (190, -4), (210, -4), (214, -18)]
L_SPREAD = [(69, 0.0), (73, .5), (75, .9), (83, .45), (210, .4), (214, 0.0)]
L_STAND = [(72.4, 0.0), (74, 1.0), (209.5, 1.0), (211, 0.0)]
def hold_matrix(f):
    a = math.radians(pchip(f, L_YAW)); y = Vector((math.sin(a), -math.cos(a), 0)); z = Vector((0, 0, 1)); x = y.cross(z)
    R = Matrix((x, y, z)).transposed().to_4x4() @ Matrix.Rotation(math.radians(pchip(f, L_PITCH)), 4, "X"); return Matrix.Translation(Vector((pchip(f, LX), pchip(f, LY), pchip(f, LZ)))) @ R
FLIP = Vector((-1, 1, 1))
def mirror(v): return Vector((-v.x, v.y, v.z))

def pose(f):
    """world matrices of all joints"""
    P = paw_matrix(f); out = {"paw": P, "toes": {}, "claw": pchip(f, CLAW), "torso": torso(f)}; g = f - LAG
    for key, T, sp, fans in (("toes", TOES, SPREAD_N, FAN_N), ("toes_1", TOES_1, SPREAD, FAN)):
        out[key] = {}
        for i, (n, (a, b)) in enumerate(T.items()):
            flex = pchip(g - 0.35 * (i % 2), TOE); fan = fans[n] * pchip(f, sp)
            flex = toe_contact(P, a, b, fan, flex, f, extra=15 * pchip(f, TWITCH) if n == "III" else 0.0); out[key][n] = _toe(a, fan, flex)
    Q = hold_matrix(f); out["paw_L"] = Q; out["toes_L"] = {}
    for n, (a, b) in TOES.items():
        a, b = mirror(a), mirror(b); fan = -FAN_N[n] * pchip(f, L_SPREAD) * .4; flex = pchip(f, L_TOE); lo = toe_contact(Q, a, b, fan, flex, 60.0); k = pchip(f, L_STAND)
        out["toes_L"][n] = _toe(a, fan, lo + (toe_ground(Q, a, b, fan) - lo) * k)
    for side, A, tag in ((1, P, ""), (-1, Q, "_L")):
        W = A @ WRIST; S = shoulder(f, side, W); E, hinge, n = limb(f, S, W, side); px = A.to_3x3() @ Vector((1, 0, 0))
        out["wrist" + tag], out["elbow" + tag], out["shoulder" + tag], out["span" + tag] = W, E, S, n
        F = bone_frame(E, W - E, px); x = F.to_3x3() @ Vector((1, 0, 0)); x = (W - E).rotation_difference(E - S) @ x                              # no twist anywhere: the paw gives the direction, the bones above follow it round each bend
        out["forearm" + tag], out["humerus" + tag] = F, bone_frame(S, E - S, x)
    return out
def toe_ground(P, a, b, fan):
    """the angle at which a toe of the holding paw rests on what is under it"""
    pts = [Vector((b.x, b.y - 0.004, SOLE)), Vector((b.x, b.y + 0.001, SOLE + 0.0006)), Vector((b.x, b.y + 0.0042, SOLE + 0.0040))]; lo, hi = -34.0, 60.0
    for _ in range(18):
        m = (lo + hi) / 2; M = P @ _toe(a, fan, m); deep = max(floor_z(q.x, q.y, 1) - .0010 - q.z for q in (M @ p for p in pts)); lo, hi = (m, hi) if deep > 0 else (lo, m)
    return hi

# head: its own place, chin on the edge. It leads every pat by two to three frames; the eyes do most of the looking
HX = [(50, -.076), (105, -.076), (124, -.0500), (146, -.0490), (160, -.0560), (172, -.0570), (204, -.078), (226, -.082)]
HY = [(50, .552), (66, .548), (78, .535), (105, .535), (125, .490), (150, .488), (172, .488), (190, .505), (206, .540), (226, .560)]
HZ = [(50, -.230), (56, -.110), (58.5, -.095), (63.5, -.094), (69.5, -.004), (76, .049), (80, .056), (105, .055), (118, .064), (125, .0675), (146, .0675), (160, .065), (172, .065), (198, .056), (205, .046), (210, .010), (215, -.050), (220, -.093), (223, -.125), (226, -.200)]
H_PITCH = [(50, 0), (64, 3), (74, -2), (104, -4), (125, -7), (146, -7), (166, -10), (176, -10), (196, -8), (206, -14), (212, -16), (222, -8)]      # degrees, + = nose up
H_TILT = [(50, 0), (90, 2.5), (110, 0), (126, 3), (141, 4), (153, 8.5), (161, 9.5), (172, 9.5), (196, 2.5), (210, 0), (226, 0)]                        # degrees, + = crown away from the reaching leg
WATCH = [(108, 0.0), (115, 1.0), (149, 1.0), (156, 0.0)]                               # during both misses the eyes leave the ham and go with the paw
LEAD = 2.5; HEAD_YAW = .21
def meat(f): return Vector((-.055, .265, .006)) + setup.ham(min(f, 216))
def gaze(f, share=1.0, lead=0.0): w = pchip(f + lead, WATCH) * share; return meat(f + lead * .5) * (1 - w) + setup.paw(f + lead) * w
def head_matrix(f):
    """head space: the face looks along -Y, the crown is +Z"""
    c = Vector((pchip(f, HX), pchip(f, HY), pchip(f, HZ) + .0010 * math.sin(f * .24))); d = gaze(f, .8, LEAD) - c; yaw = math.atan2(d.x, -d.y) * HEAD_YAW + math.radians(1.2 * math.sin(f * .07 + 1))
    return Matrix.Translation(c) @ Matrix.Rotation(yaw, 4, "Z") @ Matrix.Rotation(math.radians(pchip(f, H_PITCH)) * -1, 4, "X") @ Matrix.Rotation(math.radians(pchip(f, H_TILT)), 4, "Y")
EAR_R = [(50, 0), (58, 0), (60, 9), (62, 0), (96, 0), (98, -15), (101.5, -15), (105, 0), (146, 0), (150, 9), (172, 9), (180, 3), (204, 0), (226, 0)]      # degrees about the ear's own axis, + = forward
EAR_L = [(50, 0), (146, 0), (150, 9), (172, 9), (180, 3), (204, 0), (226, 0)]
BLINK = [(126.3, 0.0), (128, .55), (129.2, 1.0), (130.8, 1.0), (133, .4), (135.5, 0.0)]     # one blink after the first miss, 1 = shut; both eyes shut in plain view, before the leg hides one of them
PUPIL = [(66, .50), (80, .50), (108, .46), (125, .34), (172, .33), (204, .45), (226, .50)]      # width of the pupil against the iris: half in the dark, a third when the face comes into the lamp light
