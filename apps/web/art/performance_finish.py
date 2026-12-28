"""Render the remaining poses and lens moves, and export the laptop plane."""
import bpy as b
import json
from pathlib import Path
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector as V

out=Path("build/v9").resolve()
source=out/"merchant-v9.blend"
b.ops.wm.open_mainfile(filepath=str(source if source.exists() else out/"merchant.blend"),use_scripts=False)
sc=b.context.scene
cam=sc.camera
hinge=b.data.objects["hinge"]
planes=[[]]
def record(i):
 b.context.view_layer.update()
 points=[]
 for x,z in [(.2175,.25935),(-.2175,.25935),(-.2175,.01465),(.2175,.01465)]:
  u=world_to_camera_view(sc,sc.camera,hinge.matrix_world@V((x,.013,z)))
  points.extend([round(u.x,6),round(1-u.y,6)])
 planes.append(points)
 path=out/f"gate{i:03d}.png"
 if not path.exists():
  sc.render.filepath=str(path)
  b.ops.render.render(write_still=True)
for i in range(1,146):
 sc.frame_set(i)
 record(i)
c=cam.copy()
c.data=cam.data.copy()
c.animation_data_clear()
c.data.animation_data_clear()
sc.collection.objects.link(c)
sc.camera=c
c.rotation_mode='QUATERNION'
for wide in (False,True):
 sc.frame_set(1 if wide else 33)
 target=hinge.matrix_world@V((0,.013,.137))
 end=target+hinge.matrix_world.to_3x3()@V((0,.435*cam.data.lens/36,0))
 if wide:
  target=V((0,-.32,1.20))
  end=V((-1.79,-1.15,1.48))
 rot=(target-end).to_track_quat('-Z','Y')
 for i in (range(167,185) if wide else range(146,167)):
  t=(185-i)/18 if wide else (i-145)/21
  k=t*t*(3-2*t)
  c.location=cam.location.lerp(end,k)
  c.rotation_quaternion=cam.rotation_euler.to_quaternion().slerp(rot,k)
  c.data.lens=cam.data.lens
  c.data.dof.focus_distance=(1-k)*cam.data.dof.focus_distance+k*(target-end).length
  record(i)
Path("src/lib/performance-plane.json").write_text(json.dumps(planes))
