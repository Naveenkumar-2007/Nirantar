"""Build the V6 Cycles shots from the supplied camera and the existing office geometry.
Run from apps/web with bpy 4.5.3. All distances in metres. No embedded scripts run.
"""
import bpy as b, math as m, random, json, sys
from pathlib import Path
from mathutils import Vector as V
from bpy_extras.object_utils import world_to_camera_view
mode=sys.argv[-1]
out=Path("build/v6").resolve()
out.mkdir(parents=True,exist_ok=True)
if mode=="extract":
 b.ops.wm.open_mainfile(filepath=str(Path.home()/"Downloads/Nirantar-Laptop-Dolly.blend"),use_scripts=False,load_ui=False)
 scene=b.context.scene
 trajectory=[]
 for f in range(1,98):
  scene.frame_set(f)
  trajectory.append([*scene.camera.matrix_world.translation, scene.camera.data.lens])
 Path("art/dolly.json").write_text(json.dumps(trajectory))
 sys.exit()
path=json.loads(Path("art/dolly.json").read_text())
import office as rig
from office import ball,box,material,pivot,obj,aim,light,sc,cam,head,ink,fur,eye,glass,paper,polo,brass,wood,pine,cream,ease
# Retain the set, replace the old rigid head, facial elements, wardrobe and limbs.
for o in reversed(list(sc.objects)):
 if o.type=="FONT" or o.parent==head or o in rig.digits or (o.type=="MESH" and o.parent is None and o.data.materials and o.data.materials[0] in (ink,polo,brass) and o.location.y>-.50 and o.location.z>.8):
  for child in list(o.children): b.data.objects.remove(child,do_unlink=True)
  b.data.objects.remove(o,do_unlink=True)
sc.render.resolution_x=800
sc.render.resolution_y=450
sc.cycles.samples=3
sc.cycles.max_bounces=2
sc.view_settings.exposure=-.64
cam.data.dof.aperture_fstop=1.55
# A continuous sculpted facial surface with a protruding tapered snout, cheek pads and orbital sockets.
def gauss(x,y):return m.exp(-x*x-y*y)
def sculpt(n):
 x,y,z=n
 d=max(0,-y)**2
 socket=gauss((abs(x)-.395)/.149,(z-.085)/.155)
 nose=gauss(x/.414,(z+.31)/.525)
 cheek=gauss((abs(x)-.48)/.31,(z+.285)/.31)
 return V((.266*x*(1-.068*z),.234*y-d*(.119*nose+.024*cheek-.013*socket),.237*z))
def patch(n):
 x,y,z=n
 if y>-.25:return False
 return ((abs(x)-.421+.244*z)/.224)**2+((z-.055)/.363)**2<1+.045*m.sin(x*34+z*8)
b.ops.mesh.primitive_uv_sphere_add(segments=224, ring_count=144)
face=b.context.object
face.name="Muzzle, cheek and orbital surface"
face.parent=head
face.data.materials.append(fur)
face.data.materials.append(ink)
for f in face.data.polygons:
 f.material_index=int(patch(f.center));f.use_smooth=True
for v in face.data.vertices:v.co=sculpt(v.co)
# Tapered directional guard hairs with shorter hairs around the eyes and nose
def groom():
 points=[];faces=[];masks=[]
 for i in range(176000):
  z=random.uniform(-1,1);a=random.random()*6.283
  r=m.sqrt(1-z*z);n=V((r*m.cos(a),r*m.sin(a),z))
  x,y,z=n
  black=patch(n)
  g=(.012 if y<-.51 else .022)*random.uniform(.56,1.52)
  if black:g*=.65
  if y<-.7 and abs(x)<.26:g*=.45
  start=sculpt(n)
  side=V((-y,x,.1)).normalized()*random.uniform(.00034,.00135)
  tip=start+V((x*1.6+random.uniform(-.35,.35),y+.38,z-.59+random.uniform(-.27,.27))).normalized()*g
  points.extend([start-side,start+side,tip]);faces.append((i*3,i*3+1,i*3+2));masks.append(int(black))
 mesh=b.data.meshes.new('Groom')
 mesh.from_pydata(points,[],faces);obj(mesh,(0,0,0),fur,head)
 mesh.materials.append(ink)
 mesh.polygons.foreach_set('material_index',masks)
groom()
# Broad rounded triangular rhinarium
nose=ball((0,-.335,-.062),(.047,.028,.029),material("nose",(.016,.011,.009),0,.405),head)
for v in nose.data.vertices:v.co.x*=1+.4*v.co.z
ears=[];eyes=[];brows=[];digits=[];arms=[];mouth=[]
for sign in (-1,1):
 ears.append(ball((sign*.187,.006,.174),(.074,.062,.083),ink,head,11300))
 ball((sign*.019,-.368,-.066),(.009,.006,.005),ink,head)
 orbit=pivot("Gaze",(sign*.1,-.229,.018));orbit.parent=head
 orbit.rotation_euler.z=sign*.52
 eyes.append(orbit)
 ball((0,0,0),(.027,.019,.022),glass,orbit)
 ball((0,-.017,-.002),(.015,.006,.015),eye,orbit)
 ball((0,-.022,-.003),(.010,.004,.011),glass,orbit)
 ball((-.005,-.025,.004),(.003,.002,.003),paper,orbit)
 brow=ball((sign*.097,-.218,.048),(.041,.014,.012),ink,head,900)
 brow.rotation_euler.z=sign*.46
 brows.append(brow)
 # Cloth sleeve, cuff, elbow, wrist and palm
 arm=pivot("Shoulder",(sign*.269,-.049,.992));arms.append(arm)
 sleeve=ball((0,0,0),(.124,.143,.167),polo,arm)
 sleeve.rotation_euler.x=-.6
 for k in range(3):
  ball((0,-.055-k*.012,-.061-k*.011),(.12,.127,.049),polo,arm).rotation_euler.x=-.63
 ball((.009*sign,-.124,-.092),(.093,.10,.15),ink,arm,9000).rotation_euler.x=-.61
 forearm=ball((sign*.212,-.322,.837),(.087,.187,.077),ink,None,14500)
 forearm.rotation_euler.z=-sign*.415
 if sign==-1:
  elbow=pivot("Thinking paw",(-.264,-.184,.837))
  forearm.parent=elbow
  forearm.location-=elbow.location
 hand=pivot("Wrist",(sign*.15,-.488,.835))
 if sign==-1:
  hand.parent=elbow
  hand.location-=elbow.location
 ball((0,0,0),(.074,.12,.053),ink,hand,6800).rotation_euler.z=-sign*.27
 for j in range(4):
  toe=ball(((.082+j*.028)*sign,-.601,.812),(.017,.059,.023),ink,None,1400)
  if sign==-1:
   toe.parent=elbow
   toe.location-=elbow.location
  digits.append(toe)
for i in range(-16,17):
 x=i*.0045
 n=V((x/.266,0,-.482+.06*(i/16)**2));n.y=-m.sqrt(1-n.x**2-n.z**2)
 v=sculpt(n)
 bead=ball(v+V((0,-.004,0)),(.005,.004,.003),ink,head)
 mouth.append((bead,v))
torso=ball((0,0,.855),(.331,.259,.423),polo)
for i in range(4):
 ball((0,-.021,1.106+i*.005),(.258-i*.004,.243-i*.002,.054),polo).rotation_euler.x=.132
for s in (-1,1):
 lapel=box((s*.077,-.254,1.084),(.129,.035,.123),polo,.016)
 lapel.rotation_euler.y=s*.52;lapel.rotation_euler.z=s*.32
for i in range(3):ball((0,-.255,1.095-i*.044),(.012,.01,.012),brass)
# Timber battens, an indoor plant, soft practical lights and a shelf behind the portrait
for i in range(17):box((.42+i*.057,1.608,1.3),(.029,.081,2.7),wood)
for i in range(5):
 box((-.55,1.49,.3+i*.426),(1.55,.33,.032),wood)
 for j in range(10):
  h=random.uniform(.19,.33)
  box((-.9+j*.071,1.46,.32+i*.426+h/2),(.056,.19,h),random.choice([pine,wood,cream,polo]))
for i in range(3):
 light((.91,1.34,1+i*.45),(.91,1.6,1+i*.45),2,.2,(1,.48,.16))
for i in range(27):
 a=i*2.4
 leaf=ball((.84+.17*m.cos(a),.58+.17*m.sin(a),1.09+i*.021),(.052,.196,.009),material("leaf",(.045+.011*(i%6),.13,.021)))
 leaf.rotation_euler=(.3+.4*m.sin(i),.3,a)
box((.84,.58,.92),(.27,.27,.39),brass,.052)
light((-.15,.57,2.13),(0,0,1.33),115,.39,(1,.68,.39))
light((-.52,-1.37,1.54),(0,0,1.29),18,.43,(1,.85,.71))
# The actual display is projected into browser space per rendered frame.
panel=rig.hinge
for o in panel.children:
 if o.type=="MESH" and o.data.materials[0]==paper:o.data.materials[0]=pine
def pose(i):
 # 0..23 establish, 24..61 dolly, 62..87 reverse, 88..107 concern, 108..127 relief
 t=i/9
 concern=ease((i-88)/9)-ease((i-107)/12)
 relief=ease((i-110)/10)
 head.location.y=-.119
 head.rotation_euler=(.298-.117*concern+.019*m.sin(2*t)+.058*relief,-.113*concern,.067*m.cos(t)-.08*concern)
 head.location.z=1.425+.005*m.sin(2*t)+.017*concern-.01*relief
 torso.scale.z=.424+.004*m.sin(2*t)
 for j,arm in enumerate(arms):
  arm.location.z=.996+.004*m.sin(2*t)+.012*concern
  arm.rotation_euler.x=.018*m.sin(4*t+j)
 for j,d in enumerate(digits):
  d.location.z=.811-(.837 if j<4 else 0)+.006*(1+m.sin(7*t+j*2.34))*(1-ease((i-23)/9)+relief)
 lift=ease((i-91)/12)-ease((i-108)/11)
 cheer=ease((i-115)/5)-ease((i-120)/7)
 surprise=ease((i-88)/3)-ease((i-94)/5)
 elbow.rotation_euler.x=-1.15*lift-.89*cheer
 elbow.location.y=-.184-.086*lift
 elbow.location.z=.837+.028*lift+.065*cheer
 for j,e in enumerate(eyes):
  ears[j].rotation_euler.y=(2*j-1)*(.22*surprise-.15*relief)
  e.scale.x=1+.27*concern+.32*surprise+.15*relief
  brows[j].location.z=.048+.022*surprise+.009*concern
  e.scale.z=1-.97*max(max(0,1-abs(i-n)/1.5) for n in (12,93,113,124))
  e.scale.z*=1+.46*surprise+.17*concern
  e.rotation_euler.x=.07*m.cos(t*3)+.16
  e.rotation_euler.z=(2*j-1)*.42+.1*m.sin(t*3)
  brows[j].rotation_euler.y=(2*j-1)*(.24*concern-.08*relief)
 for o,v in mouth:
  o.location.z=v.z+(.023*relief-.011*concern)*(v.x/.072)**2
  o.location.y=v.y-.005-(o.location.z-v.z)*.97
 if i<24:
  a=ease(i/24)
  p=(-1.955+.22*a,-1.04+.69*a,1.37+.19*a);target=(0,-.31,1.218);lens=39
 elif i<88:
  k=i-24 if i<=61 else round(61+(i-62)*35/25)
  x,y,z,lens=path[k]
  # Retarget from the reference's large laptop to a 435 mm display, approaching along its normal.
  target=V((0,-.776,.782))+panel.rotation_euler.to_matrix()@V((0,.013,.137))
  distance=.435*lens/36
  p=target+panel.rotation_euler.to_matrix()@V((x*.125,distance+(-y-2.9)*.05,(z-1.28)*.195))
 else:
  a=ease((i-88)/39)
  p=(-1.32+.48*a,-1.57,1.48-.094*a);target=(0,-.161,1.366);lens=56-5*a
 cam.location=p;cam.data.lens=lens;aim(cam,target)
 cam.data.dof.focus_distance=(V(target)-V(p)).length-(.115 if i>=88 else 0)
 b.context.view_layer.update()
 coords=[]
 for x,z in [(.2175,.25935),(-.2175,.25935),(-.2175,.01465),(.2175,.01465)]:
  u=world_to_camera_view(sc,cam,panel.matrix_world@V((x,.013,z)))
  coords.extend([round(u.x,6),round(1-u.y,6)])
 return coords
frames=[0,19,24,41,61,81,90,102,120] if mode=='check' else list(range(128))
if mode=='check':sc.render.resolution_percentage=75
if mode=='portrait':frames=[104,92,120]+[i for i in range(88,128) if i not in (104,92,120)]
for mat in [fur,ink,polo,wood]:
 tree=mat.node_tree; nodes=tree.nodes
 texture=nodes.new('ShaderNodeTexNoise')
 texture.inputs["Scale"].default_value=146 if mat!=wood else 52
 ramp=nodes.new('ShaderNodeValToRGB')
 bs=nodes["Principled BSDF"]
 color=bs.inputs["Base Color"].default_value[:]
 ramp.color_ramp.elements[0].position=.26
 ramp.color_ramp.elements[1].position=.74
 ramp.color_ramp.elements[0].color=tuple(c*.42 for c in color[:3])+(1,)
 ramp.color_ramp.elements[1].color=tuple(c*1.23 for c in color[:3])+(1,)
 tree.links.new(texture.outputs[0],ramp.inputs[0]);tree.links.new(ramp.outputs[0],bs.inputs["Base Color"])
 if mat in [fur,ink]:
  bs.inputs["Roughness"].default_value=.92
  bs.inputs["Specular IOR Level"].default_value=.14
  bs.inputs['Sheen Weight'].default_value=.18
if mode in ('master','portrait'):
 for i in range(128):
  pose(i)
  for part in [cam,head,torso,elbow,*ears,*arms,*eyes,*brows,*digits,*[o for o,v in mouth]]:
   for k in ("location","rotation_euler","scale"):part.keyframe_insert(data_path=k,frame=i+1)
  cam.data.keyframe_insert(data_path='lens',frame=i+1)
  cam.data.dof.keyframe_insert(data_path='focus_distance',frame=i+1)
 sc.frame_end=128
 sc.render.fps=10
 b.ops.wm.save_as_mainfile(filepath=str(out/('Nirantar-V8.blend' if mode=='portrait' else 'Nirantar-Studio.blend')),compress=True)

if mode=='master':
 coords=[pose(i) for i in range(128)]
 Path('src/lib/screen-plane.json').write_text(json.dumps(coords))
for i in frames:
 if mode in ("master","portrait"):sc.frame_set(i+1)
 pose(i)
 sc.render.filepath=str(Path(f"build/v8/p{i}.png").resolve() if mode=="portrait" else out/f"{mode}{i:03d}.png")
 b.ops.render.render(write_still=True)
