from ursina import *
from ursina.shaders import basic_lighting_shader
from math import sqrt, radians, degrees, atan, atan2,sin,cos,pi,hypot
import json
from panda3d.core import MaterialAttrib, TransparencyAttrib

app = Ursina(icon="icon.ico",vsync=True)
window.title = 'Car Simulator'
window.borderless = False
window.exit_button.visible = False
window.entity_counter.enabled = False
window.collider_counter.enabled = False
window.cog_button.enabled = False

dots=[tuple(p) for p in json.load(open("track.json"))]
road_width = 14
# Земля
Entity(model='plane', scale=4000, texture='grass',texture_scale=(4000,4000), color=color.hex("#04da04"), y=-0.1)
asphalt_texture = load_texture('textures/asphalt.jpg', filtering='mipmap')
finish_texture=load_texture('textures/finish.png')
(fx, fz), (fx1, fz1) = dots[0], dots[1]
finish=Entity(model='quad',texture=finish_texture,position=(fx, 0.02, fz),rotation=(90, degrees(atan2(fx1 - fx, fz1 - fz)), 0),scale=(road_width, 4),)   #повернута вздовж дороги
# Машина
car = Entity()
body = Entity(parent=car, model='models/porsche_911_gt3/scene.gltf', rotation_y=180)
body.shader=basic_lighting_shader
#Освітлення
sun = DirectionalLight()
sun.look_at(Vec3(1, -1, -1))
AmbientLight(color=color.rgba(120, 120, 120, 0.5))
KEEP = {'INT_Metal_Rollbar.001'}
interior = []
for gnp in body.model.find_all_matches('**/+GeomNode'):
    gn = gnp.node()
    if gn.get_num_geoms() == 0:
        continue
    attrib = gn.get_geom_state(0).get_attrib(MaterialAttrib)
    if attrib is None or attrib.get_material() is None:
        continue
    m = attrib.get_material()
    name = m.get_name()
    if name.startswith('INT_') and name not in KEEP:
        interior.append(gnp)
    col = m.get_base_color()
    gamma = 1 / 2.2
    gnp.set_color_scale(col[0]**gamma, col[1]**gamma, col[2]**gamma, col[3])
    if col[3] < 1:
        gnp.set_transparency(TransparencyAttrib.M_alpha)
#Колеса
corners = {}
for p in body.model.find_all_matches('**'):
    if not any(k in p.name for k in ('Tyre', 'rim', 'Hub', 'DISC', 'Caliper')):
        continue
    b = p.get_tight_bounds(car)
    if b is None:
        continue
    c = (b[0] + b[1]) / 2
    key = (1 if c.x > 0 else -1, 1 if c.z > 0 else -1)
    d = corners.setdefault(key, {'centers': [], 'spin': [], 'caliper': []})
    if 'Caliper' in p.name:
        d['caliper'].append(p)
    else:
        d['spin'].append(p)
        if 'Tyre' in p.name:
            d['centers'].append(c)
wheels = {}
for key, d in corners.items():
    if not d['centers']:
        continue
    center = Vec3(0, 0, 0)
    for c in d['centers']:
        center += c
    center = center / len(d['centers'])
    steer_pivot = Entity(parent=car, position=center, shader=basic_lighting_shader)
    spin = Entity(parent=steer_pivot, shader=basic_lighting_shader)
    for p in d['spin']:
        p.wrt_reparent_to(spin)
    for p in d['caliper']:
        p.wrt_reparent_to(steer_pivot)
    wheels[key] = (steer_pivot, spin)
for p in interior:
    p.hide()
STEER_DEADZONE = 0.1
TRIGGER_DEADZONE = 0.02
def apply_deadzone(v, dz):
    if abs(v) <= dz:
        return 0
    sign = 1 if v > 0 else -1
    return sign * (abs(v) - dz) / (1 - dz)
STEER_RATE = 2.5
RETURN_RATE = 5#повернення до центру
kb_steer_pos = 0
def smooth_steer(target, dt):
    global kb_steer_pos
    returning = kb_steer_pos != 0 and target*kb_steer_pos <= 0
    max_change = (RETURN_RATE if returning else STEER_RATE) * dt
    kb_steer_pos += clamp(target - kb_steer_pos, -max_change, max_change)
    return kb_steer_pos
def analyze_input():
    # клавіатура
    kb_steer = smooth_steer(held_keys['d'] - held_keys['a'], time.dt)
    kb_throttle = held_keys['w']
    kb_brake = held_keys['s']
    #контроллер
    pad_steer = apply_deadzone(held_keys['gamepad left stick x'], STEER_DEADZONE)
    pad_steer = (1 if pad_steer > 0 else -1) * abs(pad_steer) ** 1.5
    pad_throttle = apply_deadzone(held_keys['gamepad right trigger'], TRIGGER_DEADZONE)
    pad_brake = apply_deadzone(held_keys['gamepad left trigger'], TRIGGER_DEADZONE)
    steer = kb_steer if abs(kb_steer) > abs(pad_steer) else pad_steer
    throttle = max(kb_throttle, pad_throttle)
    brake = max(kb_brake, pad_brake)
    return steer, throttle, brake
# траса
n=len(dots)
vert,uvs,triangles=[],[],[]
dist=0
title=5
start = n - 15 
(x0, z0), (x1, z1) = dots[start], dots[start + 1]
car.position = (x0, 0, z0)
car.rotation_y = degrees(atan2(x1 - x0, z1 - z0))
for i in range(n+1):
    x,z=dots[i%n]
    px,pz=dots[(i-1)%n]
    nx,nz=dots[(i+1)%n]
    dx, dz = nx - px, nz - pz
    l = sqrt(dx * dx + dz * dz)
    dx, dz = dx / l, dz / l
    ox,oz=dz*road_width/2, -dx*road_width/2
    vert.append((x+ox, 0, z+oz))
    vert.append((x-ox, 0, z-oz))
    uvs.append((0,dist/title))
    uvs.append((1,dist/title))
    dist += sqrt((nx - x) ** 2 + (nz - z) ** 2)
for i in range(n):
    a, b = 2 * i, 2 * i + 1
    c, d = 2 * i + 2, 2 * i + 3
    triangles.append((a, b, d))
    triangles.append((a, d, c))
road = Entity(model=Mesh(vertices=vert, triangles=triangles, uvs=uvs, mode='triangle'), texture=asphalt_texture, double_sided=True)
#Відбійники вздовж країв траси
BARRIER_OFFSET = road_width/2 + 10
BARRIER_NATIVE_LENGTH=1.4396947622299194*2#довжина моделі відбійника
BARRIER_SCALE = 1.5
CHUNK_SIZE = 40
def offset_line(side):#Точки лінії, зміщеної від осі траси вбік
    points = []
    for i in range(n):
        x, z = dots[i]
        px, pz = dots[i-1]
        qx, qz = dots[(i+1) % n]
        dx, dz = qx - px, qz - pz
        length = hypot(dx, dz)
        shift = BARRIER_OFFSET * side / length
        points.append((x + dz*shift, z - dx*shift))
    return points
def resample(points, target):#Ділить замкнену лінію на рівні відрізки
    closed = points + [points[0]]
    lengths = [hypot(closed[i+1][0] - closed[i][0], closed[i+1][1] - closed[i][1])
               for i in range(len(points))]
    total = sum(lengths)
    count = round(total / target)
    step = total / count
    result = []
    i=0
    passed=0
    for k in range(count):
        d = k * step
        while passed + lengths[i] < d:
            passed += lengths[i]
            i += 1
        part = (d - passed) / lengths[i]
        (ax, az), (bx, bz) = closed[i], closed[i+1]
        result.append((ax + (bx - ax)*part, az + (bz - az)*part))
    return result
def build_barriers():
    stamp = Entity(model='models/barrier/scene.gltf')
    for side in (-1, 1):
        points = resample(offset_line(side), BARRIER_NATIVE_LENGTH * BARRIER_SCALE)
        for first in range(0, len(points), CHUNK_SIZE):
            chunk = Entity(shader=basic_lighting_shader)
            for j in range(first, min(first + CHUNK_SIZE, len(points))):
                ax, az = points[j]
                bx, bz = points[(j+1) % len(points)]
                length = hypot(bx - ax, bz - az)
                if length < 0.1:
                    continue
                stamp.position = ((ax + bx)/2, 0, (az + bz)/2)
                stamp.rotation_y = degrees(atan2(bx - ax, bz - az)) + 90
                stamp.scale = (length / BARRIER_NATIVE_LENGTH, BARRIER_SCALE, BARRIER_SCALE)
                copy = stamp.model.copyTo(chunk)
                copy.setTransform(stamp.model.getTransform(chunk))
            chunk.clearModelNodes()#прибирає службові вузли, що заважають склеюванню
            chunk.flattenStrong()#склеює геометрію блоку
    destroy(stamp)
build_barriers()
#Камера
CAM_POS = Vec3(0, 2.7, -7.5)
CAM_ROT = Vec3(14, 0, 0)
camera.position = CAM_POS
camera.rotation = CAM_ROT
trauma = 0
camera_shake_time = 0
road_roughness = 0
SHAKE_DECAY = 1.5#за скільки спадає удар
SHAKE_POS = 0#макс зсув камери, м
SHAKE_ROT = 0#макс нахил, градуси
IMPACT_SPEED_MAX = 20
camera.parent = car
#camera.position = (7, 1.5, 0)
#camera.rotation = (0, -90, 0)
#camera.fov=70
#editor_camera = EditorCamera()
#camera.parent = None
#camera.position = (0, 350, 0)
#camera.rotation = (90, 0, 0)
speed = 0
CARS = {
    'porsche': {
        'wheelbase': 2.508, 'front': 0.42, 'brake_front': 0.60,
        'mass': 1265, 'height': 0.50, 'wheel_radius': 0.330,
        'downforce': 0.000145, 'drag': 0.00038, 'aero_front': 0.42,
        'vmax': 82.0, 'idle': 1800, 'redline': 9250,
        'torque': [(1800, 410), (3500, 490), (6000, 535), (7500, 515), (9250, 440)],
        'gears': [3.15, 2.25, 1.75, 1.40, 1.15, 0.96],
        'final_drive': 3.85, 'max_steer': 28, 'grip': 1.40,
        'moment': 2100, 'rear_grip': 1.36,
    },
    'ferrari': {
        'wheelbase': 2.660, 'front': 0.47, 'brake_front': 0.62,
        'mass': 1250, 'height': 0.52, 'wheel_radius': 0.330,
        'downforce': 0.000150, 'drag': 0.00039, 'aero_front': 0.44,
        'vmax': 83.0, 'idle': 1800, 'redline': 8000,
        'torque': [(1800, 460), (3500, 680), (5500, 700), (7000, 620), (8000, 520)],
        'gears': [3.20, 2.27, 1.71, 1.34, 1.09, 0.91],
        'final_drive': 3.55, 'max_steer': 30, 'grip': 1.38,
        'moment': 2200, 'rear_grip': 1.34,
    },
    'bmw': {
        'wheelbase': 2.917, 'front': 0.49, 'brake_front': 0.64,
        'mass': 1280, 'height': 0.54, 'wheel_radius': 0.330,
        'downforce': 0.000155, 'drag': 0.00040, 'aero_front': 0.46,
        'vmax': 80.0, 'idle': 1200, 'redline': 7300,
        'torque': [(1200, 320), (3000, 630), (5000, 650), (6200, 610), (7300, 510)],
        'gears': [2.70, 2.10, 1.70, 1.40, 1.18, 0.98],
        'final_drive': 3.15, 'max_steer': 30, 'grip': 1.36,
        'moment': 2300, 'rear_grip': 1.32,
    },
    'aston_martin': {
        'wheelbase': 2.705, 'front': 0.47, 'brake_front': 0.62,
        'mass': 1270, 'height': 0.51, 'wheel_radius': 0.330,
        'downforce': 0.000150, 'drag': 0.00039, 'aero_front': 0.44,
        'vmax': 82.0, 'idle': 1800, 'redline': 7200,
        'torque': [(1800, 470), (3000, 690), (5000, 700), (6200, 650), (7200, 560)],
        'gears': [2.60, 1.91, 1.46, 1.19, 1.00, 0.86],
        'final_drive': 3.45, 'max_steer': 30, 'grip': 1.38,
        'moment': 2200, 'rear_grip': 1.34,
    },
    'audi': {
        'wheelbase': 2.690, 'front': 0.47, 'brake_front': 0.62,
        'mass': 1260, 'height': 0.51, 'wheel_radius': 0.330,
        'downforce': 0.000150, 'drag': 0.00039, 'aero_front': 0.43,
        'vmax': 82.0, 'idle': 1800, 'redline': 8500,
        'torque': [(1800, 410), (3500, 520), (5500, 550), (6800, 560), (8500, 450)],
        'gears': [3.00, 2.18, 1.71, 1.35, 1.11, 0.94],
        'final_drive': 3.70, 'max_steer': 30, 'grip': 1.38,
        'moment': 2200, 'rear_grip': 1.35,
    },
    'lamborghini': {
        'wheelbase': 2.620, 'front': 0.46, 'brake_front': 0.62,
        'mass': 1260, 'height': 0.51, 'wheel_radius': 0.330,
        'downforce': 0.000150, 'drag': 0.00039, 'aero_front': 0.43,
        'vmax': 82.0, 'idle': 1800, 'redline': 8500,
        'torque': [(1800, 410), (3500, 520), (5500, 550), (6800, 560), (8500, 450)],
        'gears': [3.00, 2.12, 1.60, 1.28, 1.06, 0.89],
        'final_drive': 3.90, 'max_steer': 30, 'grip': 1.38,
        'moment': 2200, 'rear_grip': 1.34,
    },
    'mclaren': {
        'wheelbase': 2.700, 'front': 0.48, 'brake_front': 0.62,
        'mass': 1280, 'height': 0.52, 'wheel_radius': 0.330,
        'downforce': 0.000152, 'drag': 0.00039, 'aero_front': 0.44,
        'vmax': 83.0, 'idle': 1600, 'redline': 7800,
        'torque': [(1600, 480), (3500, 690), (5500, 700), (6600, 640), (7800, 540)],
        'gears': [2.80, 2.10, 1.66, 1.34, 1.12, 0.94],
        'final_drive': 3.35, 'max_steer': 30, 'grip': 1.37,
        'moment': 2250, 'rear_grip': 1.33,
    },
    'mercedes': {
        'wheelbase': 2.630, 'front': 0.47, 'brake_front': 0.62,
        'mass': 1285, 'height': 0.53, 'wheel_radius': 0.330,
        'downforce': 0.000150, 'drag': 0.00039, 'aero_front': 0.44,
        'vmax': 82.0, 'idle': 1500, 'redline': 7200,
        'torque': [(1500, 450), (3000, 630), (5000, 650), (6200, 620), (7200, 530)],
        'gears': [2.80, 2.09, 1.64, 1.33, 1.11, 0.94],
        'final_drive': 3.15, 'max_steer': 30, 'grip': 1.37,
        'moment': 2250, 'rear_grip': 1.33,
    },
    'ford': {
        'wheelbase': 2.717, 'front': 0.48, 'brake_front': 0.63,
        'mass': 1330, 'height': 0.53, 'wheel_radius': 0.330,
        'downforce': 0.000152, 'drag': 0.00040, 'aero_front': 0.45,
        'vmax': 80.0, 'idle': 1200, 'redline': 8000,
        'torque': [(1200, 380), (3200, 580), (5200, 630), (6500, 610), (8000, 510)],
        'gears': [2.85, 2.12, 1.68, 1.36, 1.12, 0.94],
        'final_drive': 3.55, 'max_steer': 30, 'grip': 1.36,
        'moment': 2300, 'rear_grip': 1.32,
    },
    'corvette': {
        'wheelbase': 2.710, 'front': 0.48, 'brake_front': 0.63,
        'mass': 1330, 'height': 0.54, 'wheel_radius': 0.330,
        'downforce': 0.000152, 'drag': 0.00040, 'aero_front': 0.45,
        'vmax': 80.0, 'idle': 1800, 'redline': 8200,
        'torque': [(1800, 410), (3500, 570), (5500, 620), (6800, 610), (8200, 510)],
        'gears': [2.80, 2.10, 1.67, 1.36, 1.13, 0.95],
        'final_drive': 3.60, 'max_steer': 30, 'grip': 1.36,
        'moment': 2300, 'rear_grip': 1.32,
    },
}

CAR = CARS['porsche']# вибір машини в майбутньому
SETUP = {'brake_front': None, 'wing':7}# крило від 1 до 9
BRAKE_FRONT = SETUP['brake_front'] or CAR['brake_front']
wing = SETUP['wing']-5
DOWNFORCE = CAR['downforce'] * (1 + 0.05*wing)
DRAG = CAR['drag'] * (1 + 0.03*wing)
AERO_FRONT = CAR['aero_front'] - 0.01*wing
MAX_STEER = CAR['max_steer']
GRIP_DRY_TARMAC=CAR['grip']
GRIP_DRY_GRASS=0.4
ROLL_TARMAC=0.5
ROLL_GRASS = 1.5
GRASS_DRAG = 0.13
VMAX = CAR['vmax']
TC_LIMIT= 0.7
ABS_LIMIT = 0.90
MASS=CAR['mass']
IN_MOMENT=CAR['moment']
L= CAR['wheelbase']
A=L*(1-CAR['front'])
B=L*CAR['front']
ALPHA0=0.085
REAR_GRIP=CAR['rear_grip']
V_FADE=3
LSF=6
DRIVE_REAR =1
H = CAR['height'] #висота центру мас
TAU = 0.15#інерція підвіски(с)
C=1.4
R_WHEEL=CAR['wheel_radius']
F_DRIVE = CAR['final_drive']
GEARS=CAR['gears']
REVERSE=3.2#передавальне число задньої
IDLE = CAR['idle']
REDLINE=CAR['redline']
TORQUE =CAR['torque']
EFF = 0.9 #ККД трансмісії
ENG_BRAKE=90
OVERREV_K=20
REST = 0.2#скільки швидкості відбивається від стіни
WALL_F = 0.3#скільки швидкості стіна гасить тертям
PUSH = 0.15
WALL_LIMIT=BARRIER_OFFSET-0.3
gear = 0
ax_f = 0
r=0
def locate(x, z, c=None):
    min_dist=1e9
    best_i=0
    best_t=0
    if c is None:
        partsnow = range(n)
    else:
        count = min(n, 30)
        first_offset = -(count // 2)
        partsnow = (
            (c + offset) % n
            for offset in range(first_offset, first_offset + count)
        )
    for i in partsnow:
        ax,az=dots[i]
        bx,bz=dots[(i+1)%n]
        abx,abz=bx-ax,bz-az
        apx,apz=x-ax,z-az
        t=(apx*abx+apz*abz)/(abx**2+abz**2)
        t=clamp(t,0,1)
        cx,cz=ax+t*abx,az+t*abz
        d=sqrt((x-cx)**2+(z-cz)**2)
        if d<min_dist:
            min_dist=d
            best_i=i
            best_t=t
    return min_dist, best_i, best_t
def surface(road_dist):
    if road_dist < road_width / 2:
        return GRIP_DRY_TARMAC, ROLL_TARMAC
    return GRIP_DRY_GRASS, ROLL_GRASS
def input(key):
    global gear
    if key in ("e", "gamepad a"):
        delta = 1
    elif key in ("q", "gamepad b"):
        delta = -1
    else:
        return
    new = clamp(gear + delta, -1, len(GEARS) - 1)
    if new == gear:
        return
    if delta<0 and new >= 0 and wheel_rpm(speed, new) > REDLINE:
        return
    if -1 in (gear, new) and abs(speed) >= 5:
        return
    gear = new
def engine_torque(rpm):
    if rpm >= REDLINE:
        return 0
    for i in range(len(TORQUE) - 1):
        x0, y0 = TORQUE[i]
        x1, y1 = TORQUE[i + 1]
        if x0 <= rpm <= x1:
            t = (rpm - x0) / (x1 - x0)
            return lerp(y0, y1,t)
    return TORQUE[0][1]
def gear_ratio(g):
    return REVERSE if g == -1 else GEARS[g]
def wheel_rpm(spd, g):
    return abs(spd) / R_WHEEL * gear_ratio(g) * F_DRIVE * 60 / (2*pi)
speedometer = Text(text="0 km/h", position=window.bottom_right + Vec2(-1.25, 0.08),scale=2, color=color.white)
progress_t=Text(text="0", position=window.bottom_left+ Vec2(0.03,0.08), scale=2, color=color.white)
_, seg0, t0 = locate(car.x, car.z)
PHYS_DT=1/240
accum=0
seg,t=seg0,t0
road_dist = 0
steer_angle = 0
alpha_r = 0
rpm = IDLE
last_segment = seg0
last_progress = seg0 + t0
total = last_progress
laps = 0
max_index = 0
race_time = 0
lap_start = 0
best_time = None
lap_text = Text(text="", position=window.top_left + Vec2(0.02, -0.02), scale=2)
lap_valid=True
v_side=0
SDK_LIFETIME =35
SDK_INTERVAL = 0.00025
skidmark_timer = 0
skidmarks = []
CORNERS = [(-0.95, -2.3), (0.95, -2.3), (-0.95, 2.3), (0.95, 2.3)]
def fmt(sec):
    m, s = divmod(sec, 60)
    return f"{int(m)}:{s:06.3f}"
def wall_collision():
    global speed,v_side,r,trauma
    fwd,right=car.forward,car.right
    w=None
    for lx, lz in CORNERS:
        rx = right.x*lx + fwd.x*lz #кут відносно центру машини
        rz = right.z*lx + fwd.z*lz
        px, pz = car.x + rx, car.z + rz
        _, i, k_t = locate(px, pz, seg)
        ax, az = dots[i]
        bx, bz = dots[(i+1) % n]
        dx, dz = bx - ax, bz - az
        length = sqrt(dx*dx + dz*dz)
        nx, nz = dz/length, -dx/length
        off = (px - (ax + dx*k_t))*nx + (pz - (az + dz*k_t))*nz
        depth = abs(off) - WALL_LIMIT
        if depth > 0 and (w is None or depth > w[0]):
            side = 1 if off > 0 else -1
            w= (depth, -nx*side, -nz*side, rx, rz)#нормаль від стіни до траси
    if w is None:
        return
    depth,nx,nz,rx,rz=w
    car.x+=nx*depth
    car.z+=nz*depth
    vx=fwd.x*speed+right.x*v_side
    vz=fwd.z*speed+right.z*v_side
    k=nx*rz-nz*rx
    vc=vx*nx+vz*nz+r*k
    if vc>0:
        return
    J = -(1 + REST)*vc / (1/MASS + k**2/IN_MOMENT)
    vx += J/MASS*nx
    vz += J/MASS*nz
    r += J*k/IN_MOMENT
    vn = vx*nx + vz*nz#тертя об стіну
    vx = vn*nx + (vx - vn*nx)*(1 - WALL_F)
    vz = vn*nz + (vz - vn*nz)*(1 - WALL_F)
    speed = vx*fwd.x + vz*fwd.z
    v_side = vx*right.x + vz*right.z
    trauma = min(1, trauma - vc/IMPACT_SPEED_MAX)    
def physics_step(dt,steer,throttle,brake):
    global speed, v_side, r, ax_f, last_segment,road_dist, seg, t, steer_angle, alpha_r, rpm
    road_dist, seg, t = locate(car.x, car.z, last_segment)
    last_segment = seg
    surface_grip, rolling = surface(road_dist)
    if road_dist > road_width / 2:
        rolling += GRASS_DRAG * abs(speed)
    down = DOWNFORCE * speed**2
    N_f = MASS*9.81*(B/L + AERO_FRONT*down) - MASS*ax_f*H/L
    N_r = MASS*9.81*(A/L + (1 - AERO_FRONT)*down) + MASS*ax_f*H/L
    N_f = max(N_f, 0.05*MASS*9.81)
    N_r = max(N_r, 0.05*MASS*9.81)
    F_max_f = surface_grip * N_f
    F_max_r = surface_grip * N_r * REAR_GRIP
    speed_start = speed
    speed_start = speed
    ratio = gear_ratio(gear)
    direction = -1 if gear == -1 else 1
    rpm = max(wheel_rpm(speed, gear), IDLE)
    a_drive = a_brake = a_eb = 0
    a_drive = a_brake = a_eb = 0
    if throttle > 0:
        a_drive = throttle*engine_torque(rpm)*ratio*F_DRIVE*EFF/R_WHEEL/MASS
        if DRIVE_REAR > 0:
            a_drive = min(a_drive, TC_LIMIT*F_max_r/(MASS*DRIVE_REAR))
        if DRIVE_REAR < 1:
            a_drive = min(a_drive, TC_LIMIT*F_max_f/(MASS*(1 - DRIVE_REAR)))
    else:
        x = rpm / REDLINE
        factor = x + OVERREV_K * max(0, x - 1)**2
        a_eb = ENG_BRAKE*factor*ratio*F_DRIVE*EFF/R_WHEEL/MASS
        if DRIVE_REAR > 0:
            a_eb = min(a_eb, 0.95*F_max_r/(MASS*DRIVE_REAR))
    if brake > 0:
        a_brake = brake*min(ABS_LIMIT*F_max_f/(BRAKE_FRONT*MASS),ABS_LIMIT*F_max_r/((1 - BRAKE_FRONT)*MASS))
    F_x_f = MASS*((a_drive - a_eb)*(1 - DRIVE_REAR) - a_brake*BRAKE_FRONT)
    F_x_r = MASS*((a_drive - a_eb)*DRIVE_REAR - a_brake*(1 - BRAKE_FRONT))
    speed += direction*a_drive*dt
    resist = rolling + DRAG*speed**2 + a_brake + a_eb
    if abs(speed) <= resist*dt:
        speed = 0
    else:
        speed -= resist*dt*(1 if speed > 0 else -1)
    speed = clamp(speed, -8, VMAX)
    steer_angle = steer * radians(MAX_STEER) / (1 + (speed / 15) ** 2)
    nz=max(abs(speed),1)
    s=1 if speed>=0 else -1
    alpha_f = atan2(v_side + A*r, nz) - s * steer_angle
    alpha_r = atan2(v_side - B*r, nz)
    cap_f=sqrt(max(F_max_f**2 - F_x_f**2, 0))
    cap_r=sqrt(max(F_max_r**2 - F_x_r**2, 0))
    F_yf=-cap_f * sin(C * atan(alpha_f / (C * ALPHA0)))
    F_yr=-cap_r * sin(C * atan(alpha_r / (C * ALPHA0)))
    fade = min(1, abs(speed) / V_FADE)
    F_yf *= fade
    F_yr *= fade
    r+=(A*F_yf* cos(steer_angle) -B*F_yr)/IN_MOMENT*dt
    v_side+=((F_yf * cos(steer_angle) + F_yr) / MASS - speed * r) *dt
    speed+=(-F_yf * sin(steer_angle) / MASS + v_side * r) *dt
    ax = (speed - speed_start)/dt - v_side*r
    ax_f+=(ax - ax_f) * min(1,dt / TAU)
    damp=min(1, (1 - fade) * LSF*dt)
    r-=r*damp
    v_side-=v_side * damp
    if road_dist > road_width / 2:
        drag_side = (ROLL_GRASS + GRASS_DRAG * abs(v_side)) *dt
        v_side -= min(abs(v_side), drag_side) * (1 if v_side > 0 else -1)
    car.rotation_y += degrees(r) *dt
    car.position += car.forward * speed *dt + car.right * v_side *dt
    if road_dist > WALL_LIMIT - 3:
        wall_collision()
def update():
    global last_progress, total, laps, lap_start, race_time, max_index, best_time,lap_valid,skidmark_timer,trauma,camera_shake_time,road_roughness,accum
    steer, throttle, brake = analyze_input()
    accum += min(time.dt, 0.05)
    while accum>= PHYS_DT:
        physics_step(PHYS_DT, steer, throttle, brake)
        accum-= PHYS_DT
    for (_, axle), (steer_pivot, spin) in wheels.items():
        if axle > 0:
            steer_pivot.rotation_y = degrees(steer_angle)
        else:
            steer_pivot.rotation_y = 0
        spin.rotation_x += degrees(speed * time.dt / R_WHEEL)

    skidmark_timer -= time.dt
    drift=road_dist < road_width / 2 and abs(speed) > 8 and abs(alpha_r) > radians(8)
    if drift and skidmark_timer <= 0:
        skidmark_timer = SDK_INTERVAL
        for (_, axle), (steer_pivot, spin) in wheels.items():
            if axle >= 0:
                continue
            world_pos = steer_pivot.world_position
            mark = Entity(model='quad',position=(world_pos.x, 0.025, world_pos.z),rotation=(90, car.rotation_y, 0),scale=(0.12, 0.45),color=color.rgba(0,0,0, 180),double_sided=True)
            mark.set_transparency(TransparencyAttrib.M_alpha)
            mark.lifetime = SDK_LIFETIME
            skidmarks.append(mark)
            if len(skidmarks) > 400:
                old_mark = skidmarks.pop(0)
                destroy(old_mark)
    for mark in skidmarks[:]:
        mark.lifetime -= time.dt
        if mark.lifetime <= 0:
            destroy(mark)
            skidmarks.remove(mark)
        else:
            alpha = int(180 * mark.lifetime / SDK_LIFETIME)
            mark.color = color.rgba(0, 0, 0, alpha)

    g = 'R' if gear == -1 else gear + 1
    trauma = max(0, trauma - SHAKE_DECAY * time.dt)
    camera_shake_time += time.dt
    target_roughness = min(1, abs(speed) / 40) * 0.5 if road_dist > road_width / 2 else 0
    road_roughness += (target_roughness - road_roughness) * min(1, time.dt * 8)
    power = max(trauma, road_roughness) ** 2
    camera.position = CAM_POS + Vec3(
        sin(camera_shake_time * 17),
        sin(camera_shake_time * 23 + 1.7),
        0,
    ) * SHAKE_POS * power
    camera.rotation = CAM_ROT + Vec3(
        sin(camera_shake_time * 13 + 0.4),
        sin(camera_shake_time * 19 + 2.1),
        sin(camera_shake_time * 16 + 3.2),
    ) * SHAKE_ROT * power
    camera.fov = 70 + abs(speed) * 0.25
    speedometer.text = f'{abs(speed)*3.6:.0f} km/h rpm {rpm:.0f} gear {g}'
    progress=t+seg
    progress_t.text=f"{progress:.1f}"
    delta=progress-last_progress
    if delta > n * 0.75:
        delta -= n
    elif delta < -n * 0.75:
        delta += n
    elif abs(delta) > n * 0.25:#блокування перескоку
        delta = 0
    total += delta
    last_progress = progress
    race_time+=time.dt
    index=int(total//n)
    if road_dist>road_width/2+0.9:
        lap_valid=False
    if index > max_index:
        max_index = index
        if max_index >= 2:
            lap_time = race_time - lap_start
            if lap_valid and (best_time is None or lap_time < best_time):
                best_time = lap_time
        lap_start = race_time
        lap_valid=True
    cur = race_time - lap_start if max_index >= 1 else 0
    lap_text.text = f"Коло {max(max_index, 1)}   {fmt(cur)}"
    lap_text.color = color.red if not lap_valid else color.white
    if best_time is not None:
        lap_text.text += f"\nКраще {fmt(best_time)}"
app.run()
