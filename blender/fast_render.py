"""Fast render wrapper: env ENGINE=eevee|cycles SAMPLES=8 FRAME=1 FRAMES=12 OUT=dir
Imports alu_peyaj_scene objects by exec without its render, then renders frame(s).
Simpler: run scene script modified via env in workflow is complex; this script
execs scene file up to render settings, then applies fast settings + camera move.
"""
import bpy, os, math
OUT = os.path.expanduser(os.environ.get("OUT", "~/blender-out"))
os.makedirs(OUT, exist_ok=True)
src = open(os.path.join(os.path.dirname(__file__), "alu_peyaj_scene.py")).read()
src = src.split("# render settings")[0]
exec(compile(src, "alu_peyaj_scene.py", "exec"))
scene = bpy.context.scene
engine = os.environ.get("ENGINE", "cycles").lower()
frame = int(os.environ.get("FRAME", "1"))
frames = int(os.environ.get("FRAMES", "12"))
# camera orbit by frame for animation test
cam = scene.camera
if cam:
    ang = (frame - 1) / max(frames - 1, 1) * 0.6 - 0.3
    base = cam.location.copy()
    cam.location.x = base.x + math.sin(ang) * 2.0
    cam.rotation_euler.z = ang
if engine == "eevee":
    scene.render.engine = 'BLENDER_EEVEE_NEXT'
else:
    scene.render.engine = 'CYCLES'
    scene.cycles.samples = int(os.environ.get("SAMPLES", "8"))
    scene.cycles.use_denoising = True
scene.render.threads_mode = 'AUTO'
scene.render.resolution_x = int(os.environ.get("RES_X", "540"))
scene.render.resolution_y = int(os.environ.get("RES_Y", "960"))
scene.render.image_settings.file_format = 'PNG'
scene.render.filepath = os.path.join(OUT, f"frame-{frame:03d}.png")
bpy.ops.render.render(write_still=True)
print("FAST_RENDER_DONE", engine, frame, scene.render.filepath)
