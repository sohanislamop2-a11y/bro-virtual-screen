"""Alu + Peyaj test scene — headless Blender, small RAM footprint.
Skills applied: blender-story-shorts (headless Python script, vertical 9:16,
stills check before claiming done), blender-core (bpy data API, explicit names,
verify before done)."""
import bpy, math, os
from mathutils import Vector

OUT = os.path.expanduser("~/blender-out")
os.makedirs(OUT, exist_ok=True)

# clean factory scene
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

def mat(name, rgb, rough=0.6):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*rgb, 1.0)
    bsdf.inputs["Roughness"].default_value = rough
    return m

def sphere(name, loc, scale, material):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, location=loc)
    o = bpy.context.active_object
    o.name = name
    o.scale = scale
    bpy.ops.object.shade_smooth()
    o.data.materials.append(material)
    return o

def cone(name, loc, radius, depth, material, rot=(0,0,0)):
    bpy.ops.mesh.primitive_cone_add(vertices=24, radius1=radius, depth=depth,
                                    location=loc, rotation=rot)
    o = bpy.context.active_object
    o.name = name
    bpy.ops.object.shade_smooth()
    o.data.materials.append(material)
    return o

alu_mat   = mat("AluSkin",   (0.72, 0.52, 0.30))
peyaj_mat = mat("PeyajSkin", (0.78, 0.45, 0.62))
white_mat = mat("EyeWhite",  (1.0, 1.0, 1.0), 0.25)
black_mat = mat("Pupil",     (0.02, 0.02, 0.02), 0.2)
mouth_mat = mat("Mouth",     (0.25, 0.05, 0.05), 0.4)
leaf_mat  = mat("Leaf",      (0.15, 0.55, 0.20))
ground_mat= mat("Ground",    (0.35, 0.70, 0.35), 0.9)
sky_mat   = mat("Sky",       (0.45, 0.75, 1.0), 1.0)

def character(prefix, x, body_mat, body_scale, sprout=False):
    body = sphere(prefix+"_Body", (x, 0, body_scale[2]), body_scale, body_mat)
    # big eyes facing camera (-Y)
    for side, dx in (("L", -0.22), ("R", 0.22)):
        sphere(prefix+"_Eye"+side, (x+dx, -body_scale[1]*0.82, body_scale[2]+0.25),
               (0.17, 0.10, 0.20), white_mat)
        sphere(prefix+"_Pupil"+side, (x+dx, -body_scale[1]*0.82-0.08, body_scale[2]+0.25),
               (0.085, 0.05, 0.10), black_mat)
    # open mouth (small dark flattened sphere)
    sphere(prefix+"_Mouth", (x, -body_scale[1]*0.88, body_scale[2]-0.28),
           (0.16, 0.06, 0.10), mouth_mat)
    # little feet
    for side, dx in (("L", -0.28), ("R", 0.28)):
        sphere(prefix+"_Foot"+side, (x+dx, -0.15, 0.09), (0.20, 0.28, 0.09), body_mat)
    if sprout:
        cone(prefix+"_Sprout", (x, 0, body_scale[2]*2+0.22), 0.14, 0.55, leaf_mat,
             rot=(math.radians(18), 0, 0))
    return body

character("Alu",   -0.85, alu_mat,   (0.72, 0.62, 0.85))
character("Peyaj",  0.85, peyaj_mat, (0.66, 0.58, 0.92), sprout=True)

# ground + backdrop
bpy.ops.mesh.primitive_plane_add(size=30, location=(0, 0, 0))
g = bpy.context.active_object; g.name = "Ground"; g.data.materials.append(ground_mat)
bpy.ops.mesh.primitive_plane_add(size=40, location=(0, 9, 8),
                                 rotation=(math.radians(90), 0, 0))
s = bpy.context.active_object; s.name = "SkyBackdrop"; s.data.materials.append(sky_mat)

# sun + fill
bpy.ops.object.light_add(type='SUN', location=(4, -4, 8),
                         rotation=(math.radians(50), 0, math.radians(35)))
bpy.context.active_object.data.energy = 3.5
bpy.ops.object.light_add(type='POINT', location=(0, -5, 3))
bpy.context.active_object.data.energy = 120

# camera, vertical framing
bpy.ops.object.camera_add(location=(0, -6.2, 1.7))
cam = bpy.context.active_object
cam.name = "Camera"
direction = Vector((0, 0, 1.05)) - cam.location
cam.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()
cam.data.lens = 40
scene.camera = cam

# world light blue
world = bpy.data.worlds.new("World"); scene.world = world
world.use_nodes = True
world.node_tree.nodes["Background"].inputs[0].default_value = (0.55, 0.8, 1.0, 1)
world.node_tree.nodes["Background"].inputs[1].default_value = 0.7

# render settings: Cycles CPU low samples (Eevee needs libEGL, missing on VM)
scene.render.engine = 'CYCLES'
scene.cycles.samples = 16
scene.cycles.use_denoising = False
scene.cycles.device = 'CPU'
scene.render.threads_mode = 'FIXED'
scene.render.threads = 2
scene.render.resolution_x = 540
scene.render.resolution_y = 960
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = 'PNG'
scene.render.filepath = os.path.join(OUT, "alu-peyaj-test.png")

bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "alu-peyaj-test.blend"))
print("SCENE_BUILT objects=", len(bpy.data.objects))
bpy.ops.render.render(write_still=True)
print("RENDER_DONE", scene.render.filepath)
