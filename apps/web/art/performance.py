"""Cycles performance test. From apps/web run art/performance.py pilot, then gate.
Physical units metres. Animation time in seconds. No imported character assets."""
from office import ball,box,material,pivot,obj,aim,light,sc,cam,head,ink,fur,eye,glass,paper,polo,brass,wood,pine,cream,ease
import office as rig
import bpy as b, math as m, random, sys, json
from pathlib import Path
from mathutils import Vector as V, Matrix
from bpy_extras.object_utils import world_to_camera_view
mode=sys.argv[-1]
out=Path("build/v9").resolve()
out.mkdir(parents=True,exist_ok=True)
for o in reversed(list(sc.objects)):
 if o.parent==head or o in rig.digits or (o.type=="MESH" and o.parent is None and o.data.materials and o.data.materials[0] in (ink,polo,brass) and o.location.y>-.50 and o.location.z>.8):
  for child in list(o.children):b.data.objects.remove(child,do_unlink=True)
  b.data.objects.remove(o,do_unlink=True)
for wall in sc.objects:
 if wall.type=='MESH' and wall.location.y < -1.9 and wall.dimensions.x>4:wall.location.y-=1.3
sc.render.resolution_x=640
sc.render.resolution_y=360
sc.cycles.samples=3
sc.view_settings.exposure=-.73
sc.render.fps=12
sc.render.threads=8
cam.data.dof.aperture_fstop=3.4
for mat in (fur,ink,polo):
 shader=mat.node_tree.nodes['Principled BSDF']
 shader.inputs['Roughness'].default_value=.89
 shader.inputs['Sheen Weight'].default_value=.12
 shader.inputs['Specular IOR Level'].default_value=.09
panel=rig.hinge
for o in panel.children:
 if o.type=="FONT" and o!=rig.status:
  o.data.body=o.data.body.replace(" (sample)","").replace("INR 2,499","INR 2,499 due")
rig.status.hide_render=True
pending=rig.label("Payment pending",.072,.019,pine)
failed=rig.label("Payment failed",.072,.020,rust:=rig.rust)
note=rig.label("Insufficient funds  /  Retry scheduled",.039,.012,rust)
# Architectural background and practical lighting
for i in range(12):box((.50+i*.06,1.608,1.32),(.031,.08,2.72),wood)
for i in range(4):
 box((-.55,1.49,.38+i*.495),(1.55,.33,.032),wood)
 for j in range(8):
  h=random.uniform(.18,.35)
  box((-.93+j*.073,1.46,.4+i*.495+h/2),(.062,.19,h),random.choice([pine,wood,cream,polo]))
for i in range(28):
 a=i*2.4
 leaf=ball((.68+.19*m.cos(a),.7+.17*m.sin(a),1.04+i*.019),(.064,.17,.007),material("leaf",(.02+.01*(i%5),.096,.016)))
 leaf.rotation_euler=(.27+.38*m.sin(i),.3,a)
box((.68,.70,.9),(.28,.28,.37),brass,.067)
light((-.25,.64,2.05),(0,0,1.35),125,.52,(1,.72,.43))
light((-.72,-1.09,1.75),(0,0,1.3),23,.45,(1,.94,.86))
# Fabric loft with folds instead of stacked collar elements
def loft(name,rings,mat):
 pts=[];quads=[];N=64
 for i,(z,w,d,y) in enumerate(rings):
  for j in range(N):
   a=2*m.pi*j/N
   s=1+.014*m.sin(14*a+i*.6)+.007*m.sin(23*a-i)
   pts.append((w*s*m.sin(a),y-d*s*m.cos(a),z+.004*m.sin(6*a+i)))
   k=i*N+j;l=i*N+(j+1)%N
   if i:quads.append((k-N,l-N,l,k))
 mesh=b.data.meshes.new(name);mesh.from_pydata(pts,[],quads)
 o=obj(mesh,(0,0,0),mat)
 for f in mesh.polygons:f.use_smooth=True
 mod=o.modifiers.new('Soft woven surface','SUBSURF');mod.levels=2
 return o
body=loft("Polo",[(.5,.22,.19,.04),(.74,.31,.24,.04),(.84,.322,.251,.014),(.854,.317,.24,.01),(.89,.33,.255,.012),(1.06,.357,.247,.006),(1.118,.31,.214,-.004),(1.163,.21,.188,-.012),(1.196,.159,.16,-.024)],polo)
collar=loft("Turnover collar",[(1.088,.23,.217,-.026),(1.096,.241,.22,-.029),(1.144,.223,.216,-.025),(1.191,.17,.152,-.017),(1.19,.15,.15,-.02)],polo)
for i in range(3):ball((0,-.253,1.077-i*.044),(.008,.005,.008),brass)
box((0,.04,.488),(.67,.54,.105),rig.leather,.046)
# Face coordinates with a broad tapered muzzle, rounded cheeks and inset eye sockets
def G(x,y):return m.exp(-x*x-y*y)
def sculpt(n):
 x,y,z=n;front=max(0,-y)**2
 snout=G(x/.48,(z+.315)/.535)
 cheeks=G((abs(x)-.47)/.36,(z+.29)/.34)
 socket=G((abs(x)-.386)/.143,(z-.08)/.163)
 return V((.263*x*(1-.113*z),.23*y-front*(.097*snout+.026*cheeks-.012*socket),.237*z))
def mask(n):
 x,y,z=n
 return y<-.23 and ((abs(x)-.44+.25*z)/.243)**2+((z-.009)/.366)**2<1+.05*m.sin(29*x+14*z)
b.ops.mesh.primitive_uv_sphere_add(segments=320,ring_count=208)
face=b.context.object;face.parent=head;face.name='Orbital and muzzle cage'
face.data.materials.append(fur);face.data.materials.append(ink)
for f in face.data.polygons:f.use_smooth=True;f.material_index=int(mask(f.center))
for v in face.data.vertices:v.co=sculpt(v.co)
face.shape_key_add(name="Neutral")
jaw=face.shape_key_add(name="Jaw drop");smile=face.shape_key_add(name="Cheek raise")
for i,v in enumerate(face.data.vertices):
 x,y,z=v.co
 if y<-.1:
  jaw.data[i].co.z-=.024*G(x/.086,(z+.145)/.046)
  smile.data[i].co.z+=.017*G((abs(x)-.088)/.048,(z+.092)/.041)
# Clumped guard fibres. Roots follow a directed field along brows and jowls
pts=[];tri=[];ids=[]
for i in range(117000):
 z=random.uniform(-1,1);a=random.random()*6.283;r=m.sqrt(1-z*z);x,y=r*m.cos(a),r*m.sin(a)
 n=V((x,y,z));root=sculpt(n);dark=mask(n)
 size=(.023+.006*m.sin(28*x+18*z))*random.uniform(.52,1.53)
 if y<-.48:size*=.37+.53*min(1,abs(x))
 if dark:size*=.68
 if y<-.7 and abs(x)<.36:size*=.46
 tangent=V((x*1.4+.17*m.sin(39*z),y+.42,z-.76)).normalized()
 tip=root+(tangent+V((random.uniform(-.24,.24),random.uniform(-.18,.18),random.uniform(-.2,.2))))*size
 side=V((-y,x,.2)).normalized()*random.uniform(.00024,.00089)
 pts.extend([root-side,root+side,tip]);tri.append((3*i,3*i+1,3*i+2));ids.append(int(dark))
mesh=b.data.meshes.new("Directional coat");mesh.from_pydata(pts,[],tri)
coat=obj(mesh,(0,0,0),fur,head);mesh.materials.append(ink);mesh.polygons.foreach_set("material_index",ids)
eyes=[];ears=[];brows=[];lids=[]
iris=material("dark honey",(.115,.037,.008),0,.27)
for s in [-1,1]:
 ear=ball((s*.185,.012,.181),(.077,.064,.088),ink,head,9200);ears.append(ear)
 socket=pivot("Eye socket",(s*.102,-.223,.017));socket.parent=head;socket.rotation_euler.z=s*.32
 gaze=pivot("Gaze",(0,0,0));gaze.parent=socket;eyes.append(gaze)
 ball((0,0,0),(.036,.027,.032),material("sclera",(.30,.21,.14),0,.28),gaze)
 ball((0,-.019,0),(.027,.014,.027),iris,gaze)
 ball((0,-.027,0),(.019,.008,.02),glass,gaze)
 ball((-.007,-.035,.009),(.004,.002,.004),paper,gaze)
 ball((.008,-.034,.003),(.0018,.001,.0018),paper,gaze)
 # Each lid travels over the cornea along a curved surface
 for sign in [-1,1]:
  verts=[];polys=[]
  for k in range(7):
   for j in range(25):
    u=j/12-1;v=k/6
    verts.append((.043*u,-.040*m.sqrt(max(0,1-u*u))*(1-v*v),sign*(.023*(1-u*u)+.018*v)))
    h=25*k+j
    if j*k:polys.append((h-26,h-25,h,h-1))
  geo=b.data.meshes.new('Lid');geo.from_pydata(verts,[],polys)
  lid=obj(geo,(0,0,0),ink,socket)
  for f in geo.polygons:f.use_smooth=True
  lid.shape_key_add(name='Rest')
  closed=lid.shape_key_add(name='Blink');raised=lid.shape_key_add(name='Startle')
  for h,v in enumerate(verts):
   d=(1-(v[0]/.043)**2)*(1-(h//25)/6)
   closed.data[h].co.z-=sign*.024*d
   raised.data[h].co.z+=sign*.009*d
  lids.append((closed,raised))
 brow=ball((s*.104,-.22,.066),(.048,.013,.009),ink,head,1300)
 brow.rotation_euler.z=s*.37;brows.append(brow)
nose=ball((0,-.316,-.054),(.053,.028,.03),material("nose",(.018,.014,.012),0,.38),head)
for v in nose.data.vertices:v.co.x*=1+.36*v.co.z
for s in [-1,1]:ball((s*.022,-.341,-.058),(.011,.004,.006),ink,head)
# Curved lip contour anchored to the muzzle and opening into a recessed mouth
lip=[];pts=[];polys=[]
for j in range(33):
 u=(j-16)/16;x=u*.079;z=-.49+.045*u*u
 v=sculpt((x/.263,-m.sqrt(1-(x/.263)**2-z*z),z))
 for k in range(3):
  pts.append((v.x,v.y-.010+k*.004,v.z-.003*k-.013*u*u))
  h=j*3+k
  if j*k:polys.append((h-4,h-3,h,h-1))
geo=b.data.meshes.new('Lip line');geo.from_pydata(pts,[],polys)
mouth=obj(geo,(0,0,0),ink,head)
mouth.shape_key_add(name="Rest")
opening=mouth.shape_key_add(name="Open");grin=mouth.shape_key_add(name="Smile")
for h,(x,y,z) in enumerate(pts):
 d=(1-(x/.085)**2)
 opening.data[h].co.z-=.015*(h%3)*d
 grin.data[h].co.z+=.025*(1-d)
 grin.data[h].co.y-=.02*(1-d)
# 3-link arm skin. Solve a two-bone chain at a deterministic keyboard or chin target.
def solve(s,t):
 lift=(ease((t-4.91)/1.41)-ease((t-7.38)/1.3)) if s<0 else 0
 cheer=(ease((t-9.4)/.69)-ease((t-10.36)/.92)) if s<0 else 0
 prep=ease((t-4.0)/.52)-ease((t-6.2)/.8)
 S=V((s*.278,-.047,1.044+.014*prep))
 W=V((s*.164,-.484,.841+.003*m.sin(5*t)*(1-ease((t-2.2)/.2))))
 W=W.lerp(V((-.086,-.364,1.036)),lift).lerp(V((-.245,-.4,1.039)),cheer)
 W.y-=.068*m.sin(m.pi*lift)
 N=(W-S).normalized()
 pole=V((s*.52,0,-1));perp=(pole-N* N.dot(pole)).normalized()
 L=(W-S).length
 A=(L*L+.293**2-.315**2)/(2*L)
 E=S+N*A+perp*m.sqrt(max(.00001,.293**2-A*A))
 D=V((-s*.19,-.977,-.126)).lerp(V((.41,.33,.87)),lift).lerp(V((.16,-.15,.98)),cheer)
 D.y-=.35*m.sin(m.pi*lift)
 return S,E,W,W+D.normalized()*.155
def axis(a,c):
 y=(c-a).normalized();z=V((1,0,0)).cross(y).normalized();x=y.cross(z)
 return Matrix((x,y,z)).transposed().to_4x4()
arm=b.data.armatures.new("Merchant armature")
skeleton=b.data.objects.new("Paw IK bake",arm);sc.collection.objects.link(skeleton)
b.context.view_layer.objects.active=skeleton
b.ops.object.mode_set(mode="EDIT")
for s in [-1,1]:
 rest=solve(s,0)
 for j in range(3):
  bone=arm.edit_bones.new(str(s)+":"+str(j));bone.head=rest[j];bone.tail=rest[j+1]
b.ops.object.mode_set(mode="OBJECT")
fingers=[]
for s in [-1,1]:
 rest=solve(s,0)
 nodes=[];faces=[];weights=[];mats=[]
 for q in range(49):
  v=q/16;j=min(int(v),2);u=v-j
  center=rest[j].lerp(rest[j+1],u)
  basis=axis(rest[j],rest[j+1]).to_3x3()
  radius=(.112-.025*v if v<1 else .085-.012*(v-1) if v<2 else .073+.009*m.sin(u*m.pi))
  if v<.2:radius*=.65+v*1.75
  if v>2.64:radius*=m.sqrt(max(.01,1-((v-2.64)/.36)**2))
  for k in range(32):
   a=k*m.pi/16
   p=center+basis@V((radius*m.sin(a),0,radius*m.cos(a)*(1-.34*ease((v-1.35)/.64))))
   nodes.append(p);weights.append(v)
   h=q*32+k;l=q*32+(k+1)%32
   if q:faces.append((h-32,l-32,l,h));mats.append(int(v<.81))
 mesh=b.data.meshes.new("Continuous shoulder elbow wrist")
 mesh.from_pydata(nodes,[],faces)
 skin=obj(mesh,(0,0,0),ink);mesh.materials.append(polo);mesh.polygons.foreach_set("material_index",mats)
 for f in mesh.polygons:f.use_smooth=True
 groups=[skin.vertex_groups.new(name=str(s)+":"+str(j)) for j in range(3)]
 for k,v in enumerate(weights):
  a=ease((v-.75)/.50);d=ease((v-1.72)/.56)
  for g,w in zip(groups,[1-a,a-d,d]):
   if w>0:g.add([k],w,'REPLACE')
 mod=skin.modifiers.new("Weighted deformation","ARMATURE");mod.object=skeleton;mod.use_deform_preserve_volume=True
 mod=skin.modifiers.new("Elbow smoothing","SUBSURF");mod.render_levels=2
 ball(rest[0],(.117,.135,.124),polo)
 # Guard hairs bound to the same deform groups as the forearm
 hair=[];tufts=[];part=[]
 for index in range(17000):
  ring=random.randrange(14,46);k=random.randrange(32)
  p=V(nodes[ring*32+k]).lerp(V(nodes[ring*32+(k+1)%32]),random.random())
  p=p.lerp(nodes[(ring+1)*32+k],random.random())
  u=ring/16;segment=int(u)
  center=rest[segment].lerp(rest[segment+1],u-segment)
  n=(p-center).normalized()
  tangent=(rest[segment+1]-rest[segment]).normalized()
  side=n.cross(tangent)*.00068
  hair.extend([p-side,p+side,p+n*.008+tangent*random.uniform(.004,.019)])
  tufts.append((index*3,index*3+1,index*3+2))
  part.append(u)
 fleece=b.data.meshes.new("Arm coat");fleece.from_pydata(hair,[],tufts)
 hide=obj(fleece,(0,0,0),ink)
 groups=[hide.vertex_groups.new(name=str(s)+":"+str(j)) for j in range(3)]
 for index,u in enumerate(part):
  a=ease((u-.75)/.5);d=ease((u-1.72)/.56)
  for group,w in zip(groups,[1-a,a-d,d]):
   if w:group.add([index*3,index*3+1,index*3+2],w,'REPLACE')
 mod=hide.modifiers.new("Skin binding","ARMATURE");mod.object=skeleton;mod.use_deform_preserve_volume=True
 for k in range(4):
  f=ball((0,0,0),(.019,.049,.02),ink,None,1100);fingers.append((s,k,f))
def key(o,*names):
 for name in names:o.keyframe_insert(data_path=name,frame=frame)
def animate(t):
 shock=ease((t-4.54)/.26)-ease((t-5.32)/.65)
 worry=ease((t-5.17)/1.14)-ease((t-6.76)/1.06)
 hope=ease((t-6.9)/.95)-ease((t-8.2)/.6)
 relief=ease((t-9)/.93)
 breath=m.sin(t*2.45)
 head.location=(.014*m.sin(t*1.8),-.126+.032*shock-.012*worry,1.42+.005*breath+.025*shock-.016*worry+.019*relief)
 head.rotation_euler=(.34-.175*shock-.199*worry-.12*hope-.21*relief+.022*breath,-.205*worry+.071*hope,.017*m.sin(t*3.4)-.145*worry-.062*relief)
 key(head,'location','rotation_euler')
 body.scale.z=1+.004*breath+.009*shock-.007*relief;key(body,'scale')
 collar.location.z=.004*m.sin(t*2.45-.34)+.006*shock;key(collar,'location')
 blink=max(0,max(1-abs(t-k)/.13 for k in [1.12,4.36,6.87,8.6,10.3]))
 for i,s in enumerate([-1,1]):
  eyes[i].rotation_euler=(.23+.13*shock-.21*worry+.05*m.sin(5*t),0,-s*.29+.14*worry+.032*m.sin(8*t))
  key(eyes[i],'rotation_euler')
  ears[i].rotation_euler.y=s*(.23*shock+.05*m.sin(14*t)*shock-.12*worry)
  key(ears[i],'rotation_euler')
  brows[i].rotation_euler.y=s*(.3*worry-.12*relief)
  brows[i].location.z=.064+.015*shock+.008*hope+s*.006*worry
  key(brows[i],'location','rotation_euler')
  chain=solve(s,t)
  for j in range(3):
   bone=skeleton.pose.bones[str(s)+":"+str(j)]
   mat=axis(chain[j],chain[j+1])@axis(solve(s,0)[j],solve(s,0)[j+1]).inverted()@bone.bone.matrix_local
   mat.translation=chain[j];bone.matrix=mat
   key(bone,'location','rotation_quaternion')
  for sign,k,f in fingers:
   if sign!=s:continue
   basis=axis(chain[2],chain[3]).to_3x3()
   tap=max(0,m.sin(12*t+2*k+s))*(1-ease((t-2.6)/.34))
   f.location=chain[2]+basis@V(((k-1.5)*.032,.14+.009*m.cos(k-1.5),.012-.009*tap))
   f.rotation_euler=basis.to_euler();key(f,'location','rotation_euler')
 for closed,raised in lids:
  closed.value=min(1,blink+.29*relief);raised.value=shock*.98+.2*hope
  key(closed,'value');key(raised,'value')
 for item,val in ((jaw,shock),(opening,shock+.21*relief),(smile,hope*.58+relief),(grin,hope*.58+relief)):
  item.value=val;key(item,'value')
 for o,show in [(pending,t<2.9),(failed,t>=2.9),(note,t>=2.9)]:
  o.hide_render=not show;key(o,'hide_render')
 # Continuous arc from just behind the near shoulder along the left of the desk.
 a=ease(t/2.75);r=ease((t-3.26)/1.8)
 start=V((-.81,.38,1.59)).lerp(V((-.34,-.156,1.265)),a)
 camera=start.lerp(V((-.89,-2.45,1.515)),r)
 camera.x-=.73*m.sin(m.pi*r)
 target=V((0,-.54,1.013)).lerp(V((0,-.785,.916)),a).lerp(V((0,-.165,1.371)),r)
 cam.location=camera;aim(cam,target)
 cam.data.lens=34+9*a+27*r
 cam.data.dof.focus_distance=(target-camera).length-.199*r
 key(cam,"location","rotation_euler");key(cam.data,"lens");key(cam.data.dof,"focus_distance")
sc.frame_end=145
for frame in range(1,146):animate((frame-1)/12)
sc.frame_set(1)
if mode not in ('pilot','check'):b.ops.wm.save_as_mainfile(filepath=str(out/'merchant-v9.blend'),compress=True)
frames=[61,80,97,126,49,21] if mode in ('pilot','check') else [61,80,96]+[i for i in range(1,97) if i not in (61,80,96)]
for frame in frames:
 sc.frame_set(frame)
 sc.render.filepath=str(out/f"{mode}{frame:03d}.png")
 b.ops.render.render(write_still=True)
