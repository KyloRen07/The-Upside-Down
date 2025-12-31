from OpenGL.GL import *
from OpenGL.GLU import *
from OpenGL.GLUT import *
import math
import time
import random

WIDTH, HEIGHT = 1000, 760
cam_yaw = 35.0
cam_pitch = 15.0
cam_radius = 46.0
cam_pos = (0.0, 0.0, 0.0)
move_speed = 0.28
rotate_speed_base = 6.0
rotate_speed = rotate_speed_base
follow_dist = 2.2
follow_side = 1.15
follow_speed = 0.11
control_idx = 0  
player_scale_mul = 1.45
N = 5
SP = 32.0
room_w = 26.0
room_d = 22.0
cor_w  = 11.0
door_gap = 8.0
wall_h = 10.0
wall_t = 1.0
world_pad = 16.0
safe_radius = 40.0
safe_radius_sqr = safe_radius * safe_radius
bg = (0.04, 0.04, 0.06)
floor_col = (0.10, 0.10, 0.12)
wall_col_a = (0.20, 0.20, 0.23)
wall_col_b = (0.16, 0.16, 0.19)
prev_time = None
cheat_mode = False
floors = []     
walls  = []   
rooms  = {}     
corridors = []  
draw_face_features = True
spawn_room = None
reach_max = 11.0
trigger_dis = 7.0
grabx_rad = 2.1
grabz_extra = 1.2
extend_speed = 2.8
retract_speed = 1.8
hold_time = 1.10
WALL_SEAM_ONLY_T = 0.08

def dist2(x1, z1, x2, z2):
    dx = x1 - x2
    dz = z1 - z2
    return dx*dx + dz*dz

def dist2_3d(x1,y1,z1,x2,y2,z2):
    dx = x1-x2
    dy = y1-y2
    dz = z1-z2
    return dx*dx+dy*dy+dz*dz

def clamp_value(v, lo, hi):
    if v < lo: return lo
    if v > hi: return hi
    return v

def wrap_angle(a):
    a = a % 360.0
    if a < 0:
        a += 360.0
    return a

def block(x, y, z, sx, sy, sz, r, g, b):
    glPushMatrix()
    glTranslatef(x, y, z)
    glScalef(sx, sy, sz)
    glColor3f(r, g, b)
    glutSolidCube(1.0)
    glPopMatrix()

def circle_aabb_hit(cx, cz, r, bx, bz, bw, bd):
    hx = bw * 0.5
    hz = bd * 0.5
    px = clamp_value(cx, bx - hx, bx + hx)
    pz = clamp_value(cz, bz - hz, bz + hz)
    dx = cx - px
    dz = cz - pz
    return (dx*dx + dz*dz) < (r*r)

def camera_in_front_of_character(wx, wz, angle_deg):
    cx, cy, cz = cam_pos
    rad = math.radians(angle_deg)
    fwd_x = -math.sin(rad)
    fwd_z = -math.cos(rad)
    vx = cx - wx
    vz = cz - wz
    dot = vx * fwd_x + vz * fwd_z
    return dot > 0.0

def grid_pos(i, j):
    off = (N - 1) * 0.5
    x = (i - off) * SP
    z = (j - off) * SP
    return x, z

def add_floor(cx, cz, w, d):
    floors.append((cx, cz, w, d))

def add_wall(cx, cz, w, d):
    walls.append((cx, cz, w, d))

def add_wall_segment(x0, z0, x1, z1, thickness=wall_t):
    if abs(x1 - x0) < 1e-6:
        cx = x0
        cz = (z0 + z1) * 0.5
        w = thickness
        d = abs(z1 - z0)
        add_wall(cx, cz, w, d)
    elif abs(z1 - z0) < 1e-6:
        cx = (x0 + x1) * 0.5
        cz = z0
        w = abs(x1 - x0)
        d = thickness
        add_wall(cx, cz, w, d)

def add_room(cx, cz, w, d, doors_set):
    add_floor(cx, cz, w, d)

    left  = cx - w/2
    right = cx + w/2
    back  = cz - d/2
    front = cz + d/2

    def split_h(z, xl, xr, gap_center, gap_w):
        gL = gap_center - gap_w/2
        gR = gap_center + gap_w/2
        if gL > xl: add_wall_segment(xl, z, gL, z)
        if xr > gR: add_wall_segment(gR, z, xr, z)

    def split_v(x, zb, zt, gap_center, gap_d):
        gb = gap_center - gap_d/2
        gt = gap_center + gap_d/2
        if gb > zb: add_wall_segment(x, zb, x, gb)
        if zt > gt: add_wall_segment(x, gt, x, zt)

    if 'N' in doors_set:
        split_h(front, left, right, cx, door_gap)
    else:
        add_wall_segment(left, front, right, front)

    if 'S' in doors_set:
        split_h(back, left, right, cx, door_gap)
    else:
        add_wall_segment(left, back, right, back)

    if 'E' in doors_set:
        split_v(right, back, front, cz, door_gap)
    else:
        add_wall_segment(right, back, right, front)

    if 'W' in doors_set:
        split_v(left, back, front, cz, door_gap)
    else:
        add_wall_segment(left, back, left, front)

def add_corridor_h(cx, cz, length, width):
    add_floor(cx, cz, length, width)
    corridors.append({"type": "h", "cx": cx, "cz": cz, "len": length, "w": width})
    left = cx - length/2
    right = cx + length/2
    top = cz + width/2
    bot = cz - width/2
    add_wall_segment(left, top, right, top)
    add_wall_segment(left, bot, right, bot)

def add_corridor_v(cx, cz, width, length):
    add_floor(cx, cz, width, length)
    corridors.append({"type": "v", "cx": cx, "cz": cz, "len": length, "w": width})
    left = cx - width/2
    right = cx + width/2
    top = cz + length/2
    bot = cz - length/2
    add_wall_segment(left, bot, left, top)
    add_wall_segment(right, bot, right, top)

def build_connections(seed=7):
    random.seed(seed)
    conns = set()
    for j in range(N):
        xs = list(range(N)) if (j % 2 == 0) else list(range(N-1, -1, -1))
        for k in range(len(xs)-1):
            a = (xs[k], j)
            b = (xs[k+1], j)
            conns.add(tuple(sorted([a, b])))
        if j < N-1:
            end_cell = (xs[-1], j)
            up_cell = (xs[-1], j+1)
            conns.add(tuple(sorted([end_cell, up_cell])))

    extra_prob = 0.28
    for i in range(N):
        for j in range(N):
            if i < N-1:
                a = (i, j); b = (i+1, j)
                if tuple(sorted([a, b])) not in conns and random.random() < extra_prob:
                    conns.add(tuple(sorted([a, b])))
            if j < N-1:
                a = (i, j); b = (i, j+1)
                if tuple(sorted([a, b])) not in conns and random.random() < extra_prob:
                    conns.add(tuple(sorted([a, b])))

    return conns

def build_house():
    floors.clear()
    walls.clear()
    corridors.clear()
    rooms.clear()
    for i in range(N):
        for j in range(N):
            cx, cz = grid_pos(i, j)
            rooms[(i, j)] = {"cx": cx, "cz": cz, "doors": set()}

    conns = build_connections()
    for (a, b) in conns:
        (i1, j1) = a
        (i2, j2) = b
        if i2 == i1 + 1 and j2 == j1:
            rooms[(i1, j1)]["doors"].add('E')
            rooms[(i2, j2)]["doors"].add('W')
        elif i2 == i1 and j2 == j1 + 1:
            rooms[(i1, j1)]["doors"].add('N')
            rooms[(i2, j2)]["doors"].add('S')

    for key in rooms:
        r = rooms[key]
        add_room(r["cx"], r["cz"], room_w, room_d, r["doors"])

    for (a, b) in conns:
        (i1, j1) = a
        (i2, j2) = b
        x1, z1 = grid_pos(i1, j1)
        x2, z2 = grid_pos(i2, j2)

        if j1 == j2 and abs(i2 - i1) == 1:
            cx = (x1 + x2) * 0.5
            cz = z1
            length = SP - room_w
            add_corridor_h(cx, cz, length, cor_w)

        elif i1 == i2 and abs(j2 - j1) == 1:
            cx = x1
            cz = (z1 + z2) * 0.5
            length = SP - room_d
            add_corridor_v(cx, cz, cor_w, length)

def compute_world_bounds():
    half = (N * SP) * 0.5 + world_pad
    return (-half, half, -half, half)

def choose_spawn_room(seed=101):
    global spawn_room
    random.seed(seed)
    spawn_room = random.choice(list(rooms.keys()))

def spawn_point():
    if spawn_room is None:
        choose_spawn_room()
    r = rooms[spawn_room]
    sx = r["cx"] - room_w/2 + 6.0
    sz = r["cz"] - room_d/2 + 6.0
    return sx, sz

BASE_CHAR_R = 1.25
def get_char_radius(c):
    return BASE_CHAR_R * (c["scale"] / (0.80 * player_scale_mul))

def resolve_collision_for_char(c):
    x0, x1, z0, z1 = compute_world_bounds()
    c["x"] = clamp_value(c["x"], x0 + 2.0, x1 - 2.0)
    c["z"] = clamp_value(c["z"], z0 + 2.0, z1 - 2.0)

    r = get_char_radius(c)
    for _ in range(4):
        hit_any = False
        for (bx, bz, bw, bd) in walls:
            if circle_aabb_hit(c["x"], c["z"], r, bx, bz, bw, bd):
                hit_any = True
                hx = bw * 0.5
                hz = bd * 0.5
                px = clamp_value(c["x"], bx - hx, bx + hx)
                pz = clamp_value(c["z"], bz - hz, bz + hz)
                dx = c["x"] - px
                dz = c["z"] - pz
                d2 = dx*dx + dz*dz
                if d2 < 1e-9:
                    c["x"] += 0.35
                    c["z"] += 0.35
                else:
                    d = math.sqrt(d2)
                    push = (r - d) + 0.08
                    c["x"] += (dx / d) * push
                    c["z"] += (dz / d) * push
        if not hit_any:
            break

def draw_boy(x0=0.0, z0=0.0, scale=0.72):
    global draw_face_features
    skin  = (0.78, 0.70, 0.62)
    shirt = (0.18, 0.22, 0.28)
    pants = (0.10, 0.12, 0.16)
    shoe  = (0.06, 0.06, 0.06)
    hair  = (0.10, 0.07, 0.05)
    eye   = (0.95, 0.95, 0.95)
    pupil = (0.05, 0.05, 0.05)
    mouth = (0.55, 0.12, 0.12)
    s = scale
    leg_x = 0.22 * s
    block(x0 - leg_x, 0.82 * s, z0 + 0.00, 0.22 * s, 0.95 * s, 0.22 * s, *pants)
    block(x0 + leg_x, 0.82 * s, z0 + 0.00, 0.22 * s, 0.95 * s, 0.22 * s, *pants)
    block(x0 - leg_x, 0.30 * s, z0 - 0.03, 0.19 * s, 0.85 * s, 0.19 * s, *pants)
    block(x0 + leg_x, 0.30 * s, z0 - 0.03, 0.19 * s, 0.85 * s, 0.19 * s, *pants)
    block(x0 - leg_x, 0.05 * s, z0 - 0.22, 0.28 * s, 0.09 * s, 0.55 * s, *shoe)
    block(x0 + leg_x, 0.05 * s, z0 - 0.22, 0.28 * s, 0.09 * s, 0.55 * s, *shoe)
    hip_y = 1.35 * s
    block(x0, hip_y, z0, 0.58 * s, 0.25 * s, 0.30 * s, *pants)
    chest_y = 2.05 * s
    block(x0, chest_y, z0, 0.70 * s, 0.95 * s, 0.34 * s, *shirt)
    block(x0, 2.52 * s, z0, 0.78 * s, 0.30 * s, 0.36 * s, *shirt)
    shoulder_x = 0.50 * s
    block(x0 - shoulder_x, 2.05 * s, z0, 0.16 * s, 0.78 * s, 0.16 * s, *shirt)
    block(x0 + shoulder_x, 2.05 * s, z0, 0.16 * s, 0.78 * s, 0.16 * s, *shirt)
    block(x0 - shoulder_x, 1.45 * s, z0 - 0.02, 0.14 * s, 0.72 * s, 0.14 * s, *skin)
    block(x0 + shoulder_x, 1.45 * s, z0 - 0.02, 0.14 * s, 0.72 * s, 0.14 * s, *skin)
    block(x0 - shoulder_x, 1.03 * s, z0 - 0.02, 0.14 * s, 0.08 * s, 0.18 * s, *skin)
    block(x0 + shoulder_x, 1.03 * s, z0 - 0.02, 0.14 * s, 0.08 * s, 0.18 * s, *skin)
    neck_y = 2.78 * s
    block(x0, neck_y, z0 + 0.02, 0.20 * s, 0.22 * s, 0.20 * s, *skin)
    head_y = 3.02 * s
    block(x0, head_y, z0 + 0.02, 0.44 * s, 0.50 * s, 0.40 * s, *skin)
    block(x0, 3.20 * s, z0 + 0.02, 0.46 * s, 0.24 * s, 0.42 * s, *hair)

    if draw_face_features:
        face_z = z0 - (0.22 * s)
        block(x0 - 0.10 * s, 3.06 * s, face_z, 0.08 * s, 0.05 * s, 0.04 * s, *eye)
        block(x0 + 0.10 * s, 3.06 * s, face_z, 0.08 * s, 0.05 * s, 0.04 * s, *eye)
        block(x0 - 0.10 * s, 3.06 * s, face_z - 0.01, 0.03 * s, 0.03 * s, 0.03 * s, *pupil)
        block(x0 + 0.10 * s, 3.06 * s, face_z - 0.01, 0.03 * s, 0.03 * s, 0.03 * s, *pupil)
        block(x0, 2.98 * s, face_z, 0.05 * s, 0.06 * s, 0.05 * s, *(0.72, 0.64, 0.56))
        block(x0, 2.90 * s, face_z, 0.14 * s, 0.03 * s, 0.04 * s, *mouth)

def draw_girl(x0=0.0, z0=0.0, scale=0.70):
    global draw_face_features
    skin   = (0.82, 0.74, 0.66)
    pink1  = (0.86, 0.68, 0.74)
    pink2  = (0.82, 0.60, 0.68)
    blueJ  = (0.18, 0.32, 0.55)
    sockW  = (0.92, 0.92, 0.92)
    green  = (0.18, 0.52, 0.28)
    yellow = (0.82, 0.72, 0.18)
    shoe1  = (0.35, 0.28, 0.22)
    shoe2  = (0.25, 0.20, 0.16)
    hair   = (0.18, 0.12, 0.10)
    eye_w  = (0.95, 0.95, 0.95)
    pupil  = (0.05, 0.05, 0.05)
    mouth  = (0.65, 0.18, 0.20)

    s = scale
    leg_x = 0.20 * s
    block(x0 - leg_x, 0.78 * s, z0, 0.17 * s, 0.85 * s, 0.17 * s, *skin)
    block(x0 + leg_x, 0.78 * s, z0, 0.17 * s, 0.85 * s, 0.17 * s, *skin)
    block(x0 - leg_x, 0.30 * s, z0 - 0.02, 0.16 * s, 0.78 * s, 0.16 * s, *skin)
    block(x0 + leg_x, 0.30 * s, z0 - 0.02, 0.16 * s, 0.78 * s, 0.16 * s, *skin)
    block(x0 - leg_x, 0.28 * s, z0 - 0.02, 0.19 * s, 0.55 * s, 0.19 * s, *sockW)
    block(x0 + leg_x, 0.28 * s, z0 - 0.02, 0.19 * s, 0.55 * s, 0.19 * s, *sockW)

    for dy, col in [(0.52, green), (0.45, yellow), (0.38, green)]:
        block(x0 - leg_x, dy * s, z0 - 0.02, 0.20 * s, 0.05 * s, 0.20 * s, *col)
        block(x0 + leg_x, dy * s, z0 - 0.02, 0.20 * s, 0.05 * s, 0.20 * s, *col)

    block(x0 - leg_x, 0.06 * s, z0 - 0.20, 0.28 * s, 0.09 * s, 0.55 * s, *shoe1)
    block(x0 + leg_x, 0.06 * s, z0 - 0.20, 0.28 * s, 0.09 * s, 0.55 * s, *shoe1)
    block(x0 - leg_x, 0.06 * s, z0 - 0.34, 0.24 * s, 0.07 * s, 0.22 * s, *shoe2)
    block(x0 + leg_x, 0.06 * s, z0 - 0.34, 0.24 * s, 0.07 * s, 0.22 * s, *shoe2)
    block(x0, 1.28 * s, z0, 0.56 * s, 0.14 * s, 0.28 * s, *pink2)
    block(x0, 1.88 * s, z0, 0.62 * s, 0.80 * s, 0.30 * s, *pink1)
    block(x0, 1.48 * s, z0 - 0.01, 0.74 * s, 0.30 * s, 0.36 * s, *pink1)
    block(x0, 1.30 * s, z0 - 0.01, 0.86 * s, 0.26 * s, 0.42 * s, *pink1)
    block(x0, 2.22 * s, z0, 0.86 * s, 0.26 * s, 0.38 * s, *blueJ)
    block(x0 - 0.27 * s, 1.88 * s, z0 + 0.02, 0.30 * s, 0.88 * s, 0.36 * s, *blueJ)
    block(x0 + 0.27 * s, 1.88 * s, z0 + 0.02, 0.30 * s, 0.88 * s, 0.36 * s, *blueJ)
    shoulder_x = 0.52 * s
    block(x0 - shoulder_x, 2.00 * s, z0, 0.16 * s, 0.72 * s, 0.16 * s, *blueJ)
    block(x0 + shoulder_x, 2.00 * s, z0, 0.16 * s, 0.72 * s, 0.16 * s, *blueJ)
    block(x0 - shoulder_x, 1.48 * s, z0 - 0.02, 0.15 * s, 0.62 * s, 0.15 * s, *blueJ)
    block(x0 + shoulder_x, 1.48 * s, z0 - 0.02, 0.15 * s, 0.62 * s, 0.15 * s, *blueJ)
    block(x0 - shoulder_x, 1.10 * s, z0 - 0.02, 0.13 * s, 0.08 * s, 0.16 * s, *skin)
    block(x0 + shoulder_x, 1.10 * s, z0 - 0.02, 0.13 * s, 0.08 * s, 0.16 * s, *skin)
    block(x0, 2.52 * s, z0 + 0.01, 0.70 * s, 0.36 * s, 0.34 * s, *pink2)
    block(x0, 2.70 * s, z0 + 0.02, 0.22 * s, 0.38 * s, 0.22 * s, *skin)
    block(x0, 2.92 * s, z0 + 0.02, 0.46 * s, 0.54 * s, 0.42 * s, *skin)
    block(x0, 3.12 * s, z0 + 0.02, 0.50 * s, 0.24 * s, 0.46 * s, *hair)
    block(x0, 2.84 * s, z0 + 0.14, 0.50 * s, 0.52 * s, 0.22 * s, *hair)
    block(x0 - 0.25 * s, 2.90 * s, z0 + 0.02, 0.06 * s, 0.11 * s, 0.11 * s, *skin)
    block(x0 + 0.25 * s, 2.90 * s, z0 + 0.02, 0.06 * s, 0.11 * s, 0.11 * s, *skin)

    if draw_face_features:
        face_z = z0 - (0.23 * s)
        block(x0 - 0.11 * s, 2.96 * s, face_z, 0.08 * s, 0.05 * s, 0.04 * s, *eye_w)
        block(x0 + 0.11 * s, 2.96 * s, face_z, 0.08 * s, 0.05 * s, 0.04 * s, *eye_w)
        block(x0 - 0.11 * s, 2.96 * s, face_z - 0.01, 0.03 * s, 0.03 * s, 0.03 * s, *pupil)
        block(x0 + 0.11 * s, 2.96 * s, face_z - 0.01, 0.03 * s, 0.03 * s, 0.03 * s, *pupil)

        block(x0, 2.88 * s, face_z, 0.05 * s, 0.06 * s, 0.05 * s, 0.76, 0.68, 0.60)
        block(x0, 2.80 * s, face_z, 0.14 * s, 0.03 * s, 0.04 * s, *mouth)

def draw_man(x0=0.0, z0=0.0, scale=0.80):
    global draw_face_features
    skin  = (0.75, 0.66, 0.58)
    shirt = (0.12, 0.28, 0.18)
    pants = (0.10, 0.10, 0.12)
    shoe  = (0.06, 0.06, 0.06)
    hair  = (0.08, 0.06, 0.05)
    beard = (0.07, 0.05, 0.04)
    eye_w = (0.95, 0.95, 0.95)
    pupil = (0.05, 0.05, 0.05)
    mouth = (0.45, 0.12, 0.12)
    s = scale
    leg_x = 0.24 * s
    block(x0 - leg_x, 0.88 * s, z0, 0.24 * s, 1.05 * s, 0.24 * s, *pants)
    block(x0 + leg_x, 0.88 * s, z0, 0.24 * s, 1.05 * s, 0.24 * s, *pants)
    block(x0 - leg_x, 0.32 * s, z0 - 0.03, 0.21 * s, 0.95 * s, 0.21 * s, *pants)
    block(x0 + leg_x, 0.32 * s, z0 - 0.03, 0.21 * s, 0.95 * s, 0.21 * s, *pants)
    block(x0 - leg_x, 0.05 * s, z0 - 0.24, 0.30 * s, 0.09 * s, 0.60 * s, *shoe)
    block(x0 + leg_x, 0.05 * s, z0 - 0.24, 0.30 * s, 0.09 * s, 0.60 * s, *shoe)
    block(x0, 1.45 * s, z0, 0.64 * s, 0.26 * s, 0.32 * s, *pants)
    block(x0, 2.20 * s, z0, 0.78 * s, 1.05 * s, 0.36 * s, *shirt)
    block(x0, 2.72 * s, z0, 0.92 * s, 0.30 * s, 0.40 * s, *shirt)
    shoulder_x = 0.58 * s
    block(x0 - shoulder_x, 2.20 * s, z0, 0.18 * s, 0.85 * s, 0.18 * s, *shirt)
    block(x0 + shoulder_x, 2.20 * s, z0, 0.18 * s, 0.85 * s, 0.18 * s, *shirt)
    block(x0 - shoulder_x, 1.58 * s, z0 - 0.02, 0.16 * s, 0.75 * s, 0.16 * s, *skin)
    block(x0 + shoulder_x, 1.58 * s, z0 - 0.02, 0.16 * s, 0.75 * s, 0.16 * s, *skin)
    block(x0 - shoulder_x, 1.16 * s, z0 - 0.02, 0.16 * s, 0.09 * s, 0.20 * s, *skin)
    block(x0 + shoulder_x, 1.16 * s, z0 - 0.02, 0.16 * s, 0.09 * s, 0.20 * s, *skin)
    block(x0, 2.98 * s, z0 + 0.02, 0.22 * s, 0.24 * s, 0.22 * s, *skin)
    block(x0, 3.25 * s, z0 + 0.02, 0.50 * s, 0.56 * s, 0.46 * s, *skin)
    block(x0, 3.45 * s, z0 + 0.02, 0.52 * s, 0.22 * s, 0.48 * s, *hair)
    block(x0, 3.12 * s, z0 - 0.05, 0.36 * s, 0.20 * s, 0.30 * s, *beard)
    block(x0, 2.98 * s, z0 - 0.06, 0.30 * s, 0.18 * s, 0.26 * s, *beard)

    if draw_face_features:
        face_z = z0 - (0.26 * s)
        block(x0 - 0.12 * s, 3.30 * s, face_z, 0.09 * s, 0.05 * s, 0.04 * s, *eye_w)
        block(x0 + 0.12 * s, 3.30 * s, face_z, 0.09 * s, 0.05 * s, 0.04 * s, *eye_w)
        block(x0 - 0.12 * s, 3.30 * s, face_z - 0.01, 0.03 * s, 0.03 * s, 0.03 * s, *pupil)
        block(x0 + 0.12 * s, 3.30 * s, face_z - 0.01, 0.03 * s, 0.03 * s, 0.03 * s, *pupil)
        block(x0, 3.20 * s, face_z, 0.06 * s, 0.07 * s, 0.06 * s, *(0.70, 0.62, 0.54))
        block(x0, 3.10 * s, face_z, 0.16 * s, 0.03 * s, 0.04 * s, *mouth)

    block(x0 - 0.28 * s, 3.18 * s, z0 + 0.02, 0.07 * s, 0.12 * s, 0.12 * s, *skin)
    block(x0 + 0.28 * s, 3.18 * s, z0 + 0.02, 0.07 * s, 0.12 * s, 0.12 * s, *skin)

MAX_HP = 10
MAX_STAM = 10
MAX_REVIVE_TOKENS = 2  

characters = [
    {"name": "girl", "draw": draw_girl, "scale": 0.70 * player_scale_mul, "x": 0.0,  "z": 0.0,  "angle": 0.0, "caught": False, "trap_i": -1, "caught_time": 0.0, "walk_t": 0.0,
     "hp": MAX_HP, "deaths": 0, "alive": True,"stam": MAX_STAM},

    {"name": "man",  "draw": draw_man,  "scale": 0.80 * player_scale_mul, "x": 1.4,  "z": 1.4,  "angle": 0.0, "caught": False, "trap_i": -1, "caught_time": 0.0, "walk_t": 0.0,
     "hp": MAX_HP, "deaths": 0, "alive": True,"weapon": "pistol", "pistol_ammo": 35,"mg_ammo": 200, "flame_fuel": 10},

    {"name": "boy",  "draw": draw_boy,  "scale": 0.72 * player_scale_mul, "x": -1.4, "z": 1.4,  "angle": 0.0,"caught": False, "trap_i": -1, "caught_time": 0.0, "walk_t": 0.0,
     "hp": MAX_HP, "deaths": 0, "alive": True, "knives": 15},
]

team_revive_tokens = MAX_REVIVE_TOKENS

def draw_character(idx):
    global draw_face_features
    c = characters[idx]
    t = c["walk_t"]
    bob = 0.10 * math.sin(t * 8.0)
    sway = 2.5 * math.sin(t * 8.0)

    glPushMatrix()
    glTranslatef(c["x"], 0.0, c["z"])
    glRotatef(c["angle"], 0, 1, 0)

    if c["alive"] and (not c["caught"]):
        glTranslatef(0.0, bob, 0.0)
        glRotatef(sway, 0, 1, 0)

    if not c["alive"]:
        glRotatef(90, 0, 0, 1)

    old_face = draw_face_features
    draw_face_features = camera_in_front_of_character(c["x"], c["z"], c["angle"])

    c["draw"](x0=0.0, z0=0.0, scale=c["scale"])
    draw_face_features = old_face

    if idx == 1 and c["alive"]:
        draw_man_weapon_attachment(c)

    glPopMatrix()


def draw_leaf(px, py, pz, facing=0.0, scale=1.0):
    glPushMatrix()
    glTranslatef(px, py, pz)
    glRotatef(facing, 0, 1, 0)
    glRotatef(25, 1, 0, 0)
    glScalef(0.55 * scale, 0.22 * scale, 0.12 * scale)
    glColor3f(0.02, 0.02, 0.02)
    glutSolidCube(1.0)
    glPopMatrix()

traps = []

def seed_corridor_traps(count=22, seed=21):
    global traps
    traps = []
    random.seed(seed)
    sx, sz = spawn_point()
    used = []
    if not corridors:
        return
    tries = 0
    while len(traps) < count and tries < 15000:
        tries += 1
        c = random.choice(corridors)
        if dist2(c["cx"], c["cz"], sx, sz) < safe_radius_sqr:
            continue

        if c["type"] == "h":
            x = random.uniform(c["cx"] - c["len"]/2 + 5.0, c["cx"] + c["len"]/2 - 5.0)
            if random.random() < 0.5:
                z = c["cz"] + c["w"]/2
                nx, nz = 0.0, -1.0
            else:
                z = c["cz"] - c["w"]/2
                nx, nz = 0.0, 1.0
            ax = x
            az = z + nz * (wall_t * 0.5)
        else:
            z = random.uniform(c["cz"] - c["len"]/2 + 5.0, c["cz"] + c["len"]/2 - 5.0)
            if random.random() < 0.5:
                x = c["cx"] + c["w"]/2
                nx, nz = -1.0, 0.0
            else:
                x = c["cx"] - c["w"]/2
                nx, nz = 1.0, 0.0
            ax = x + nx * (wall_t * 0.5)
            az = z

        if dist2(ax, az, sx, sz) < safe_radius_sqr:
            continue

        ok = True
        for (ux, uz) in used:
            if dist2(ax, az, ux, uz) < (16.0 * 16.0):
                ok = False
                break
        if not ok:
            continue

        used.append((ax, az))
        traps.append({
            "ax": ax, "az": az, "nx": nx, "nz": nz,
            "extend": 0.0, "active": False, "cooldown": 0.0,
            "holding_idx": -1, "dead": False
        })

def damage_character(ci, amount=1):
    global cheat_mode
    if cheat_mode:
        return  
    c = characters[ci]
    if not c["alive"]:
        return
    c["hp"] -= amount
    if c["hp"] <= 0:
        c["hp"] = 0
        c["alive"] = False
        c["caught"] = False
        c["trap_i"] = -1
        c["deaths"] += 1

def check_game_over_conditions():
    global game_state
    for c in characters:
        if c["deaths"] >= 2:
            game_state = "over"
            return
    if all((not c["alive"]) for c in characters):
        game_state = "over"

def update_traps(dt):
    if not traps:
        return
    for t in traps:
        if t["dead"]:
            continue
        if t["holding_idx"] != -1:
            t["extend"] = 1.0
            t["active"] = True
            t["cooldown"] = hold_time
            continue
        if t["cooldown"] > 0.0:
            t["cooldown"] -= dt
            if t["cooldown"] < 0.0:
                t["cooldown"] = 0.0
        triggered = False
        for c in characters:
            if (not c["alive"]) or c["caught"]:
                continue
            dx = c["x"] - t["ax"]
            dz = c["z"] - t["az"]
            if math.sqrt(dx*dx + dz*dz) < trigger_dis and t["cooldown"] == 0.0:
                triggered = True
                break

        if triggered:
            t["active"] = True
            t["cooldown"] = hold_time
        if t["cooldown"] == 0.0:
            t["active"] = False

        if t["active"]:
            t["extend"] += extend_speed * dt
        else:
            t["extend"] -= retract_speed * dt

        t["extend"] = clamp_value(t["extend"], 0.0, 1.0)

def check_grab():
    if not traps:
        return

    for ci, c in enumerate(characters):
        if (not c["alive"]) or c["caught"]:
            continue
        best_ti = -1
        best_d2 = 1e18
        for ti, t in enumerate(traps):
            if t["dead"]:
                continue
            if t["holding_idx"] != -1:
                continue
            e = t["extend"]
            if e < 0.35:
                continue
            vx = c["x"] - t["ax"]
            vz = c["z"] - t["az"]
            forward = vx * t["nx"] + vz * t["nz"]
            if forward < 0.0:
                continue
            tx = -t["nz"]
            tz =  t["nx"]
            lateral = abs(vx * tx + vz * tz)
            reach = reach_max * e
            if lateral > grabx_rad:
                continue
            if forward <= reach + grabz_extra:
                d2 = vx*vx + vz*vz
                if d2 < best_d2:
                    best_d2 = d2
                    best_ti = ti
        if best_ti != -1:
            c["caught"] = True
            c["trap_i"] = best_ti
            c["caught_time"] = time.time()
            traps[best_ti]["holding_idx"] = ci
            traps[best_ti]["extend"] = 1.0
            traps[best_ti]["active"] = True
            traps[best_ti]["cooldown"] = hold_time
            damage_character(ci, 1)
            check_game_over_conditions()

def destroy_trap(i):
    if not (0 <= i < len(traps)):
        return
    t = traps[i]
    if t["dead"]:
        return
    hi = t["holding_idx"]
    if hi != -1 and 0 <= hi < len(characters):
        characters[hi]["caught"] = False
        characters[hi]["trap_i"] = -1
        characters[hi]["caught_time"] = 0.0
    t["holding_idx"] = -1
    t["dead"] = True
    t["active"] = False
    t["extend"] = 0.0

def rescue_or_revive_nearby(control_character_idx):
    global team_revive_tokens
    rescuer = characters[control_character_idx]
    if not rescuer["alive"]:
        return False

    RESCUE_D2 = 8.5 * 8.5
    if team_revive_tokens > 0 and control_character_idx in (0, 2):
        for i, c in enumerate(characters):
            if i == control_character_idx:
                continue
            if c["alive"]:
                continue
            if dist2(rescuer["x"], rescuer["z"], c["x"], c["z"]) <= RESCUE_D2:
                c["alive"] = True
                c["hp"] = MAX_HP
                c["caught"] = False
                c["trap_i"] = -1
                c["walk_t"] = 0.0
                team_revive_tokens -= 1
                return True

    for i, c in enumerate(characters):
        if i == control_character_idx:
            continue
        if not c["caught"]:
            continue
        if dist2(rescuer["x"], rescuer["z"], c["x"], c["z"]) <= RESCUE_D2:
            ti = c["trap_i"]
            c["caught"] = False
            c["trap_i"] = -1
            c["caught_time"] = 0.0
            if 0 <= ti < len(traps):
                traps[ti]["holding_idx"] = -1
                traps[ti]["active"] = False
                traps[ti]["extend"] = 0.0
                traps[ti]["cooldown"] = 1.0
            return True
    return False

def draw_trap(t, tnow):
    if t["dead"]:
        return
    ax, az = t["ax"], t["az"]
    nx, nz = t["nx"], t["nz"]
    e = t["extend"]
    seam_col = (0.06, 0.06, 0.07)
    seam_y = wall_h * 0.55
    seam_len = 3.2
    seam_th = WALL_SEAM_ONLY_T
    if abs(nx) > 0.5:
        sx = seam_th
        sz = seam_len
    else:
        sx = seam_len
        sz = seam_th
    block(ax + nx * 0.02, seam_y, az + nz * 0.02, sx, 2.8, sz, *seam_col)

    if e < 0.22:
        return
    tx = -nz
    tz =  nx
    vein_dark = (0.18, 0.04, 0.06)
    vein_mid  = (0.38, 0.06, 0.11)
    vein_tip  = (0.75, 0.14, 0.20)
    mid_y = wall_h * 0.5
    root_w = 2.6
    root_t = 0.40
    if abs(nx) > 0.5:
        rx_sx = root_t
        rx_sz = root_w
    else:
        rx_sx = root_w
        rx_sz = root_t
    block(ax + nx * 0.06, mid_y, az + nz * 0.06, rx_sx, wall_h, rx_sz, *vein_dark)

    if e < 0.35:
        return
    reach = reach_max * e
    margin = 0.8
    usable = (wall_h - 2 * margin)

    for bi in range(8):
        bp = bi / 7.0
        base_y = margin + bp * usable
        for si in range(3):
            side = (si - 1.0)
            base_off = 0.65 * side
            for k in range(12):
                p = (k + 1) / 12.0
                out = reach * p
                wig_t = 0.55 * e * math.sin(tnow * 2.7 + base_y * 0.8 + si * 2.0 + k * 0.8)
                wig_y = 0.70 * e * math.sin(tnow * 2.0 + bp * 6.0 + k * 0.9 + ax * 0.1)
                px = ax + nx * (0.25 + out) + tx * (base_off + wig_t)
                py = base_y + wig_y * 0.20
                pz = az + nz * (0.25 + out) + tz * (base_off + wig_t)
                sx2 = 0.70 * (1.0 - 0.60 * p)
                sy2 = 0.50 * (1.0 - 0.55 * p)
                sz2 = 0.90 * (1.0 - 0.35 * p)
                r = vein_mid[0] + (vein_tip[0] - vein_mid[0]) * p
                g = vein_mid[1] + (vein_tip[1] - vein_mid[1]) * p
                b = vein_mid[2] + (vein_tip[2] - vein_mid[2]) * p
                block(px, py, pz, sx2, sy2, sz2, r, g, b)

                if e > 0.60 and (k % 5) == 0 and p > 0.30:
                    draw_leaf(px + tx * 0.40, py + 0.08, pz + tz * 0.40, facing=(si * 40 + k * 20), scale=0.75)

demogorgons = []
demo_scale = 2.05
demo_hp = 2
demo_speed = 0.055
demo_r2 = 75.0 * 75.0
demo_hit_interval = 0.8  

def draw_demogorgon_model():
    skin = (0.6, 0.58, 0.55)
    dark = (0.15, 0.05, 0.05)
    red  = (0.45, 0.05, 0.05)
    block(-0.22, 0.80, 0.0, 0.28, 1.35, 0.28, *skin)
    block( 0.22, 0.80, 0.0, 0.28, 1.35, 0.28, *skin)
    block(-0.22, 0.25, 0.0, 0.25, 0.95, 0.25, *skin)
    block( 0.22, 0.25, 0.0, 0.25, 0.95, 0.25, *skin)
    block(-0.22, 0.03, -0.25, 0.32, 0.08, 0.65, *dark)
    block( 0.22, 0.03, -0.25, 0.32, 0.08, 0.65, *dark)
    block(0.0, 1.95, 0.0, 0.62, 2.05, 0.35, *skin)
    block(-0.72, 1.95, 0.0, 0.16, 1.70, 0.16, *skin)
    block( 0.72, 1.95, 0.0, 0.16, 1.70, 0.16, *skin)
    block(-0.72, 0.98, 0.0, 0.12, 0.08, 0.12, *dark)
    block( 0.72, 0.98, 0.0, 0.12, 0.08, 0.12, *dark)
    head_x, head_y, head_z = 0.0, 3.35, 0.0
    block(head_x, head_y, head_z, 0.50, 0.40, 0.50, *dark)
    flower_z = head_z - 0.42
    block(head_x, head_y, head_z - 0.30, 0.18, 0.18, 0.18, 0.0, 0.0, 0.0)
    for i in range(5):
        glPushMatrix()
        glTranslatef(head_x, head_y, flower_z)
        glRotatef(i * 72.0, 0, 0, 1)
        glTranslatef(0.0, 0.32, 0.0)
        glScalef(0.55, 0.85, 0.12)
        glColor3f(*red)
        glutSolidCube(1.0)
        glPopMatrix()

def draw_demogorgon_world(d):
    if d["dead"]:
        return
    glPushMatrix()
    glTranslatef(d["x"], 0.0, d["z"])
    glRotatef(d["angle"], 0, 1, 0)
    glScalef(d["scale"], d["scale"], d["scale"])
    draw_demogorgon_model()
    glPopMatrix()

def get_demo_radius(d):
    return 1.85 * (d["scale"] / 2.0)

def resolve_collision_demo(d):
    x0, x1, z0, z1 = compute_world_bounds()
    d["x"] = clamp_value(d["x"], x0 + 3.0, x1 - 3.0)
    d["z"] = clamp_value(d["z"], z0 + 3.0, z1 - 3.0)

    r = get_demo_radius(d)
    for _ in range(3):
        hit_any = False
        for (bx, bz, bw, bd) in walls:
            if circle_aabb_hit(d["x"], d["z"], r, bx, bz, bw, bd):
                hit_any = True
                hx = bw * 0.5
                hz = bd * 0.5
                px = clamp_value(d["x"], bx - hx, bx + hx)
                pz = clamp_value(d["z"], bz - hz, bz + hz)
                dx = d["x"] - px
                dz = d["z"] - pz
                d2 = dx*dx + dz*dz
                if d2 < 1e-9:
                    d["x"] += 0.4
                    d["z"] += 0.4
                else:
                    dist = math.sqrt(d2)
                    push = (r - dist) + 0.10
                    d["x"] += (dx / dist) * push
                    d["z"] += (dz / dist) * push
        if not hit_any:
            break

def seed_fixed_demogorgons(total=12, seed=99):
    demogorgons.clear()
    random.seed(seed)
    sx, sz = spawn_point()
    if not corridors:
        return
    used = []
    tries = 0
    while len(demogorgons) < total and tries < 20000:
        tries += 1
        c = random.choice(corridors)
        if dist2(c["cx"], c["cz"], sx, sz) < safe_radius_sqr:
            continue
        if c["type"] == "h":
            x = random.uniform(c["cx"] - c["len"]/2 + 5.0, c["cx"] + c["len"]/2 - 5.0)
            z = c["cz"] + random.uniform(-c["w"]/2 + 2.0, c["w"]/2 - 2.0)
        else:
            z = random.uniform(c["cz"] - c["len"]/2 + 5.0, c["cz"] + c["len"]/2 - 5.0)
            x = c["cx"] + random.uniform(-c["w"]/2 + 2.0, c["w"]/2 - 2.0)
        if dist2(x, z, sx, sz) < safe_radius_sqr:
            continue
        ok = True
        for (ux, uz) in used:
            if dist2(x, z, ux, uz) < (20.0 * 20.0):
                ok = False
                break
        if not ok:
            continue
        used.append((x, z))
        demogorgons.append({
            "x": x, "z": z,
            "angle": random.random() * 360.0,
            "scale": demo_scale,
            "hp": demo_hp,
            "dead": False,
            "stun_until": 0.0,
            "pistol_hits": 0,
            "knife_hits": 0,
            "next_hit_time": [0.0, 0.0, 0.0],  
        })

def push_demo_away_from_players(d):
    if d["dead"]:
        return
    dr = get_demo_radius(d)
    for p in characters:
        if not p["alive"]:
            continue
        pr = get_char_radius(p)
        min_dist = dr + pr + 0.7
        dx = d["x"] - p["x"]
        dz = d["z"] - p["z"]
        dist = math.sqrt(dx*dx + dz*dz)
        if dist < 1e-6:
            d["x"] += 0.6
            d["z"] += 0.6
            continue
        if dist < min_dist:
            push = (min_dist - dist) + 0.05
            d["x"] += (dx / dist) * push
            d["z"] += (dz / dist) * push

def update_demogorgons(dt, now):
    if game_state != "play":
        return
    for d in demogorgons:
        if d["dead"]:
            continue
        if now < d["stun_until"]:
            push_demo_away_from_players(d)
            resolve_collision_demo(d)
            continue
        best_i = -1
        best_d2 = 1e18
        for i, p in enumerate(characters):
            if not p["alive"]:
                continue
            pd2 = dist2(d["x"], d["z"], p["x"], p["z"])
            if pd2 < best_d2:
                best_d2 = pd2
                best_i = i
        if best_i != -1 and best_d2 < demo_r2:
            p = characters[best_i]
            dx = p["x"] - d["x"]
            dz = p["z"] - d["z"]
            dist = math.sqrt(dx*dx + dz*dz)
            if dist > 1e-6:
                vx = dx / dist
                vz = dz / dist
                d["x"] += vx * demo_speed
                d["z"] += vz * demo_speed
                d["angle"] = wrap_angle(math.degrees(math.atan2(-vx, -vz)))

        for ci, p in enumerate(characters):
            if not p["alive"]:
                continue
            pr = get_char_radius(p)
            dr = get_demo_radius(d)
            attack_dist = pr + dr + 1.05
            if dist2(d["x"], d["z"], p["x"], p["z"]) <= (attack_dist * attack_dist):
                if now >= d["next_hit_time"][ci]:
                    d["next_hit_time"][ci] = now + demo_hit_interval
                    damage_character(ci, 1)
                    check_game_over_conditions()
        push_demo_away_from_players(d)
        resolve_collision_demo(d)

tk_demo_range = 26.0
tk_trap_range = 18.0
tk_cooldown = 0.55
tk_cd = 0.0
tk_flash_t = 0.0
tk_flash_pos = None

def telekinesis_blast():
    global tk_cd, tk_flash_t, tk_flash_pos, cheat_mode
    if tk_cd > 0.0:
        return
    if control_idx != 0:
        return
    girl = characters[0]
    if (not girl["alive"]) or girl["caught"]:
        return

    if (not cheat_mode) and girl["stam"] <= 0:
        return

    gx, gz = girl["x"], girl["z"]

    if not cheat_mode:
        girl["stam"] = max(0, girl["stam"] - 1)

    for d in demogorgons:
        if d["dead"]:
            continue
        if dist2(gx, gz, d["x"], d["z"]) <= (tk_demo_range * tk_demo_range):
            d["hp"] -= 1
            if d["hp"] <= 0:
                d["dead"] = True

    for i, t in enumerate(traps):
        if t["dead"]:
            continue
        if dist2(gx, gz, t["ax"], t["az"]) <= (tk_trap_range * tk_trap_range):
            destroy_trap(i)

    tk_cd = tk_cooldown
    tk_flash_t = 0.25
    tk_flash_pos = (gx, gz)

def draw_tk_flash():
    global tk_flash_t
    if tk_flash_t <= 0.0 or tk_flash_pos is None:
        return
    x, z = tk_flash_pos
    t = tk_flash_t
    r = 2.0 + (1.0 - t/0.25) * 10.0
    glColor3f(1.0, 0.35, 0.35)
    glBegin(GL_LINE_STRIP)
    first = None
    for i in range(48):
        a = (i/48.0) * math.pi * 2.0
        vx = x + r * math.cos(a)
        vz = z + r * math.sin(a)
        if first is None:
            first = (vx, vz)
        glVertex3f(vx, 1.8, vz)
    if first is not None:
        glVertex3f(first[0], 1.8, first[1])
    glEnd()

recharge_range2 = 10.0 * 10.0
def boy_recharge_girl():
    if control_idx != 2:
        return
    boy = characters[2]
    girl = characters[0]
    if (not boy["alive"]) or boy["caught"]:
        return
    if not girl["alive"]:
        return
    if dist2(boy["x"], boy["z"], girl["x"], girl["z"]) <= recharge_range2:
        girl["stam"] = min(MAX_STAM, girl["stam"] + 2)

knife_projectiles = [] 
knife_speed = 1.15
knife_life = 3.2

def spawn_knife():
    global cheat_mode
    boy = characters[2]
    if (not boy["alive"]) or boy["caught"]:
        return
    if (not cheat_mode) and boy["knives"] <= 0:
        return
    rad = math.radians(boy["angle"])
    fwd_x = -math.sin(rad)
    fwd_z = -math.cos(rad)
    if not cheat_mode:
        boy["knives"] -= 1
    knife_projectiles.append({
        "x": boy["x"] + fwd_x * 2.2,
        "z": boy["z"] + fwd_z * 2.2,
        "y": 2.0,
        "vx": fwd_x,
        "vz": fwd_z,
        "life": knife_life
    })

def draw_simple_knife(px, py, pz, yaw):
    glPushMatrix()
    glTranslatef(px, py, pz)
    glRotatef(yaw, 0, 1, 0)
    block(0.0, 0.0, 0.0, 0.12, 0.06, 0.85, 0.85, 0.85, 0.90)
    block(0.0, -0.03, 0.48, 0.16, 0.10, 0.18, 0.90, 0.75, 0.25)
    block(0.0, -0.03, 0.62, 0.12, 0.10, 0.22, 0.55, 0.32, 0.12)
    glPopMatrix()

def update_knives(dt, now):
    if game_state != "play":
        return
    new = []
    for k in knife_projectiles:
        k["life"] -= dt
        if k["life"] <= 0:
            continue
        k["x"] += k["vx"] * knife_speed
        k["z"] += k["vz"] * knife_speed
        destroyed_trap = False
        for i, t in enumerate(traps):
            if t["dead"]:
                continue
            if dist2(k["x"], k["z"], t["ax"], t["az"]) <= (3.2 * 3.2):
                destroy_trap(i)
                destroyed_trap = True
                break
        if destroyed_trap:
            continue
        hit = False
        for d in demogorgons:
            if d["dead"]:
                continue
            if dist2(k["x"], k["z"], d["x"], d["z"]) <= (5.0 * 5.0):
                d["knife_hits"] += 1
                if d["knife_hits"] >= 3:
                    d["knife_hits"] = 0
                    d["stun_until"] = max(d["stun_until"], now + 7.0)
                hit = True
                break
        if hit:
            continue
        new.append(k)
    knife_projectiles[:] = new

def draw_knives():
    for k in knife_projectiles:
        yaw = math.degrees(math.atan2(-k["vx"], -k["vz"]))
        draw_simple_knife(k["x"], k["y"], k["z"], yaw)


bullets = [] 
bullet_size = 0.10
pistol_speed = 2.8  
pistol_life = 2.2

def spawn_pistol_bullet():
    global cheat_mode
    man = characters[1]
    if (not man["alive"]) or man["caught"]:
        return
    if man["weapon"] != "pistol":
        return
    if (not cheat_mode) and man["pistol_ammo"] <= 0:
        return
    rad = math.radians(man["angle"])
    fwd_x = -math.sin(rad)
    fwd_z = -math.cos(rad)
    if not cheat_mode:
        man["pistol_ammo"] -= 1
    bullets.append({
        "x": man["x"] + fwd_x * 2.4,
        "z": man["z"] + fwd_z * 2.4,
        "y": 2.1,
        "vx": fwd_x,
        "vz": fwd_z,
        "life": pistol_life,
        "type": "pistol"
    })

mg_burst = 10
mg_speed = 3.2
mg_life = 2.0
def spawn_mg_burst():
    global cheat_mode
    man = characters[1]
    if (not man["alive"]) or man["caught"]:
        return
    if man["weapon"] != "mg":
        return
    if (not cheat_mode) and man["mg_ammo"] < mg_burst:
        return
    rad = math.radians(man["angle"])
    fwd_x = -math.sin(rad)
    fwd_z = -math.cos(rad)
    if not cheat_mode:
        man["mg_ammo"] -= mg_burst
    for _ in range(mg_burst):
        spread = (random.random() - 0.5) * 0.06
        vx = fwd_x + spread
        vz = fwd_z + spread
        inv = 1.0 / max(1e-6, math.sqrt(vx*vx + vz*vz))
        vx *= inv
        vz *= inv
        bullets.append({
            "x": man["x"] + fwd_x * 2.4,
            "z": man["z"] + fwd_z * 2.4,
            "y": 2.1,
            "vx": vx,
            "vz": vz,
            "life": mg_life,
            "type": "mg"
        })

flames = [] 
flame_life = 0.25
flame_range = 14.0
def use_flamethrower():
    global cheat_mode
    man = characters[1]
    if (not man["alive"]) or man["caught"]:
        return
    if man["weapon"] != "flame":
        return
    if (not cheat_mode) and man["flame_fuel"] <= 0:
        return
    if not cheat_mode:
        man["flame_fuel"] -= 1
    flames.append({"x": man["x"], "z": man["z"], "life": flame_life, "yaw": man["angle"]})
    rad = math.radians(man["angle"])
    fwd_x = -math.sin(rad)
    fwd_z = -math.cos(rad)
    for d in demogorgons:
        if d["dead"]:
            continue
        dx = d["x"] - man["x"]
        dz = d["z"] - man["z"]
        dist = math.sqrt(dx*dx + dz*dz)
        if dist > flame_range:
            continue
        if dist > 1e-6:
            vx = dx / dist
            vz = dz / dist
            dot = vx * fwd_x + vz * fwd_z
            if dot > 0.75:
                d["dead"] = True

    for i, t in enumerate(traps):
        if t["dead"]:
            continue
        dx = t["ax"] - man["x"]
        dz = t["az"] - man["z"]
        dist = math.sqrt(dx*dx + dz*dz)
        if dist > flame_range:
            continue
        if dist > 1e-6:
            vx = dx / dist
            vz = dz / dist
            dot = vx * fwd_x + vz * fwd_z
            if dot > 0.75:
                destroy_trap(i)

def draw_flames():
    for f in flames:
        t = f["life"]
        glPushMatrix()
        glTranslatef(f["x"], 1.6, f["z"])
        glRotatef(f["yaw"], 0, 1, 0)
        glColor3f(1.0, 0.55, 0.12)
        glBegin(GL_QUADS)
        w = 2.0 + (0.25 - t) * 12.0
        h = 1.2 + (0.25 - t) * 4.0
        z0 = -2.0
        z1 = -2.0 - w
        glVertex3f(-0.6, 0.0, z0)
        glVertex3f( 0.6, 0.0, z0)
        glVertex3f( 0.6, h,  z1)
        glVertex3f(-0.6, h,  z1)
        glEnd()
        glPopMatrix()

def update_flames(dt):
    new = []
    for f in flames:
        f["life"] -= dt
        if f["life"] > 0:
            new.append(f)
    flames[:] = new

def update_bullets(dt, now):
    if game_state != "play":
        return
    new = []
    for b in bullets:
        b["life"] -= dt
        if b["life"] <= 0:
            continue
        speed = pistol_speed if b["type"] == "pistol" else mg_speed
        b["x"] += b["vx"] * speed
        b["z"] += b["vz"] * speed

        hit = False
        for d in demogorgons:
            if d["dead"]:
                continue
            if dist2(b["x"], b["z"], d["x"], d["z"]) <= (5.0 * 5.0):
                if b["type"] == "pistol":
                    d["pistol_hits"] += 1
                    if d["pistol_hits"] >= 3:
                        d["pistol_hits"] = 0
                        d["stun_until"] = max(d["stun_until"], now + 7.0)
                    hit = True
                else:
                    d["hp"] -= 0.2
                    if d["hp"] <= 0:
                        d["dead"] = True
                    hit = True
                break
        if hit:
            continue

        for i, t in enumerate(traps):
            if t["dead"]:
                continue
            if dist2(b["x"], b["z"], t["ax"], t["az"]) <= (3.2 * 3.2):
                destroy_trap(i)
                hit = True
                break
        if hit:
            continue
        new.append(b)
    bullets[:] = new

def draw_bullets():
    for b in bullets:
        glPushMatrix()
        glTranslatef(b["x"], b["y"], b["z"])
        if b["type"] == "pistol":
            glColor3f(1.0, 0.25, 0.25)
        else:
            glColor3f(0.95, 0.95, 0.95)
        glutSolidCube(bullet_size)
        glPopMatrix()

def draw_man_weapon_attachment(man):
    glPushMatrix()
    glTranslatef(0.55, 2.05, -0.35)
    if man["weapon"] == "pistol":
        block(0.0, 0.0, 0.0, 0.38, 0.14, 0.20, 0.10, 0.10, 0.10)
        block(0.10, -0.10, 0.0, 0.12, 0.18, 0.10, 0.10, 0.10, 0.10)
    elif man["weapon"] == "mg":
        block(0.0, 0.0, -0.05, 0.70, 0.18, 0.22, 0.08, 0.08, 0.08)
        block(0.0, -0.12, 0.10, 0.18, 0.28, 0.18, 0.08, 0.08, 0.08)
        block(0.0, 0.0, -0.32, 0.18, 0.14, 0.55, 0.10, 0.10, 0.10)
    else:
        block(-0.22, 0.0, 0.18, 0.22, 0.34, 0.22, 0.12, 0.35, 0.12)
        block( 0.00, 0.0, 0.18, 0.22, 0.34, 0.22, 0.12, 0.35, 0.12)
        block(0.20, 0.00, -0.05, 0.70, 0.18, 0.22, 0.10, 0.10, 0.10)
        block(0.20, 0.00, -0.35, 0.20, 0.18, 0.55, 0.10, 0.10, 0.10)
    glPopMatrix()

def ease01(t):
    t = clamp_value(t, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)

def draw_gate_frame_and_tendrils(w, h):
    recess_depth = 0.25
    block(0, h*0.52, -recess_depth*0.5, w*1.25, h*1.10, recess_depth, 0.22, 0.22, 0.24)
    rim_depth = 0.30
    block(0, h*0.52, 0.02, w*1.10, h*0.98, rim_depth, 0.08, 0.07, 0.07)

def draw_glow_core(w, h, glow=1.0, damaged=False, crack=0.0):
    gmul = glow * (0.75 if damaged else 1.0)
    block(0.0, h*0.52, 0.20, w*0.70, h*0.82, 0.18, 0.60*gmul, 0.10*gmul, 0.10*gmul)
    block(0.0, h*0.52, 0.24, w*0.60, h*0.72, 0.14, 0.95*gmul, 0.20*gmul, 0.10*gmul)
    block(0.0, h*0.52, 0.30, w*0.22, h*0.62, 0.10, 1.0*gmul, 0.55*gmul, 0.10*gmul)
    if damaged:
        seam = 0.10 + 0.25 * crack
        block(w*0.26, h*0.52, 0.32, w*0.03, h*0.70, 0.12, seam, 0.02, 0.02)

def draw_rip_opening(w, h, rip01, phase, glow, damaged=False, jam01=0.0):
    r = ease01(rip01)
    if damaged:
        r = ease01(0.12 * jam01)
    tear_w = (w * 0.08) + (w * 0.34) * r
    tear_h = h * 0.78
    hot = glow * (0.9 + 0.6 * r)
    block(0.0, h*0.52, 0.36, tear_w, tear_h, 0.10, 1.0*hot, 0.55*hot, 0.12*hot)

def draw_gate_local(g, kind="good"):
    w = g["w"]
    h = g["h"]
    glPushMatrix()
    glTranslatef(g["x"], g["y"], g["z"])
    draw_gate_frame_and_tendrils(w, h)
    if kind == "good":
        draw_glow_core(w, h, glow=g["glow"], damaged=False)
        draw_rip_opening(w, h, g["rip"], g["phase"], g["glow"], damaged=False)
    else:
        draw_glow_core(w, h, glow=g["glow"], damaged=True, crack=g["crack"])
        draw_rip_opening(w, h, 0.0, g["jam_phase"], g["glow"], damaged=True, jam01=g["jam"])
    glPopMatrix()

good_gate_world = None
damaged_gates_world = []
def wall_normal_toward_center(bx, bz, bw, bd):
    if bw < bd:
        nx = -1.0 if bx > 0 else 1.0
        nz = 0.0
    else:
        nx = 0.0
        nz = -1.0 if bz > 0 else 1.0
    return nx, nz

def yaw_from_normal(nx, nz):
    return math.degrees(math.atan2(nx, nz))

def draw_gate_world(gw, kind="good"):
    glPushMatrix()
    glTranslatef(gw["wx"], 0.0, gw["wz"])
    glRotatef(yaw_from_normal(gw["nx"], gw["nz"]), 0, 1, 0)
    draw_gate_local(gw["gate"], kind=kind)
    glPopMatrix()

def pick_gate_spots(fake_count=8, seed=33):
    global good_gate_world, damaged_gates_world
    random.seed(seed)
    damaged_gates_world = []
    good_gate_world = None
    sx, sz = spawn_point()
    candidates = []
    for (bx, bz, bw, bd) in walls:
        if max(bw, bd) < 10.0:
            continue
        nx, nz = wall_normal_toward_center(bx, bz, bw, bd)
        if bw < bd:
            wx = bx + (bw/2) * nx
            wz = bz
        else:
            wx = bx
            wz = bz + (bd/2) * nz

        if dist2(wx, wz, sx, sz) < safe_radius_sqr:
            continue

        candidates.append((dist2(wx, wz, sx, sz), wx, wz, nx, nz))

    if not candidates:
        return

    candidates.sort(key=lambda t: t[0], reverse=True)
    _, wx, wz, nx, nz = candidates[0]

    good_gate = {
        "x": 0.0, "y": 0.0, "z": 0.30,  "w": 5.0, "h": 8.2, "rip_target": 0.0, "rip": 0.0,
        "glow": 1.0, "phase": 0.0, "opened": False,"open_cmd": False,
    }
    good_gate_world = {"wx": wx, "wz": wz, "nx": nx, "nz": nz, "gate": good_gate}
    used = [(wx, wz)]
    tries = 0
    while len(damaged_gates_world) < fake_count and tries < 20000:
        tries += 1
        _, wx2, wz2, nx2, nz2 = random.choice(candidates)
        ok = True
        for (ux, uz) in used:
            if dist2(wx2, wz2, ux, uz) < (18.0 * 18.0):
                ok = False
                break
        if not ok:
            continue

        used.append((wx2, wz2))
        dg = {
            "x": 0.0, "y": 0.0, "z": 0.30, "w": 4.5, "h": 7.6,"jam_phase": random.random() * 6.28,
            "try_open": False, "jam": 0.0, "glow": 0.6,"crack": 0.0,
        }
        damaged_gates_world.append({"wx": wx2, "wz": wz2, "nx": nx2, "nz": nz2, "gate": dg})

def update_gates(dt):
    if good_gate_world is not None:
        g = good_gate_world["gate"]
        g["phase"] += dt * 1.7
        g["glow"] = 0.9 + 0.25 * (0.5 + 0.5 * math.sin(g["phase"]))
        g["rip_target"] = 1.0 if g["open_cmd"] else 0.0
        g["rip"] += (g["rip_target"] - g["rip"]) * min(1.0, dt * 2.6)
        if g["rip"] > 0.95:
            g["opened"] = True

    for gw in damaged_gates_world:
        dg = gw["gate"]
        dg["jam_phase"] += dt * 3.2
        base_glow = 0.55 + 0.20 * (0.5 + 0.5 * math.sin(dg["jam_phase"]))
        dg["glow"] = base_glow

        if dg["try_open"]:
            pulse = 0.5 + 0.5 * math.sin(dg["jam_phase"] * 2.4)
            harsh = 1.0 if (math.sin(dg["jam_phase"] * 7.5) > 0.75) else 0.0
            dg["jam"] = clamp_value(0.35 + 0.65 * pulse * (1.0 - 0.6 * harsh), 0.0, 1.0)
            dg["crack"] = clamp_value(dg["crack"] + dt * (0.25 + 0.45 * harsh), 0.0, 1.0)
        else:
            dg["jam"] *= (1.0 - min(1.0, dt * 6.0))
            dg["crack"] *= (1.0 - min(1.0, dt * 1.5))

ui_message = ""
ui_message_timer = 0.0
def show_message(msg, seconds=2.0):
    global ui_message, ui_message_timer
    ui_message = msg
    ui_message_timer = seconds

def try_open_gate_with_girl():
    if control_idx != 0:
        return
    girl = characters[0]
    if not girl["alive"]:
        return
    if good_gate_world is not None:
        if dist2(girl["x"], girl["z"], good_gate_world["wx"], good_gate_world["wz"]) <= (9.5 * 9.5):
            good_gate_world["gate"]["open_cmd"] = True
            return
    for gw in damaged_gates_world:
        if dist2(girl["x"], girl["z"], gw["wx"], gw["wz"]) <= (8.5 * 8.5):
            gw["gate"]["try_open"] = True
            show_message("This Gate does not work. Try a different Gate.", 2.0)
            return
        
game_state = "play"  
win_phase = 0.0
win_target = None
def start_win_sequence():
    global game_state, win_phase, win_target
    if game_state != "play":
        return
    game_state = "win"
    win_phase = 0.0
    win_target = (good_gate_world["wx"], good_gate_world["wz"]) if good_gate_world else (0.0, 0.0)

def update_win_sequence(dt):
    global win_phase
    if game_state != "win":
        return
    win_phase += dt
    if win_target is None:
        return
    tx, tz = win_target
    for c in characters:
        if not c["alive"]:
            continue
        dx = tx - c["x"]
        dz = tz - c["z"]
        dist = math.sqrt(dx*dx + dz*dz)
        if dist > 0.6:
            step = min(dist, dt * 10.5)
            c["x"] += (dx / dist) * step
            c["z"] += (dz / dist) * step
            c["angle"] = wrap_angle(math.degrees(math.atan2(-(dx/dist), -(dz/dist))))


treasure_boxes = []
pickups = [] 
def random_point_inside_map(margin=4.0):
    x0, x1, z0, z1 = compute_world_bounds()
    for _ in range(6000):
        fx, fz, fw, fd = random.choice(floors)
        x = random.uniform(fx - fw/2 + margin, fx + fw/2 - margin)
        z = random.uniform(fz - fd/2 + margin, fz + fd/2 - margin)

        if x < x0 + margin or x > x1 - margin or z < z0 + margin or z > z1 - margin:
            continue

        bad = False
        for (bx, bz, bw, bd) in walls:
            if circle_aabb_hit(x, z, 2.0, bx, bz, bw, bd):
                bad = True
                break
        if bad:
            continue

        sx, sz = spawn_point()
        if dist2(x, z, sx, sz) < safe_radius_sqr:
            continue

        return x, z
    return 0.0, 0.0

def chest_draw(local_open01):
    block(0.0, 0.45, 0.0, 2.2, 0.9, 1.4, 0.76, 0.50, 0.22)
    block(0.0, 0.55, 0.0, 2.26, 0.12, 1.48, 0.12, 0.12, 0.12)
    block(0.0, 0.30, 0.0, 2.26, 0.12, 1.48, 0.12, 0.12, 0.12)
    block(0.0, 0.52, 0.72, 0.30, 0.30, 0.10, 0.95, 0.82, 0.25)
    glPushMatrix()
    hinge_x, hinge_y, hinge_z = 0.0, 0.86, -0.70
    glTranslatef(hinge_x, hinge_y, hinge_z)
    ang = 95.0 * local_open01
    glRotatef(-ang, 1, 0, 0)  
    glTranslatef(-hinge_x, -hinge_y, -hinge_z)
    block(0.0, 1.05, 0.0, 2.2, 0.75, 1.4, 0.80, 0.55, 0.25)
    block(0.0, 1.08, 0.0, 2.26, 0.10, 1.48, 0.12, 0.12, 0.12)
    glPopMatrix()

def update_treasure(dt):
    for b in treasure_boxes:
        if b["opening"]:
            b["open"] += dt * 1.8
            if b["open"] >= 1.0:
                b["open"] = 1.0
                b["opening"] = False
                b["opened"] = True

def try_open_treasure_box():
    if control_idx != 1 or game_state != "play":
        return
    man = characters[1]
    if not man["alive"]:
        return
    for b in treasure_boxes:
        if dist2(man["x"], man["z"], b["x"], b["z"]) <= (7.5 * 7.5):
            if not b["opened"]:
                b["opening"] = True
                return
            if b["opened"] and (not b["claimed"]):
                b["claimed"] = True
                man["weapon"] = b["content"]
                if man["weapon"] == "flame":
                    man["flame_fuel"] = 10
                else:
                    man["mg_ammo"] = 200
                show_message("Weapon claimed!", 1.5)
                return

def draw_box_faces(w, h, d, col_front, col_top, col_side, col_back=None):
    if col_back is None:
        col_back = col_side
    x = w * 0.5
    y = h * 0.5
    z = d * 0.5
    glBegin(GL_QUADS)
    glColor3f(*col_front)
    glVertex3f(-x, -y,  z); glVertex3f( x, -y,  z); glVertex3f( x,  y,  z); glVertex3f(-x,  y,  z)
    glColor3f(*col_back)
    glVertex3f( x, -y, -z); glVertex3f(-x, -y, -z); glVertex3f(-x,  y, -z); glVertex3f( x,  y, -z)
    glColor3f(*col_top)
    glVertex3f(-x,  y,  z); glVertex3f( x,  y,  z); glVertex3f( x,  y, -z); glVertex3f(-x,  y, -z)
    glColor3f(*(max(c * 0.65, 0.0) for c in col_top))
    glVertex3f(-x, -y, -z); glVertex3f( x, -y, -z); glVertex3f( x, -y,  z); glVertex3f(-x, -y,  z)
    glColor3f(*col_side)
    glVertex3f( x, -y,  z); glVertex3f( x, -y, -z); glVertex3f( x,  y, -z); glVertex3f( x,  y,  z)
    glColor3f(*(min(c * 0.9 + 0.06, 1.0) for c in col_side))
    glVertex3f(-x, -y, -z); glVertex3f(-x, -y,  z); glVertex3f(-x,  y,  z); glVertex3f(-x,  y, -z)
    glEnd()

def draw_medkit_pickup():
    body_front = (0.74, 0.20, 0.20)
    body_top   = (0.88, 0.34, 0.34)
    body_side  = (0.55, 0.12, 0.12)
    rim_front = (0.82, 0.26, 0.26)
    rim_top   = (0.94, 0.42, 0.42)
    rim_side  = (0.60, 0.14, 0.14)
    cross_front = (0.96, 0.93, 0.88)
    cross_top   = (1.00, 0.98, 0.95)
    cross_side  = (0.82, 0.79, 0.75)
    draw_box_faces(1.65, 1.35, 0.42, body_front, body_top, body_side)
    glTranslatef(0.0, 0.0, 0.25)
    draw_box_faces(1.82, 1.50, 0.10, rim_front, rim_top, rim_side)
    glTranslatef(0.0, 0.0, 0.10)
    draw_box_faces(0.30, 0.78, 0.12, cross_front, cross_top, cross_side)
    draw_box_faces(0.78, 0.30, 0.12, cross_front, cross_top, cross_side)

def draw_ammo_pickup():
    def draw_one_bullet():
        tip_front = (1.00, 0.85, 0.20)
        tip_top   = (1.00, 0.92, 0.45)
        tip_side  = (0.85, 0.65, 0.10)
        draw_box_faces(0.28, 0.30, 0.28, tip_front, tip_top, tip_side)
        glTranslatef(0.0, -0.42, 0.0)
        case_front = (0.45, 0.40, 0.35)
        case_top   = (0.55, 0.50, 0.45)
        case_side  = (0.32, 0.28, 0.24)
        draw_box_faces(0.26, 0.60, 0.26, case_front, case_top, case_side)
    spacing = 0.42
    start_x = -0.63
    for i in range(4):
        glPushMatrix()
        glTranslatef(start_x + i * spacing, 0.0, 0.0)
        draw_one_bullet()
        glPopMatrix()

def draw_daggers_pickup_simple():
    glPushMatrix()
    glTranslatef(-0.5, 0.0, 0.0)
    glRotatef(10, 0, 1, 0)
    draw_simple_knife(0.0, 0.2, 0.0, 0.0)
    glPopMatrix()
    glPushMatrix()
    glTranslatef(0.5, 0.0, 0.0)
    glRotatef(-10, 0, 1, 0)
    draw_simple_knife(0.0, 0.2, 0.0, 0.0)
    glPopMatrix()

def draw_pickup_one(p):
    glPushMatrix()
    glTranslatef(p["x"], 0.9, p["z"])
    glRotatef(p["rot"], 0, 1, 0)
    if p["type"] == "health":
        draw_medkit_pickup()
    elif p["type"] == "ammo":
        draw_ammo_pickup()
    else:
        draw_daggers_pickup_simple()
    glPopMatrix()

def spawn_treasure_and_pickups(seed=202):
    random.seed(seed)
    treasure_boxes.clear()
    pickups.clear()
    occupied = []  
    def can_place(x, z, r):
        for (ox, oz, orad) in occupied:
            if dist2(x, z, ox, oz) < ((r + orad) * (r + orad)):
                return False
        return True

    for _ in range(4):
        for __ in range(6000):
            x, z = random_point_inside_map(margin=5.0)
            if can_place(x, z, 7.0):
                occupied.append((x, z, 7.0))
                treasure_boxes.append({
                    "x": x, "z": z,
                    "rot": random.random() * 360.0,
                    "open": 0.0,
                    "opening": False,
                    "opened": False,
                    "claimed": False,
                    "content": "flame" if (random.random() < 0.5) else "mg",
                })
                break

    for t, count, rad in [("health", 2, 5.5), ("ammo", 2, 5.5), ("daggers", 3, 5.5)]:
        for _ in range(count):
            for __ in range(6000):
                x, z = random_point_inside_map(margin=5.0)
                if can_place(x, z, rad):
                    occupied.append((x, z, rad))
                    pickups.append({"type": t, "x": x, "z": z, "rot": random.random() * 360.0, "active": True})
                    break

def update_pickups(dt):
    for p in pickups:
        if p["active"]:
            p["rot"] = (p["rot"] + dt * 25.0) % 360.0

def apply_pickups():
    if game_state != "play":
        return
    for p in pickups:
        if not p["active"]:
            continue

        for i, c in enumerate(characters):
            if not c["alive"]:
                continue
            if dist2(c["x"], c["z"], p["x"], p["z"]) <= (6.0 * 6.0):
                if p["type"] == "health":
                    if c["hp"] >= MAX_HP:
                        continue
                    c["hp"] = MAX_HP
                    if i == 0:
                        c["stam"] = MAX_STAM

                elif p["type"] == "ammo":
                    man = characters[1]
                    if man["pistol_ammo"] >= 35 and man["mg_ammo"] >= 200 and man["flame_fuel"] >= 10:
                        continue
                    man["pistol_ammo"] = 35
                    man["mg_ammo"] = 200
                    man["flame_fuel"] = 10

                else:
                    boy = characters[2]
                    if boy["knives"] >= 15:
                        continue
                    boy["knives"] = 15

                p["active"] = False
                break

def follow_update():
    leader = characters[control_idx]
    if (not leader["alive"]) or leader["caught"]:
        return

    rad = math.radians(leader["angle"])
    fwd_x = -math.sin(rad)
    fwd_z = -math.cos(rad)
    right_x = math.cos(rad)
    right_z = -math.sin(rad)
    follower_indices = [i for i in range(3) if i != control_idx]
    slots = [-1.0, +1.0]

    for slot_sign, idx in zip(slots, follower_indices):
        f = characters[idx]
        if (not f["alive"]) or f["caught"]:
            continue

        target_x = leader["x"] - fwd_x * follow_dist + right_x * (slot_sign * follow_side)
        target_z = leader["z"] - fwd_z * follow_dist + right_z * (slot_sign * follow_side)

        dx = target_x - f["x"]
        dz = target_z - f["z"]
        dist = math.sqrt(dx*dx + dz*dz)

        if dist > 1e-6:
            step = min(dist, follow_speed)
            f["x"] += (dx / dist) * step
            f["z"] += (dz / dist) * step

        f["angle"] = leader["angle"]

def swap_control(new_idx):
    global control_idx
    if new_idx == control_idx:
        return
    a = characters[control_idx]
    b = characters[new_idx]
    a["x"], b["x"] = b["x"], a["x"]
    a["z"], b["z"] = b["z"], a["z"]
    a["angle"], b["angle"] = b["angle"], a["angle"]
    control_idx = new_idx

def clamp(v, lo, hi):
    x0, x1, z0, z1 = compute_world_bounds()
    if abs(lo + 10.5) < 1e-6 and abs(hi - 10.5) < 1e-6:
        lo = x0 + 2.0
        hi = x1 - 2.0
    return clamp_value(v, lo, hi)


def reset_game():
    global team_revive_tokens, game_state, win_phase, win_target
    sx, sz = spawn_point()
    offsets = [(0.0, 0.0), (3.0, 1.4), (-3.0, 1.4)]
    for i, c in enumerate(characters):
        c["x"] = sx + offsets[i][0]
        c["z"] = sz + offsets[i][1]
        c["angle"] = 0.0
        c["caught"] = False
        c["trap_i"] = -1
        c["caught_time"] = 0.0
        c["walk_t"] = 0.0
        c["hp"] = MAX_HP
        c["alive"] = True

    characters[0]["stam"] = MAX_STAM
    characters[1]["weapon"] = "pistol"
    characters[1]["pistol_ammo"] = 35
    characters[1]["mg_ammo"] = 200
    characters[1]["flame_fuel"] = 10
    characters[2]["knives"] = 15

    for c in characters:
        c["deaths"] = 0

    for t in traps:
        t["extend"] = 0.0
        t["active"] = False
        t["cooldown"] = 0.0
        t["holding_idx"] = -1
        t["dead"] = False

    bullets.clear()
    knife_projectiles.clear()
    flames.clear()
    team_revive_tokens = MAX_REVIVE_TOKENS
    seed_fixed_demogorgons(total=12, seed=99)

    if good_gate_world is not None:
        g = good_gate_world["gate"]
        g["open_cmd"] = False
        g["opened"] = False
        g["rip"] = 0.0

    show_message("", 0.0)
    game_state = "play"
    win_phase = 0.0
    win_target = None

def draw_floor_big():
    x0, x1, z0, z1 = compute_world_bounds()
    glColor3f(*floor_col)
    glBegin(GL_QUADS)
    glVertex3f(x0, 0.0, z0)
    glVertex3f(x1, 0.0, z0)
    glVertex3f(x1, 0.0, z1)
    glVertex3f(x0, 0.0, z1)
    glEnd()

def draw_wall_one(i, cx, cz, w, d):
    col = wall_col_a if (i % 2 == 0) else wall_col_b
    block(cx, wall_h*0.5, cz, w, wall_h, d, *col)

def draw_text(x, y, s):
    glRasterPos2f(x, y)
    for ch in s:
        glutBitmapCharacter(GLUT_BITMAP_8_BY_13, ord(ch))

def draw_bar(x, y, w, h, ratio, fill_rgb):
    ratio = clamp_value(ratio, 0.0, 1.0)
    glColor3f(1.0, 1.0, 1.0)
    glBegin(GL_LINE_STRIP)  
    glVertex2f(x, y)
    glVertex2f(x+w, y)
    glVertex2f(x+w, y+h)
    glVertex2f(x, y+h)
    glVertex2f(x, y)
    glEnd()
    glColor3f(*fill_rgb)
    glBegin(GL_QUADS)
    glVertex2f(x, y); glVertex2f(x + w*ratio, y); glVertex2f(x + w*ratio, y+h); glVertex2f(x, y+h)
    glEnd()

def draw_hud():
    glMatrixMode(GL_PROJECTION)
    glPushMatrix()
    glLoadIdentity()
    gluOrtho2D(0, WIDTH, 0, HEIGHT)
    glMatrixMode(GL_MODELVIEW)
    glPushMatrix()
    glLoadIdentity()
    glColor3f(1, 1, 1)
    draw_text(12, HEIGHT - 22, "1/2/3 switch | W/S move A/D rotate | Arrow keys camera | Z/X zoom | R reset | C cheat")
    draw_text(12, HEIGHT - 40, "F: rescue/revive | Girl: E telekinesis | Boy: E recharge girl | Boy: LEFT CLICK throw knife")
    draw_text(12, HEIGHT - 58, "Man: E pistol shoot | Q open treasure | Flame: LEFT CLICK | Machine gun: RIGHT CLICK")
    draw_text(12, HEIGHT - 76, f"Team Revives Left: {team_revive_tokens} | Cheat: {'ON' if cheat_mode else 'OFF'}")

    y0 = HEIGHT - 115
    for i, c in enumerate(characters):
        glColor3f(1, 1, 1)
        draw_text(12, y0 - i*22, f"{i+1}:{c['name']} HP")
        draw_bar(90, y0 - i*22 - 10, 140, 10, c["hp"] / MAX_HP, (0.2, 0.9, 0.2))
        glColor3f(1, 1, 1)
        draw_text(240, y0 - i*22, f"Deaths: {c['deaths']}")

    glColor3f(1, 1, 1)
    draw_text(12, y0 - 3*22 - 10, "Girl STAM")
    draw_bar(90, y0 - 3*22 - 20, 140, 10, characters[0]["stam"] / MAX_STAM, (0.25, 0.55, 1.0))
    man = characters[1]
    glColor3f(1, 1, 1)
    draw_text(12, y0 - 3*22 - 45, f"Man Weapon: {man['weapon']}")
    draw_text(12, y0 - 3*22 - 62, f"Pistol Ammo: {man['pistol_ammo']} | MG Ammo: {man['mg_ammo']} | Flame Fuel: {man['flame_fuel']}")
    draw_text(12, y0 - 3*22 - 82, f"Boy Knives: {characters[2]['knives']}")

    if ui_message_timer > 0.0 and ui_message:
        glColor3f(1, 1, 1)
        draw_text(12, 20, ui_message)

    if game_state == "win":
        glColor3f(1, 1, 1)
        draw_text(WIDTH//2 - 55, HEIGHT//2, "You Survived")
        draw_text(WIDTH//2 - 75, 40, "Press R to restart")
    elif game_state == "over":
        glColor3f(1, 1, 1)
        draw_text(WIDTH//2 - 45, HEIGHT//2, "Game Over!")
        draw_text(WIDTH//2 - 75, 40, "Press R to restart")

    glPopMatrix()
    glMatrixMode(GL_PROJECTION)
    glPopMatrix()
    glMatrixMode(GL_MODELVIEW)

def setup_camera():
    global cam_pos
    leader = characters[control_idx]
    yaw = math.radians(cam_yaw)
    pitch = math.radians(cam_pitch)
    cx = leader["x"] + cam_radius * math.cos(pitch) * math.sin(yaw)
    cz = leader["z"] + cam_radius * math.cos(pitch) * math.cos(yaw)
    cy = cam_radius * math.sin(pitch) + 16.0
    cam_pos = (cx, cy, cz)
    gluLookAt(cx, cy, cz, leader["x"], 3.0, leader["z"], 0, 1, 0)

def painter_key_xz(x, z):
    cx, cy, cz = cam_pos
    return -dist2_3d(cx, cy, cz, x, 0.0, z)

def painter_key_xyz(x, y, z):
    cx, cy, cz = cam_pos
    return -dist2_3d(cx, cy, cz, x, y, z)

def display():
    glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)
    glLoadIdentity()
    setup_camera()
    draw_floor_big()
    queue = []
    tnow = time.time()

    def q_add(key, fn, *args):
        queue.append((key, fn, args))

    for i, (cx, cz, w, d) in enumerate(walls):
        q_add(painter_key_xz(cx, cz), draw_wall_one, i, cx, cz, w, d)

    if good_gate_world is not None:
        q_add(painter_key_xz(good_gate_world["wx"], good_gate_world["wz"]),
              draw_gate_world, good_gate_world, "good")

    for gw in damaged_gates_world:
        q_add(painter_key_xz(gw["wx"], gw["wz"]),
              draw_gate_world, gw, "damaged")

    for t in traps:
        if t["dead"]:
            continue
        q_add(painter_key_xz(t["ax"], t["az"]), draw_trap, t, tnow)

    for b in treasure_boxes:
        def _draw_box(bb=b):
            glPushMatrix()
            glTranslatef(bb["x"], 0.0, bb["z"])
            glRotatef(bb["rot"], 0, 1, 0)
            chest_draw(bb["open"])
            glPopMatrix()
        q_add(painter_key_xz(b["x"], b["z"]), _draw_box)

    for p in pickups:
        if not p["active"]:
            continue
        q_add(painter_key_xz(p["x"], p["z"]), draw_pickup_one, p)

    for d in demogorgons:
        if d["dead"]:
            continue
        q_add(painter_key_xz(d["x"], d["z"]), draw_demogorgon_world, d)

    for idx, c in enumerate(characters):
        q_add(painter_key_xz(c["x"], c["z"]), draw_character, idx)

    for b in bullets:
        def _draw_bullet(bb=b):
            glPushMatrix()
            glTranslatef(bb["x"], bb["y"], bb["z"])
            if bb["type"] == "pistol":
                glColor3f(1.0, 0.25, 0.25)
            else:
                glColor3f(0.95, 0.95, 0.95)
            glutSolidCube(bullet_size)
            glPopMatrix()
        q_add(painter_key_xyz(b["x"], b["y"], b["z"]), _draw_bullet)

    for k in knife_projectiles:
        def _draw_knife(kk=k):
            yaw = math.degrees(math.atan2(-kk["vx"], -kk["vz"]))
            draw_simple_knife(kk["x"], kk["y"], kk["z"], yaw)
        q_add(painter_key_xyz(k["x"], k["y"], k["z"]), _draw_knife)

    for f in flames:
        def _draw_flame(ff=f):
            t = ff["life"]
            glPushMatrix()
            glTranslatef(ff["x"], 1.6, ff["z"])
            glRotatef(ff["yaw"], 0, 1, 0)
            glColor3f(1.0, 0.55, 0.12)
            glBegin(GL_QUADS)
            w = 2.0 + (0.25 - t) * 12.0
            h = 1.2 + (0.25 - t) * 4.0
            z0 = -2.0
            z1 = -2.0 - w
            glVertex3f(-0.6, 0.0, z0)
            glVertex3f( 0.6, 0.0, z0)
            glVertex3f( 0.6, h,  z1)
            glVertex3f(-0.6, h,  z1)
            glEnd()
            glPopMatrix()
        q_add(painter_key_xz(f["x"], f["z"]), _draw_flame)

    queue.sort(key=lambda it: it[0]) 
    for _, fn, args in queue:
        fn(*args)

    draw_tk_flash()
    draw_hud()
    glutSwapBuffers()

def reshape(w, h):
    global WIDTH, HEIGHT
    WIDTH, HEIGHT = w, h
    glViewport(0, 0, w, h)
    glMatrixMode(GL_PROJECTION)
    glLoadIdentity()
    gluPerspective(60, w / h if h else 1, 0.1, 2500)
    glMatrixMode(GL_MODELVIEW)

def keyboard(key, x, y):
    global cam_radius, rotate_speed, move_speed
    global game_state, cheat_mode
    k = key.decode().lower()

    if k == 'r':
        reset_game()
        glutPostRedisplay()
        return

    if k == 'c':
        cheat_mode = not cheat_mode
        show_message("Cheat mode ON" if cheat_mode else "Cheat mode OFF", 1.5)
        glutPostRedisplay()
        return

    if game_state != "play":
        return

    if k == 'f':
        rescue_or_revive_nearby(control_idx)
        glutPostRedisplay()
        return

    if k == 'e':
        if control_idx == 0:
            telekinesis_blast()
        elif control_idx == 1:
            if characters[1]["weapon"] == "pistol":
                spawn_pistol_bullet()
        elif control_idx == 2:
            boy_recharge_girl()
        glutPostRedisplay()
        return

    if k == 'q':
        try_open_treasure_box()
        glutPostRedisplay()
        return

    if k == '1':
        swap_control(0); glutPostRedisplay(); return
    if k == '2':
        swap_control(1); glutPostRedisplay(); return
    if k == '3':
        swap_control(2); glutPostRedisplay(); return

    if k == 'z':
        cam_radius = max(12.0, cam_radius - 2.0)
        glutPostRedisplay()
        return
    if k == 'x':
        cam_radius = min(200.0, cam_radius + 2.0)
        glutPostRedisplay()
        return

    leader = characters[control_idx]
    if (not leader["alive"]) or leader["caught"]:
        rotate_speed = 0.0
        move_speed = 0.0
    else:
        rotate_speed = rotate_speed_base
        move_speed = 0.28

    eff_move = move_speed * (2.0 if cheat_mode else 1.0)

    if k == 'a':
        leader["angle"] = wrap_angle(leader["angle"] + rotate_speed)
    elif k == 'd':
        leader["angle"] = wrap_angle(leader["angle"] - rotate_speed)
    elif k == 'w' or k == 's':
        rad = math.radians(leader["angle"])
        fwd_x = -math.sin(rad)
        fwd_z = -math.cos(rad)
        if k == 'w':
            leader["x"] += fwd_x * eff_move
            leader["z"] += fwd_z * eff_move
        else:
            leader["x"] -= fwd_x * eff_move
            leader["z"] -= fwd_z * eff_move
        leader["walk_t"] += 0.18

    leader["x"] = clamp(leader["x"], -10.5, 10.5)
    leader["z"] = clamp(leader["z"], -10.5, 10.5)
    glutPostRedisplay()

def keyboardSpecial(key, x, y):
    global cam_yaw, cam_pitch
    if key == GLUT_KEY_LEFT:
        cam_yaw -= 5
    elif key == GLUT_KEY_RIGHT:
        cam_yaw += 5
    elif key == GLUT_KEY_UP:
        cam_pitch = min(65.0, cam_pitch + 4.0)
    elif key == GLUT_KEY_DOWN:
        cam_pitch = max(-10.0, cam_pitch - 4.0)
    glutPostRedisplay()

def mouse(button, state, x, y):
    if state != GLUT_DOWN:
        return
    if game_state != "play":
        return

    if button == GLUT_LEFT_BUTTON:
        if control_idx == 2:
            spawn_knife()
        elif control_idx == 1:
            if characters[1]["weapon"] == "flame":
                use_flamethrower()
        return

    if button == GLUT_RIGHT_BUTTON:
        if control_idx == 0:
            try_open_gate_with_girl()
        elif control_idx == 1:
            if characters[1]["weapon"] == "mg":
                spawn_mg_burst()
        return

def idle():
    global prev_time, tk_cd, tk_flash_t, ui_message_timer, ui_message
    global cheat_mode

    now = time.time()
    if prev_time is None:
        prev_time = now
        glutPostRedisplay()
        return

    dt = now - prev_time
    prev_time = now
    if dt > 0.05:
        dt = 0.05

    if ui_message_timer > 0.0:
        ui_message_timer -= dt
        if ui_message_timer <= 0.0:
            ui_message_timer = 0.0
            ui_message = ""

    if tk_cd > 0.0:
        tk_cd -= dt
        if tk_cd < 0.0:
            tk_cd = 0.0
    if tk_flash_t > 0.0:
        tk_flash_t -= dt
        if tk_flash_t < 0.0:
            tk_flash_t = 0.0

    if cheat_mode:
        for c in characters:
            c["hp"] = MAX_HP
            c["alive"] = True
        characters[0]["stam"] = MAX_STAM
        characters[1]["pistol_ammo"] = 35
        characters[1]["mg_ammo"] = 200
        characters[1]["flame_fuel"] = 10
        characters[2]["knives"] = 15

    if game_state == "win":
        update_win_sequence(dt)
        glutPostRedisplay()
        return

    follow_update()

    for c in characters:
        if (not c["alive"]) or c["caught"]:
            continue
        c["walk_t"] *= (1.0 - min(1.0, dt * 4.5))

    for c in characters:
        if c["alive"]:
            resolve_collision_for_char(c)

    update_traps(dt)
    check_grab()
    update_bullets(dt, now)
    update_knives(dt, now)
    update_flames(dt)
    update_treasure(dt)
    update_pickups(dt)
    apply_pickups()
    update_demogorgons(dt, now)
    update_gates(dt)

    if game_state == "play" and good_gate_world is not None:
        g = good_gate_world["gate"]
        if g["opened"] and characters[0]["alive"]:
            if dist2(characters[0]["x"], characters[0]["z"], good_gate_world["wx"], good_gate_world["wz"]) <= (7.0 * 7.0):
                start_win_sequence()

    if game_state == "play":
        check_game_over_conditions()

    glutPostRedisplay()

def init():
    glClearColor(*bg, 1.0)
    build_house()
    choose_spawn_room(seed=101)
    seed_corridor_traps(count=22, seed=21)
    pick_gate_spots(fake_count=8, seed=33)
    seed_fixed_demogorgons(total=12, seed=99)
    spawn_treasure_and_pickups(seed=202)
    reset_game()

def main():
    glutInit()
    glutInitDisplayMode(GLUT_DOUBLE | GLUT_RGB | GLUT_DEPTH)
    glutInitWindowSize(WIDTH, HEIGHT)
    glutInitWindowPosition(80, 40)
    glutCreateWindow(b"Upside down")
    init()
    glutDisplayFunc(display)
    glutReshapeFunc(reshape)
    glutKeyboardFunc(keyboard)
    glutSpecialFunc(keyboardSpecial)
    glutMouseFunc(mouse)
    glutIdleFunc(idle)
    glutMainLoop()

if __name__ == "__main__":
    main()


