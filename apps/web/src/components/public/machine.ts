import * as T from "three";
import { RoomEnvironment } from "three/examples/jsm/environments/RoomEnvironment.js";
import { RoundedBoxGeometry } from "three/examples/jsm/geometries/RoundedBoxGeometry.js";
import { EffectComposer } from "three/examples/jsm/postprocessing/EffectComposer.js";
import { RenderPass } from "three/examples/jsm/postprocessing/RenderPass.js";
import { UnrealBloomPass } from "three/examples/jsm/postprocessing/UnrealBloomPass.js";
import { OutputPass } from "three/examples/jsm/postprocessing/OutputPass.js";

export function mount(host: HTMLElement, canvas: HTMLCanvasElement) {
  const small = matchMedia("(max-width:850px)").matches;
  const gl = canvas.getContext("webgl2", { alpha: true, antialias: !small });
  if (!gl) return () => {};
  const info = gl.getExtension("WEBGL_debug_renderer_info");
  const software =
    info &&
    /swiftshader|llvmpipe|software/i.test(
      gl.getParameter(info.UNMASKED_RENDERER_WEBGL),
    );
  const high =
    !software &&
    !small &&
    navigator.hardwareConcurrency >= 8 &&
    !!gl.getExtension("EXT_color_buffer_float");
  const renderer = new T.WebGLRenderer({
    canvas,
    context: gl,
    alpha: true,
    antialias: !small,
  });
  renderer.toneMapping = T.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.02;
  renderer.shadowMap.enabled = high;
  renderer.shadowMap.type = T.PCFSoftShadowMap;
  const scene = new T.Scene(),
    camera = new T.PerspectiveCamera(36, 1, 0.1, 60);
  const pm = new T.PMREMGenerator(renderer),
    room = new RoomEnvironment(),
    env = pm.fromScene(room, 0.035);
  room.dispose();
  pm.dispose();
  scene.environment = env.texture;
  scene.environmentIntensity = 0.65;
  const key = new T.DirectionalLight(0xffe6bf, 3.6);
  key.position.set(-3, 7, 2);
  key.castShadow = high;
  scene.add(key);
  const rim = new T.PointLight(0x66ffbc, 4);
  rim.position.set(1, 2, -2);
  scene.add(rim);
  const rig = new T.Group();
  scene.add(rig);
  const grain = new Uint8Array(128 * 128 * 4);
  for (let i = 0; i < grain.length; i += 4)
    grain.set(
      [128 + Math.sin(i * 12) * 9, 128 + Math.cos(i >> 9) * 14, 255, 255],
      i,
    );
  const normal = new T.DataTexture(grain, 128, 128);
  normal.needsUpdate = true;
  const alloy = (color: number, roughness: number) =>
    new T.MeshStandardMaterial({
      color,
      roughness,
      metalness: 0.86,
      normalMap: normal,
    });
  const bronze = alloy(0xd99958, 0.27),
    black = alloy(0x24342e, 0.36),
    silver = alloy(0xf5d69a, 0.21);
  const ink = new T.MeshStandardMaterial({ color: 0x102820, roughness: 0.4 });
  const glass = new T.MeshPhysicalMaterial({
    color: 0x87efcb,
    transparent: true,
    opacity: 0.13,
    metalness: 0.2,
    roughness: 0.12,
    depthWrite: false,
    side: T.DoubleSide,
  });
  const glow = new T.MeshStandardMaterial({
    color: 0x126846,
    emissive: 0x12efa0,
    emissiveIntensity: 2,
  });
  const amber = new T.MeshStandardMaterial({
    color: 0x914819,
    emissive: 0xff8b1b,
    emissiveIntensity: 2,
  });
  const tau = Math.PI * 2;
  function mesh(
    parent: T.Object3D,
    g: T.BufferGeometry,
    m: T.Material,
    x = 0,
    y = 0,
    z = 0,
  ) {
    const obj = new T.Mesh(g, m);
    obj.position.set(x, y, z);
    obj.receiveShadow = true;
    obj.castShadow = !m.transparent;
    parent.add(obj);
    return obj;
  }
  function disc(
    r: number,
    h: number,
    y: number,
    m: T.Material,
    parent: T.Object3D = rig,
  ) {
    return mesh(
      parent,
      new T.CylinderGeometry(r, r, h, high ? 80 : 48),
      m,
      0,
      y,
    );
  }
  function ring(
    r: number,
    w: number,
    y: number,
    m: T.Material,
    parent: T.Object3D = rig,
  ) {
    const obj = mesh(
      parent,
      new T.TorusGeometry(r, w, high ? 8 : 5, high ? 96 : 54),
      m,
      0,
      y,
    );
    obj.rotation.x = Math.PI / 2;
    return obj;
  }
  function box(
    parent: T.Object3D,
    w: number,
    h: number,
    d: number,
    m: T.Material,
    x: number,
    y: number,
    z: number,
  ) {
    return mesh(
      parent,
      high
        ? new RoundedBoxGeometry(w, h, d, 2, 0.045)
        : new T.BoxGeometry(w, h, d),
      m,
      x,
      y,
      z,
    );
  }
  function knurl(radius: number, y: number, n: number, m: T.Material) {
    const teeth = new T.InstancedMesh(
        new T.BoxGeometry(0.026, 0.15, 0.09),
        m,
        n,
      ),
      tmp = new T.Object3D();
    for (let i = 0; i < n; i++) {
      const a = (tau * i) / n;
      tmp.position.set(radius * Math.sin(a), y, radius * Math.cos(a));
      tmp.rotation.y = a;
      tmp.updateMatrix();
      teeth.setMatrixAt(i, tmp.matrix);
    }
    rig.add(teeth);
    return teeth;
  }
  disc(1.95, 0.38, -0.41, black);
  ring(1.91, 0.06, -0.56, bronze);
  ring(1.92, 0.035, -0.22, silver);
  knurl(1.95, -0.39, 144, bronze);
  disc(1.77, 0.21, -0.12, bronze);
  disc(1.67, 0.12, 0, ink);
  const dial = knurl(1.54, 0.075, 72, silver);
  ring(1.36, 0.016, 0.08, glow);
  ring(1.2, 0.04, 0.1, bronze);
  disc(1.02, 0.35, 0.22, black);
  ring(1, 0.055, 0.39, bronze);
  disc(0.93, 0.98, 0.9, glass);
  ring(0.93, 0.04, 1.39, silver);
  ring(0.84, 0.014, 1.4, glow);
  const valve = new T.Group();
  rig.add(valve);
  for (let i = 0; i < 6; i++) {
    const arc = mesh(
      valve,
      new T.TorusGeometry(1.13, 0.07, 10, 32, 0.78),
      bronze,
      0,
      0.65,
    );
    arc.rotation.order = "YXZ";
    arc.rotation.x = Math.PI / 2;
    arc.rotation.y = (i * tau) / 6;
  }
  const core = mesh(
    rig,
    new T.OctahedronGeometry(0.55),
    new T.MeshStandardMaterial({
      metalness: 0.58,
      roughness: 0.15,
      color: 0x15875e,
      flatShading: true,
    }),
    0,
    0.95,
  );
  const lines = new T.LineSegments(
    new T.EdgesGeometry(core.geometry),
    new T.LineBasicMaterial({ color: 0xffedbd }),
  );
  core.add(lines);
  const routes: T.CatmullRomCurve3[] = [];
  for (let i = 0; i < 3; i++) {
    const a = [-1.14, 0.17, 1.28][i],
      x = 3.22 * Math.sin(a),
      z = -3.22 * Math.cos(a);
    const node = new T.Group();
    rig.add(node);
    node.position.set(x, 0.05, z);
    node.rotation.y = -a * 0.27;
    disc(0.82, 0.2, 0, black, node);
    ring(0.79, 0.034, 0.1, bronze, node);
    ring(0.68, 0.012, 0.11, amber, node);
    const phone = i === 1,
      w = phone ? 0.66 : 1.34,
      h = phone ? 1.32 : 0.94;
    const display = new T.Group();
    node.add(display);
    display.position.y = 0.17 + h / 2;
    display.rotation.x = -0.24;
    box(display, w + 0.09, h + 0.09, 0.11, bronze, 0, 0, 0);
    box(display, w + 0.05, h + 0.05, 0.09, ink, 0, 0, 0.04);
    const paper = new T.MeshStandardMaterial({
      color: 0xffeacf,
      roughness: 0.89,
    });
    box(
      display,
      w - 0.07,
      h - 0.1,
      0.018,
      i === 2 ? paper : black,
      0,
      0,
      0.095,
    );
    for (let l = 0; l < 4; l++)
      box(
        display,
        (w - 0.24) * (l === 1 ? 0.6 : 1),
        l === 0 ? 0.088 : 0.036,
        0.02,
        l === 0 ? bronze : i === 2 ? ink : silver,
        l === 1 ? -0.2 * (w - 0.24) : 0,
        h * 0.29 - 0.13 * l,
        0.118,
      );
    box(display, w * 0.55, 0.115, 0.02, amber, 0, -h * 0.31, 0.12);
    if (!i) box(node, 1.46, 0.06, 0.79, silver, 0, 0.17, 0.33);
    const path = new T.CatmullRomCurve3([
      new T.Vector3(x, 0, z),
      new T.Vector3(x * 0.75, -0.06, z * 0.75),
      new T.Vector3(x * 0.61, -0.14, z * 0.61),
      new T.Vector3(x * 0.39, 0.13, z * 0.39),
    ]);
    routes.push(path);
    mesh(rig, new T.TubeGeometry(path, 32, 0.055, 8, false), bronze);
  }
  const count = small ? 54 : 144,
    positions = new Float32Array(count * 3);
  for (let i = 0; i < count; i++)
    routes[i % 3].getPointAt(i / count).toArray(positions, i * 3);
  const buffer = new T.BufferGeometry();
  buffer.setAttribute("position", new T.BufferAttribute(positions, 3));
  const sparks = new T.ShaderMaterial({
    uniforms: { phase: { value: 0 } },
    transparent: true,
    depthWrite: false,
    blending: T.AdditiveBlending,
    vertexShader:
      "uniform float phase;varying float v;void main(){v=pow(max(0.,cos(float(gl_VertexID)*.09-phase)),6.);gl_Position=projectionMatrix*modelViewMatrix*vec4(position+vec3(0.,.085,0.),1.);gl_PointSize=2.+6.*v;}",
    fragmentShader:
      "varying float v;void main(){gl_FragColor=vec4(1.,.67,.25,v*(1.-smoothstep(.12,.5,length(gl_PointCoord-.5))));}",
  });
  rig.add(new T.Points(buffer, sparks));
  const fade = document.createElement("canvas");
  fade.width = fade.height = 128;
  const ctx = fade.getContext("2d")!,
    grad = ctx.createRadialGradient(64, 64, 0, 64, 64, 64);
  grad.addColorStop(0, "white");
  grad.addColorStop(1, "black");
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, 128, 128);
  const mask = new T.CanvasTexture(fade);
  const shadow = mesh(
    rig,
    new T.PlaneGeometry(7, 6),
    new T.MeshBasicMaterial({
      alphaMap: mask,
      color: 0x000000,
      transparent: true,
      opacity: 0.92,
      depthWrite: false,
    }),
    0,
    -0.68,
  );
  shadow.rotation.x = -Math.PI / 2;
  const shaft = mesh(
    rig,
    new T.CylinderGeometry(0.48, 0.82, 2.3, 32, 1, true),
    new T.MeshBasicMaterial({
      color: 0x92ffd0,
      transparent: true,
      alphaMap: mask,
      opacity: 0.14,
      depthWrite: false,
      blending: T.AdditiveBlending,
    }),
    0,
    1.54,
  );
  shaft.rotation.y = Math.PI;
  const post = high ? new EffectComposer(renderer) : null;
  if (post) {
    post.addPass(new RenderPass(scene, camera));
    post.addPass(new UnrealBloomPass(new T.Vector2(256, 256), 0.25, 0.4, 1.05));
    post.addPass(new OutputPass());
  }
  let frame = 0,
    visible = false,
    progress = -1,
    target = 0,
    last = 0,
    slow = 0,
    quality = high;
  function draw(now: number) {
    frame = 0;
    if (!visible) return;
    progress =
      progress < 0 || Math.abs(target - progress) < 0.0002
        ? target
        : T.MathUtils.lerp(
            progress,
            target,
            1 - Math.exp(-Math.min(64, now - last) / 50),
          );
    const moving = progress !== target;
    if (
      software &&
      !small &&
      renderer.getPixelRatio() !== (moving ? 0.56 : 1)
    ) {
      renderer.setPixelRatio(moving ? 0.56 : 1);
    }
    const t = progress,
      angle = 0.58 * Math.sin(t * tau) - 0.12,
      zoom = Math.sin(Math.PI * t);
    const radius =
      Math.max(8.9, 12.7 / camera.aspect) * (1 - (small ? 0.18 : 0.29) * zoom);
    camera.position.set(
      radius * Math.sin(angle),
      radius * (0.69 + 0.12 * zoom),
      radius * Math.cos(angle),
    );
    camera.lookAt(0, 0.04 + 0.5 * zoom, -0.12);
    valve.rotation.y = t * 7;
    valve.position.y = 0.36 * Math.exp(-(((t - 0.68) * 11) ** 2));
    dial.rotation.y = -t * 4;
    core.rotation.set(0.32 + t * 2, t * 8, 0.16);
    glow.emissive.setHex(t > 0.92 ? 0x10ff82 : t > 0.16 ? 0xff9824 : 0x37e5bb);
    sparks.uniforms.phase.value = t * 44;
    if (quality && post) post.render();
    else renderer.render(scene, camera);
    host.dataset.ready = "true";
    canvas.dataset.position = t.toFixed(3);
    if (
      !software &&
      last &&
      now - last > 45 &&
      now - last < 250 &&
      ++slow === 6
    ) {
      quality = false;
      renderer.shadowMap.enabled = false;
      resize();
    }
    last = now;
    if (progress !== target) request();
  }
  function request() {
    if (visible && !frame) frame = requestAnimationFrame(draw);
  }
  function update() {
    const rect = host.getBoundingClientRect();
    target = T.MathUtils.clamp(
      (Math.min(canvas.getBoundingClientRect().top, 80) - rect.top) /
        Math.max(1, rect.height - Math.min(innerHeight - 80, rect.height)),
      0,
      1,
    );
    request();
  }
  function resize() {
    const w = canvas.clientWidth,
      h = canvas.clientHeight;
    if (!w || !h) return;
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
    renderer.setPixelRatio(
      Math.min(devicePixelRatio, quality ? 1.35 : slow >= 6 ? 0.78 : 1),
    );
    renderer.setSize(w, h, false);
    post?.setSize(w, h);
    update();
  }
  const io = new IntersectionObserver(([e]) => {
    visible = e.isIntersecting;
    update();
  });
  io.observe(host);
  const ro = new ResizeObserver(resize);
  ro.observe(canvas);
  resize();
  window.addEventListener("scroll", update, { passive: true });
  const lost = () => {
    visible = false;
    delete host.dataset.ready;
  };
  canvas.addEventListener("webglcontextlost", lost);
  return () => {
    io.disconnect();
    ro.disconnect();
    window.removeEventListener("scroll", update);
    canvas.removeEventListener("webglcontextlost", lost);
    cancelAnimationFrame(frame);
    scene.traverse((o) => {
      if (o instanceof T.Mesh || o instanceof T.Line || o instanceof T.Points) {
        o.geometry.dispose();
        o.material.dispose();
        if (o instanceof T.InstancedMesh) o.dispose();
      }
    });
    normal.dispose();
    mask.dispose();
    key.shadow.dispose();
    env.dispose();
    post?.passes.forEach((p) => p.dispose());
    post?.dispose();
    renderer.dispose();
  };
}
