import * as T from "three";
import { RoundedBoxGeometry } from "three/examples/jsm/geometries/RoundedBoxGeometry.js";

// One orthographic scene, dimensions in board units. A diverted payment rejoins the upper rail only after capture.
export function network(canvas: HTMLCanvasElement) {
  const renderer = new T.WebGLRenderer({ canvas, alpha: true, antialias: true, powerPreference: "low-power" });
  const scene = new T.Scene(),
    cam = new T.OrthographicCamera(-5, 5, 4, -4, 0.1, 70);
  const board = new T.Group();
  scene.add(board);
  const vec = (x: number, y: number, z: number) => new T.Vector3(x, y, z);
  scene.add(new T.HemisphereLight(0xe5faff, 0x3354c4, 2));
  for (const [x, y, z, color, power] of [
    [-4, 7, 3, 0xffffff, 3],
    [4, 1, -6, 0x588aff, 5],
    [1, -3, 4, 0x36ecff, 3],
  ]) {
    const l = new T.DirectionalLight(color, power);
    l.position.set(x, y, z);
    scene.add(l);
  }
  const material = (color: number, opacity = 1) =>
    new T.MeshStandardMaterial({
      color,
      metalness: 0.54,
      roughness: 0.26,
      transparent: opacity < 1,
      opacity,
      depthWrite: opacity === 1,
    });
  const glow = (color: number, opacity = 1) => new T.MeshBasicMaterial({ color, transparent: true, opacity });
  const ice = glow(0x8ceaff),
    base = material(0x112c64),
    edge = glow(0x9a82ff),
    glass = () => material(0x632be6, 0.67);
  function box(
    x: number,
    y: number,
    z: number,
    w: number,
    h: number,
    d: number,
    m: T.MeshStandardMaterial | T.MeshBasicMaterial,
    r = 0.07,
  ) {
    const b = new T.Mesh(new RoundedBoxGeometry(w, h, d, 3, r), m);
    b.position.set(x, y, z);
    board.add(b);
    return b;
  }
  const paths: T.CatmullRomCurve3[] = [];
  function trace(points: T.Vector3[], m: T.Material, r = 0.013) {
    const curve = new T.CatmullRomCurve3(points, false, "catmullrom", 0.28);
    board.add(new T.Mesh(new T.TubeGeometry(curve, 58, r, 6, false), m));
    return curve;
  }
  const grid = new T.GridHelper(22, 44, 0x604389, 0x604389);
  grid.material.transparent = true;
  grid.material.opacity = 0.32;
  grid.position.y = -0.88;
  board.add(grid);
  for (let i = -4; i <= 4; i++) {
    const d = i * 0.33;
    paths.push(
      trace(
        [
          vec(-9, -0.48, 2 + d),
          vec(-4, -0.48, 2 + d),
          vec(-2.3, -0.48, d),
          vec(2.3, -0.48, d),
          vec(4, -0.48, -2 + d),
          vec(9, -0.48, -2 + d),
        ],
        glow(i % 2 ? 0x78baff : 0x487eff, 0.5),
        0.009,
      ),
    );
  }
  for (const [x, z] of [
    [-3, 1.2],
    [3, -1.2],
    [-2.65, -2.45],
    [2.65, 2.45],
  ]) {
    box(x, -0.52, z, 1.28, 0.38, 1.28, base);
    box(x, -0.31, z, 1.22, 0.045, 1.22, edge);
    box(x, -0.2, z, 1.2, 0.18, 1.2, glass());
    for (let j = -1; j <= 1; j++) box(x + j * 0.22, -0.095, z, 0.09, 0.032, 0.47, ice);
    trace([vec(x, -0.42, z), vec(x * 0.6, -0.42, z), vec(0, -0.42, 0)], edge);
  }
  const layers: T.Mesh<T.BufferGeometry, T.MeshStandardMaterial | T.MeshBasicMaterial>[] = [];
  for (let i = 0; i < 4; i++) {
    const y = -0.36 + i * 0.43;
    layers.push(box(0, y, 0, 2.56, 0.26, 2.56, i === 3 ? material(0x1a54d7) : glass(), 0.12));
    box(0, y - 0.125, 0, 2.49, 0.04, 2.49, i === 3 ? ice : edge);
  }
  const mark = glow(0xe2fbff);
  for (const x of [-0.46, 0.46]) box(x, 1.09, 0, 0.21, 0.045, 1.22, mark).rotation.y = -0.18;
  box(0, 1.09, 0, 0.21, 0.045, 1.38, mark).rotation.y = 0.57;
  const route = trace(
    [
      vec(-4, 0.2, 1.6),
      vec(-3, 0.2, 1.2),
      vec(-2, 0.2, 1.2),
      vec(-1.58, 1.46, 0),
      vec(1.56, 1.46, 0),
      vec(2, 0.2, -1.2),
      vec(3, 0.2, -1.2),
      vec(4, 0.2, -1.6),
    ],
    glow(0x9ddfff, 0.46),
    0.017,
  );
  const beacon = glow(0xffac4d);
  const token = new T.Mesh(new T.SphereGeometry(0.15, 24, 16), beacon);
  board.add(token);
  const shell = new T.Mesh(new T.SphereGeometry(0.29, 24, 16), glow(0xffab4a, 0.23));
  token.add(shell);
  const sparks = new T.InstancedMesh(new T.SphereGeometry(0.032, 8, 6), ice, 36);
  board.add(sparks);
  const matrix = new T.Matrix4();
  let width = 0,
    height = 0;
  return {
    draw(p: number, time: number) {
      if (width !== canvas.clientWidth || height !== canvas.clientHeight) {
        width = canvas.clientWidth;
        height = canvas.clientHeight;
        if (!width || !height) return;
        renderer.setPixelRatio(Math.min(devicePixelRatio, width < 560 ? 1.25 : 1.65));
        renderer.setSize(width, height, false);
      }
      const a = width / height,
        half = Math.max(3.15, 4.75 / a) - 0.56 * Math.sin((p * Math.PI) / 6);
      cam.top = half;
      cam.bottom = -half;
      cam.left = -half * a;
      cam.right = half * a;
      cam.position.set(6 - 1.6 * Math.sin(p * 0.8), 7 + 0.75 * p, 10);
      cam.lookAt(0, 0.18, 0);
      cam.updateProjectionMatrix();
      route.getPointAt(0.1 + p * 0.133, token.position);
      beacon.color.setHex(p >= 5 ? 0x52ffbd : p < 2 ? 0xffb157 : 0x93e3ff);
      shell.material.color.copy(beacon.color);
      shell.scale.setScalar(0.96 + 0.13 * Math.sin(time * 3));
      layers.forEach((b, i) => {
        b.material.color.setHex(i === Math.floor(p) % 4 ? 0x9f72ff : 0x592de8);
      });
      for (let i = 0; i < sparks.count; i++) {
        const v = paths[i % 9].getPointAt((time * 0.068 + i * 0.381966) % 1);
        sparks.setMatrixAt(i, matrix.makeTranslation(v.x, v.y, v.z));
      }
      sparks.instanceMatrix.needsUpdate = true;
      renderer.render(scene, cam);
    },
    dispose() {
      const owned = new Set<T.Material | T.BufferGeometry>();
      scene.traverse((o) => {
        if (o instanceof T.Mesh || o instanceof T.GridHelper) {
          owned.add(o.geometry);
          owned.add(o.material);
          if (o instanceof T.InstancedMesh) o.dispose();
        }
      });
      owned.forEach((x) => x.dispose());
      renderer.dispose();
    },
  };
}
