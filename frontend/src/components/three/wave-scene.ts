import {
  ACESFilmicToneMapping,
  Color,
  CylinderGeometry,
  DirectionalLight,
  Group,
  HemisphereLight,
  InstancedMesh,
  Matrix4,
  Mesh,
  MeshStandardMaterial,
  PCFShadowMap,
  PerspectiveCamera,
  PlaneGeometry,
  Scene,
  ShadowMaterial,
  SphereGeometry,
  WebGLRenderer,
} from "three";
import { waveShape, type SignalState } from "@/lib/wave-shape";

const RISE = 0.8; // seconds
const FILL = 0.6;
const REST_AT = 0.56; // where the raised stretch sits without a mouse
const TALL = 2.45;
const GREY = new Color("#dfe8e7");
const TEAL = new Color("#0f8379");

const clamp = (v: number) => Math.min(1, Math.max(0, v));
const easeOut = (t: number) => 1 - (1 - clamp(t)) ** 4;
const smooth = (t: number) => clamp(t) ** 2 * (3 - 2 * clamp(t));

export interface WaveScene {
  setState(state: SignalState): void;
  /** Pointer position over the stage from 0 to 1, or null when it left */
  point(x: number | null, y?: number): void;
  setVisible(visible: boolean): void;
  resize(): void;
  dispose(): void;
}

/** Rounded bars standing on the panel. Draws only while something moves. Throws when WebGL isn't available. */
export function createWaveScene(canvas: HTMLCanvasElement, still: boolean, onReady: () => void, onLost: () => void): WaveScene {
  const renderer = new WebGLRenderer({ canvas, alpha: true, antialias: true, powerPreference: "low-power" });
  renderer.toneMapping = ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.15;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = PCFShadowMap;

  const scene = new Scene();
  const camera = new PerspectiveCamera(24, 1, 1, 60);
  const wave = new Group();
  scene.add(wave, new HemisphereLight("#ffffff", "#c3d2d0", 1.7));

  // Top left and a little behind, so shadows fall down and to the right like every shadow in the app
  const sun = new DirectionalLight("#ffffff", 2.6);
  sun.position.set(-6, 9, -4.5);
  sun.castShadow = true;
  sun.shadow.mapSize.set(2048, 2048);
  sun.shadow.radius = 6;
  sun.shadow.bias = -0.0006;
  sun.shadow.normalBias = 0.02;
  scene.add(sun);

  const front = new DirectionalLight("#ffffff", 1.9); // keeps the side facing you bright
  front.position.set(-6, 4, 9);
  scene.add(front);

  // Only the shadows of the floor are drawn, so the bars stand on the panel itself
  const floor = new Mesh(new PlaneGeometry(60, 30), new ShadowMaterial({ color: "#12211f", opacity: 0.24 }));
  floor.rotation.x = -Math.PI / 2;
  floor.receiveShadow = true;
  scene.add(floor);

  const material = new MeshStandardMaterial({ roughness: 0.38, metalness: 0.04 });
  const bodyShape = new CylinderGeometry(1, 1, 1, 20, 1, true).translate(0, 0.5, 0);
  const capShape = new SphereGeometry(1, 20, 10, 0, Math.PI * 2, 0, Math.PI / 2);
  let bodies: InstancedMesh | null = null;
  let caps: InstancedMesh | null = null;
  let shape: number[] = [];
  let spacing = 0;

  let state: SignalState = "idle";
  let visible = true;
  let frame = 0;
  let last = 0;
  let age = still ? RISE : 0; // seconds since the entrance began
  let clock = 0;
  let filled = 0; // 0 none, 1 all teal
  let ripple = 0; // 0 none, 1 full
  let near = REST_AT;
  let nearTarget = REST_AT;
  let tilt = 0;
  let tiltTarget = 0;
  let lean = 0;
  let leanTarget = 0;

  const matrix = new Matrix4();
  const color = new Color();

  function build(count: number, width: number) {
    for (const mesh of [bodies, caps]) {
      if (mesh) {
        wave.remove(mesh);
        mesh.dispose();
      }
    }
    shape = waveShape(count);
    spacing = width / count;
    bodies = new InstancedMesh(bodyShape, material, count);
    caps = new InstancedMesh(capShape, material, count);
    for (const mesh of [bodies, caps]) {
      mesh.castShadow = mesh.receiveShadow = true;
      mesh.frustumCulled = false;
      wave.add(mesh);
    }
  }

  function draw() {
    const count = shape.length;
    const radius = spacing * 0.36;
    for (let i = 0; i < count; i++) {
      const t = i / (count - 1);
      const rise = easeOut((age - Math.abs(t - 0.5) * 0.6) / (RISE - 0.3));
      const close = Math.exp(-(((t - near) / 0.09) ** 2)) * (1 - ripple);
      const wobble = 1 - ripple * 0.32 * (1 + Math.sin(clock * 7 - t * 26));
      const height = Math.max(0.02, (shape[i] * wobble * (1 + 0.22 * close) + 0.08 * close) * TALL * rise);
      const x = (i - (count - 1) / 2) * spacing;
      matrix.makeScale(radius, height, radius).setPosition(x, 0, 0);
      bodies!.setMatrixAt(i, matrix);
      matrix.makeScale(radius, radius, radius).setPosition(x, height, 0);
      caps!.setMatrixAt(i, matrix);
      const crest = ripple * smooth(0.5 + 0.5 * Math.sin(clock * 7 - t * 26));
      const sweep = smooth((filled * 1.12 - t) / 0.12);
      color.copy(GREY).lerp(TEAL, Math.max(sweep, smooth((close - 0.25) / 0.4), crest));
      bodies!.setColorAt(i, color);
      caps!.setColorAt(i, color);
    }
    for (const mesh of [bodies!, caps!]) {
      mesh.instanceMatrix.needsUpdate = true;
      mesh.instanceColor!.needsUpdate = true;
    }
    wave.rotation.y = lean;
    camera.position.y = 5.4 + tilt;
    camera.lookAt(0, 1.02, 0.35);
    renderer.render(scene, camera);
  }

  /** Move everything towards its target. Returns whether anything still has to move. */
  function step(seconds: number): boolean {
    const towards = (from: number, to: number, speed: number) =>
      still || Math.abs(to - from) < 0.0008 ? to : from + (to - from) * (1 - Math.exp(-seconds * speed));
    clock += seconds;
    age += seconds;
    ripple = towards(ripple, state === "working" && !still ? 1 : 0, 6);
    filled = state === "done" ? (still ? 1 : Math.min(1, filled + seconds / FILL)) : towards(filled, state === "working" && still ? 1 : 0, 6);
    near = towards(near, nearTarget, 7);
    lean = towards(lean, leanTarget, 5);
    tilt = towards(tilt, tiltTarget, 5);
    return (
      age < RISE + 0.1 || ripple > 0 || (state === "done" ? filled < 1 : filled > 0) ||
      near !== nearTarget || lean !== leanTarget || tilt !== tiltTarget
    );
  }

  function tick(now: number) {
    frame = 0;
    const seconds = last ? Math.min(0.05, (now - last) / 1000) : 1 / 60;
    last = now;
    const more = step(seconds);
    draw();
    if (more && visible) frame = requestAnimationFrame(tick);
    else last = 0;
  }
  function wake() {
    if (!frame && visible && shape.length) frame = requestAnimationFrame(tick);
  }

  function resize() {
    const { clientWidth: width, clientHeight: height } = canvas;
    if (!width || !height) return;
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 1.75));
    renderer.setSize(width, height, false);
    camera.aspect = width / height;
    camera.position.set(0, 5.4, 12.6);
    camera.updateProjectionMatrix();
    // As wide as the camera sees at the bars, less a margin for leaning
    const reach = 2 * Math.hypot(12.6, 4.6) * Math.tan((camera.fov * Math.PI) / 360) * camera.aspect * 0.93;
    build(Math.round(Math.min(64, Math.max(22, width / 18))), reach);
    const half = reach / 2 + 2;
    Object.assign(sun.shadow.camera, { left: -half, right: half, top: half * 0.75, bottom: -half * 0.75, near: 0.5, far: 40 + half });
    sun.shadow.camera.updateProjectionMatrix();
    sun.shadow.needsUpdate = true;
    wake();
  }

  const lost = (e: Event) => {
    e.preventDefault();
    onLost();
  };
  canvas.addEventListener("webglcontextlost", lost);

  resize();
  if (shape.length) {
    step(0);
    draw(); // the first picture is ready before it is shown
  }
  onReady();
  wake();

  return {
    setState(next) {
      if (next === state) return;
      if (next === "done" && state !== "done") filled = 0;
      state = next;
      wake();
    },
    point(x, y = 0.5) {
      if (still) return;
      nearTarget = x ?? REST_AT;
      leanTarget = x === null ? 0 : (x - 0.5) * 0.14;
      tiltTarget = x === null ? 0 : (0.5 - y) * 1.1;
      wake();
    },
    setVisible(next) {
      visible = next;
      if (next) wake();
      else {
        cancelAnimationFrame(frame);
        frame = last = 0;
      }
    },
    resize,
    dispose() {
      visible = false;
      cancelAnimationFrame(frame);
      canvas.removeEventListener("webglcontextlost", lost);
      for (const item of [bodyShape, capShape, material, floor.geometry, floor.material as ShadowMaterial]) item.dispose();
      bodies?.dispose();
      caps?.dispose();
      renderer.dispose();
    },
  };
}
