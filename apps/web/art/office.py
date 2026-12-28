"""Rebuild the camera proof from apps/web with bpy 4.5, Python 3.11.
Use pilot for 96 preview frames at 8 fps or film for 216 master frames at 12 fps. Output in build/cinema.
Time in seconds, Z up, desk plane .76 m. No external models or textures.
"""

import bpy as b, math as m, random, sys
from pathlib import Path
from mathutils import Vector as V

random.seed(47)
out = Path("build/cinema").resolve()
out.mkdir(parents=True, exist_ok=True)
b.ops.wm.read_factory_settings(use_empty=True)
sc = b.context.scene
sc.render.engine = "CYCLES"
sc.cycles.samples = 2
sc.cycles.max_bounces = 2
sc.cycles.use_denoising = True
sc.render.resolution_x = 640
sc.render.resolution_y = 360
sc.render.resolution_percentage = 100
sc.render.threads_mode = "FIXED"
sc.render.threads = 9
sc.render.image_settings.file_format = "PNG"
sc.render.use_persistent_data = True
sc.world = b.data.worlds.new("Office fill")
sc.world.color = (0.18, 0.16, 0.13)
sc.view_settings.look = "AgX - Medium High Contrast"


def material(name, color, metal=0, rough=0.65, lit=0):
    a = b.data.materials.new(name)
    a.use_nodes = True
    p = a.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = (*color, 1)
    if name in ("walnut", "polo", "leather"):
        nodes = a.node_tree.nodes
        noise = nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = 125 if name != "walnut" else 36
        bump = nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.32
        bump.inputs["Distance"].default_value = 0.003
        a.node_tree.links.new(noise.outputs["Fac"], bump.inputs["Height"])
        a.node_tree.links.new(bump.outputs[0], p.inputs["Normal"])
    p.inputs["Metallic"].default_value = metal
    p.inputs["Roughness"].default_value = rough
    if lit:
        p.inputs["Emission Color"].default_value = (*color, 1)
        p.inputs["Emission Strength"].default_value = lit
    return a


wood = material("walnut", (0.19, 0.075, 0.03))
leather = material("leather", (0.13, 0.041, 0.014), 0, 0.39)
ink = material("onyx", (0.008, 0.007, 0.006))
pine = material("pine", (0.026, 0.06, 0.042))
cream = material("ivory", (0.82, 0.72, 0.54))
fur = material("fur", (0.87, 0.81, 0.68))
polo = material("polo", (0.032, 0.03, 0.028))
brass = material("bronze", (0.68, 0.38, 0.14), 0.83, 0.28)
metal = material("brushed alloy", (0.24, 0.22, 0.19), 0.78, 0.3)
glass = material("glass", (0.009, 0.009, 0.008), 0.12, 0.12)
eye = material("iris", (0.22, 0.082, 0.022), 0, 0.24)
paper = material("display", (0.88, 0.83, 0.69), 0, 0.5, 1.2)
rust = material("alert", (0.29, 0.024, 0.009), 0, 0.6, 0.48)


def obj(mesh, p, mat, parent=None):
    o = b.data.objects.new(mat.name, mesh)
    sc.collection.objects.link(o)
    o.parent = parent
    o.location = p
    o.data.materials.append(mat)
    return o


def box(p, size, mat, bevel=0.006, parent=None):
    b.ops.mesh.primitive_cube_add(size=1)
    o = b.context.object
    o.parent = parent
    o.location = p
    o.dimensions = size
    b.ops.object.transform_apply(location=False, rotation=False, scale=True)
    o.data.materials.append(mat)
    if bevel:
        mod = o.modifiers.new("rolled edges", "BEVEL")
        mod.width = bevel
        mod.segments = 4
    return o


def ball(p, size, mat, parent=None, coat=0):
    b.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24)
    o = b.context.object
    o.parent = parent
    o.location = p
    o.scale = size
    o.data.materials.append(mat)
    for f in o.data.polygons:
        f.use_smooth = True
    if coat:
        pts = []
        faces = []
        for i in range(coat):
            z = random.uniform(-1, 1)
            r = m.sqrt(1 - z * z)
            a = random.uniform(0, 6.283)
            n = V((r * m.cos(a), r * m.sin(a), z))
            root = n * 0.993
            side = V((-n.y, n.x, 0)) * 0.009
            end = n * random.uniform(1.012, 1.055) + V((0, 0.009, -0.046))
            pts.extend([root - side, root + side, end])
            faces.append((3 * i, 3 * i + 1, 3 * i + 2))
        mesh = b.data.meshes.new("groom")
        mesh.from_pydata(pts, [], faces)
        obj(mesh, (0, 0, 0), mat, o)
    return o


def pivot(name, p):
    o = b.data.objects.new(name, None)
    sc.collection.objects.link(o)
    o.location = p
    return o


def aim(o, target):
    o.rotation_euler = (V(target) - o.location).to_track_quat("-Z", "Y").to_euler()


def light(p, t, power, size, color):
    b.ops.object.light_add(type="AREA", location=p)
    l = b.context.object
    l.data.energy = power
    l.data.size = size
    l.data.color = color
    aim(l, t)


light((-1.7, -1.4, 2.6), (0, 0, 1), 86, 1.35, (1, 0.85, 0.68))
light((1.1, 0.7, 2.1), (0, 0, 1.15), 180, 0.55, (1, 0.64, 0.32))
light((0, -0.62, 1.02), (0, 0, 1.32), 1, 0.32, (1, 0.96, 0.85))
box((0, -0.7, 0.721), (2.3, 1.02, 0.078), wood, 0.02)
box((0, 0.32, 0.91), (0.7, 0.14, 0.88), leather, 0.068)
box((0, 1.7, 1.4), (7, 0.08, 4), pine)
box((1.92, 0, 1.4), (0.1, 7, 4), pine)
box((0, -2, 1.4), (6, 0.1, 4), pine)
for j in range(6):
    h = 0.35 + j * 0.35
    box((1.7, 0, h), (0.38, 3.5, 0.04), wood)
    for k in range(31):
        d = random.uniform(0.18, 0.31)
        box(
            (1.67, k * 0.105 - 1.6, h + 0.02 + d / 2),
            (0.18, 0.082, d),
            random.choice([cream, pine, polo, leather, wood]),
        )
for k in range(8):
    box((0, -1.93, 0.72 + k * 0.16), (5, 0.035, 0.025), brass)
box((-0.43, -0.47, 0.773), (0.24, 0.33, 0.026), cream)
box((-0.43, -0.47, 0.788), (0.245, 0.335, 0.006), leather)
box((-0.49, -0.49, 0.798), (0.012, 0.18, 0.012), brass)
box((-0.34, -0.86, 0.768), (0.095, 0.189, 0.016), brass)
box((-0.34, -0.86, 0.778), (0.091, 0.185, 0.005), glass)
box((0, -0.63, 0.771), (0.46, 0.3, 0.022), metal)
box((0, -0.553, 0.783), (0.15, 0.085, 0.002), polo)
for j in range(5):
    for i in range(14):
        box(((i - 6.5) * 0.03, -0.755 + j * 0.029, 0.785), (0.027, 0.026, 0.006), ink, 0.002)
hinge = pivot("hinge", (0, -0.776, 0.782))
hinge.rotation_euler.x = 0.21
box((0, 0, 0.137), (0.46, 0.013, 0.274), metal, 0.005, hinge)
box((0, 0.008, 0.137), (0.456, 0.006, 0.269), glass, 0.003, hinge)
box((0, 0.012, 0.137), (0.435, 0.002, 0.2447), paper, 0, hinge)


def label(body, z, sz, mat):
    f = b.data.curves.new("caption", "FONT")
    f.body = body
    f.align_x = "CENTER"
    f.align_y = "CENTER"
    f.size = sz
    o = obj(f, (0, 0.014, z), mat, hinge)
    o.rotation_euler = (m.pi / 2, 0, m.pi)
    return o


label("Evergreen Fitness (sample)", 0.211, 0.018, pine)
label("Membership renewal", 0.174, 0.021, ink)
label("INR 2,499", 0.132, 0.038, ink)
status = label("Payment processing", 0.073, 0.023, rust)
torso = ball((0, 0.014, 0.864), (0.316, 0.25, 0.417), polo)
ball((0, 0.01, 1.136), (0.267, 0.26, 0.065), polo)
ball((0, -0.206, 1.055), (0.014, 0.013, 0.014), brass)
head = pivot("head", (0, -0.048, 1.355))
ball((0, 0, 0), (0.263, 0.225, 0.237), fur, head, 86000)
eyes = []
brows = []
digits = []
for sign in [-1, 1]:
    brow = ball((sign * 0.114, -0.211, 0.062), (0.048, 0.012, 0.009), ink, head)
    brow.rotation_euler.z = sign * 0.5
    brows.append(brow)
    for j in range(4):
        toe = ball(((0.096 + j * 0.027) * sign, -0.59, 0.813), (0.017, 0.058, 0.024), ink, None, 700)
        digits.append(toe)
    ball((0.194 * sign, 0.013, 0.167), (0.081, 0.064, 0.092), ink, head, 7500)
    patch = ball((0.12 * sign, -0.18, 0.006), (0.064, 0.035, 0.092), ink, head, 6000)
    patch.rotation_euler = (0.01, -sign * 0.58, sign * 0.52)
    eyes.append(ball((0.111 * sign, -0.219, 0.023), (0.024, 0.015, 0.023), glass, head))
    ball((0.109 * sign, -0.231, 0.021), (0.014, 0.006, 0.014), eye, head)
    ball((0.109 * sign, -0.236, 0.02), (0.009, 0.004, 0.010), glass, head)
    ball((0.106 * sign, -0.24, 0.027), (0.003, 0.002, 0.003), paper, head)
    eyes.extend(list(sc.objects)[-3:])
    ball((0.285 * sign, -0.035, 0.997), (0.107, 0.135, 0.165), polo).rotation_euler.x = -0.46
    ball((0.277 * sign, -0.157, 0.909), (0.088, 0.091, 0.15), ink, None, 5600).rotation_euler.x = -0.56
    ball((0.218 * sign, -0.308, 0.842), (0.086, 0.18, 0.079), ink, None, 8000).rotation_euler.z = -sign * 0.41
    ball((0.152 * sign, -0.486, 0.839), (0.075, 0.114, 0.055), ink, None, 4800).rotation_euler.z = -sign * 0.25
ball((0, -0.194, -0.071), (0.141, 0.109, 0.097), fur, head, 9900)
ball((0, -0.296, -0.048), (0.046, 0.025, 0.027), glass, head)
lip = []
for i in range(-10, 11):
    lip.append(ball((i * 0.005, -0.294 + 0.000107 * i * i, -0.111), (0.005, 0.005, 0.004), ink, head))
for e in eyes:
    e["base"] = e.scale.z
    e["z"] = e.location.z
# Desk blotter, ceramic cup and brass lamp
box((0, -0.68, 0.761), (0.55, 0.5, 0.002), pine)
for radius, z, depth, mat in [(0.053, 0.817, 0.114, cream), (0.049, 0.875, 0.002, ink), (0.055, 0.766, 0.01, brass)]:
    b.ops.mesh.primitive_cylinder_add(vertices=64, radius=radius, depth=depth, location=(0.4, -0.56, z))
    b.context.object.data.materials.append(mat)
ball((0.6, -0.81, 0.773), (0.131, 0.131, 0.013), brass)
box((0.6, -0.81, 1.04), (0.017, 0.017, 0.55), brass)
ball((0.6, -0.81, 1.326), (0.161, 0.161, 0.09), brass)
light((0.6, -0.81, 1.23), (0.51, -0.81, 0.76), 7, 0.23, (1, 0.67, 0.34))
b.ops.object.camera_add()
cam = sc.camera = b.context.object
cam.data.clip_start = 0.01
cam.data.dof.use_dof = True
cam.data.dof.aperture_fstop = 3.8


def ease(x):
    x = min(1, max(0, x))
    return x * x * (3 - 2 * x)


def pose(t):
    reaction = ease((t - 8.95) / 1.25)
    head.rotation_euler.x = 0.39 - 0.18 * reaction + 0.018 * m.sin(t * 2.5)
    head.rotation_euler.y = -0.09 * reaction
    head.location.z = 1.355 + 0.005 * m.sin(2 * t) + reaction * 0.019
    torso.scale.z = 0.417 + 0.003 * m.sin(2 * t)
    relief = ease((t - 12) / 1.1)
    blink = max(max(0, 1 - abs(t - k) / 0.14) for k in (1.38, 4.82, 9.65, 12.4, 15.5))
    for e in eyes:
        e.scale.z = e["base"] * (1 - blink * 0.99)
        e.location.z = 0.022 + (e["z"] - 0.022) * (1 - blink) - 0.003 * relief
    for i, o in enumerate(lip):
        o.location.z = -0.111 + ((i - 10) / 10) ** 2 * (0.016 * relief - 0.004 * reaction)
    for sign, o in zip((-1, 1), brows):
        o.rotation_euler.y = sign * (0.22 * reaction - 0.34 * relief)
    for i, finger in enumerate(digits):
        finger.location.z = 0.813 + 0.005 * (1 + m.cos(t * 8 + i)) * max(0, 1 - t / 4)
    head.rotation_euler.x += 0.15 * relief
    head.rotation_euler.y += 0.1 * relief
    head.location.z -= 0.018 * relief
    status.data.body = "Payment processing" if t < 5.7 else "Payment failed"
    if t < 3:
        a = ease(t / 3)
        p = (-1.97 + 0.18 * a, -0.25 + 0.12 * a, 1.415)
        target = (0, -0.334, 1.17)
        lens = 35
    elif t < 9:
        a = ease((t - 3) / 2.5) - ease((t - 7.25) / 1.75)
        target = (0, -0.793, 0.918)
        p = V((-0.40, -0.325, 1.32)).lerp(V((0, -0.424, 0.997)), a)
        lens = 31
    else:
        p = (-1.4 + 0.1 * reaction, -1.73, 1.42)
        target = (0, -0.09, 1.36)
        lens = 68 + 5 * ease((t - 9) / 3) - 12 * relief
    status.data.materials[0] = rust
    if t >= 15:
        a = ease((t - 15) / 3)
        target = (0, -0.793, 0.918)
        p = V((0.404, -0.31, 1.31)).lerp(V((0, -0.424, 0.997)), a)
        lens = 31
        status.data.body = "Capture confirmed"
        status.data.materials[0] = pine
    cam.location = p
    cam.data.lens = lens
    cam.data.dof.focus_distance = (V(target) - cam.location).length
    aim(cam, target)


def render(i, t):
    pose(t)
    sc.render.filepath = str(out / f"{i:04d}.png")
    b.ops.render.render(write_still=True)


if __name__ == "__main__":
    mode = sys.argv[-1]
    if mode in ("pilot", "film"):
        pilot = mode == "pilot"
        if pilot:
            sc.render.resolution_percentage = 60
        for i in range(96 if pilot else 216):
            render(i + (3000 if pilot else 0), i / (8 if pilot else 12))
    elif mode == "screen":
        for i in range(36, 108):
            render(i, i / 12)
    elif mode == "reaction":
        for i in range(108, 144):
            render(i, i / 12)
    elif mode == "still":
        for i, t in enumerate([1, 4, 6, 10.7]):
            render(9000 + i, t)
    else:
        for i in range(144):
            if not (out / f"{i:04d}.png").exists():
                render(i, i / 12)
