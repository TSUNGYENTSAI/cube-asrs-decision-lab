import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import type { Config, Snapshot, Pose } from "./evidence";

/** The robot rides above the highest carried bin, whose gripper is at 5. */
const RAIL_Z = 5.08;

export type Scene = Pick<Snapshot, "stacks" | "robot" | "ws">;

function label(text: string, color = "#365171") {
  const c = document.createElement("canvas");
  c.width = 128;
  c.height = 48;
  const ctx = c.getContext("2d")!;
  ctx.fillStyle = "rgba(255,255,255,0.94)";
  ctx.fillRect(0, 0, 128, 48);
  ctx.fillStyle = color;
  ctx.font = "bold 28px system-ui";
  ctx.textAlign = "center";
  ctx.fillText(text, 64, 34);
  const sprite = new THREE.Sprite(
    new THREE.SpriteMaterial({
      map: new THREE.CanvasTexture(c),
      depthTest: false,
      transparent: true,
      opacity: 0.4,
    }),
  );
  sprite.scale.set(0.58, 0.22, 1);
  sprite.renderOrder = 5;
  return sprite;
}
export class Viewer {
  scene = new THREE.Scene();
  camera = new THREE.PerspectiveCamera(40, 1, 0.1, 100);
  renderer: THREE.WebGLRenderer;
  controls: OrbitControls;
  bins = new Map<string, THREE.Mesh>();
  robot = new THREE.Group();
  gripper = new THREE.Group();
  cable: THREE.Line;
  observer: ResizeObserver;
  config: Config;
  cutaway = 4;
  selected = "B00";
  pinSelected = false;
  snapshot: Scene;
  pose: Pose;
  container: HTMLElement;
  constructor(
    container: HTMLElement,
    config: Config,
    snapshot: Scene,
    select: (id: string) => void,
  ) {
    this.container = container;
    this.config = config;
    this.snapshot = snapshot;
    this.pose = snapshot.robot;
    this.renderer = new THREE.WebGLRenderer({
      antialias: true,
      preserveDrawingBuffer: true,
    });
    this.renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
    container.append(this.renderer.domElement);
    this.scene.background = new THREE.Color("#f0f5fc");
    this.camera.up.set(0, 0, 1);
    this.camera.position.set(8, -10, 9);
    this.controls = new OrbitControls(this.camera, this.renderer.domElement);
    this.controls.target.set(1, 0.5, 2.2);
    this.controls.enableDamping = true;
    this.controls.maxPolarAngle = Math.PI * 0.49;
    this.scene.add(new THREE.HemisphereLight(0xffffff, 0xb9c9e0, 2.8));
    const sun = new THREE.DirectionalLight(0xffffff, 3);
    sun.position.set(3, -4, 9);
    this.scene.add(sun);
    const floor = new THREE.Mesh(
      new THREE.PlaneGeometry(12, 12),
      new THREE.MeshStandardMaterial({ color: "#e5edf8", roughness: 1 }),
    );
    floor.position.set(1, 1, -0.08);
    this.scene.add(floor);
    const grid = new THREE.GridHelper(10, 10, 0xc0cfe2, 0xd7e1ee);
    grid.rotation.x = Math.PI / 2;
    grid.position.set(1, 1, -0.065);
    this.scene.add(grid);
    const railMaterial = new THREE.MeshStandardMaterial({
      color: "#9bacbf",
      metalness: 0.5,
      roughness: 0.4,
    });
    for (const [name, s] of Object.entries(config.stacks)) {
      const base = new THREE.Mesh(
        new THREE.BoxGeometry(0.95, 0.95, 0.08),
        railMaterial,
      );
      base.position.set(
        ...([s.xy[0], s.xy[1], -0.02] as [number, number, number]),
      );
      this.scene.add(base);
      const sign = label(name);
      sign.position.set(s.xy[0], s.xy[1] - 0.39, 0.07);
      this.scene.add(sign);
      for (const id of s.bins) {
        const bin = new THREE.Mesh(
          new THREE.BoxGeometry(0.83, 0.83, 0.82),
          new THREE.MeshStandardMaterial({
            color: 0x78a8df,
            roughness: 0.4,
            metalness: 0.08,
          }),
        );
        bin.userData.id = id;
        const edges = new THREE.LineSegments(
          new THREE.EdgesGeometry(bin.geometry),
          new THREE.LineBasicMaterial({ color: 0x4978ad }),
        );
        bin.add(edges);
        const text = label(id);
        text.position.set(0, -0.22, 0.25);
        bin.add(text);
        this.bins.set(id, bin);
        this.scene.add(bin);
      }
    }
    // Top rails: original abstract geometry; no commercial CAD.
    for (let n = 0; n < 4; n++) {
      for (let axis = 0; axis < 2; axis++) {
        const rail = new THREE.Mesh(
          new THREE.BoxGeometry(
            axis === 0 ? 3.2 : 0.035,
            axis === 0 ? 0.035 : 3.2,
            0.045,
          ),
          railMaterial,
        );
        rail.position.set(
          axis === 0 ? 1 : n - 0.5,
          axis === 0 ? n - 0.5 : 1,
          RAIL_Z,
        );
        rail.userData.rail = true;
        this.scene.add(rail);
      }
    }
    const dockRail = new THREE.Mesh(
      new THREE.BoxGeometry(0.065, 1.05, 0.045),
      railMaterial,
    );
    dockRail.position.set(1, -0.5, RAIL_Z);
    this.scene.add(dockRail);
    const ws = new THREE.Mesh(
      new THREE.BoxGeometry(0.98, 0.98, 0.2),
      new THREE.MeshStandardMaterial({ color: "#657b95" }),
    );
    ws.position.set(1, -1, -0.1);
    this.scene.add(ws);
    const wsLabel = label("W0", "#1b7459");
    wsLabel.position.set(1, -1.6, 0.1);
    this.scene.add(wsLabel);
    const body = new THREE.Mesh(
      new THREE.BoxGeometry(0.9, 0.85, 0.32),
      new THREE.MeshStandardMaterial({
        color: "#246cf5",
        metalness: 0.35,
        roughness: 0.25,
      }),
    );
    body.position.z = RAIL_Z + 0.2;
    this.robot.add(body);
    const marker = label("R0", "#236cf5");
    marker.position.z = RAIL_Z + 0.57;
    this.robot.add(marker);
    this.scene.add(this.robot);
    const jaw = new THREE.Mesh(
      new THREE.BoxGeometry(0.72, 0.72, 0.08),
      new THREE.MeshStandardMaterial({
        color: "#e5b642",
        metalness: 0.5,
        roughness: 0.25,
      }),
    );
    this.gripper.add(jaw);
    this.scene.add(this.gripper);
    this.cable = new THREE.Line(
      new THREE.BufferGeometry().setFromPoints([
        new THREE.Vector3(),
        new THREE.Vector3(),
      ]),
      new THREE.LineBasicMaterial({ color: 0x60788f }),
    );
    this.scene.add(this.cable);
    let start = [0, 0];
    this.renderer.domElement.addEventListener("pointerdown", (e) => {
      start = [e.clientX, e.clientY];
    });
    this.renderer.domElement.addEventListener("pointerup", (e) => {
      if (Math.hypot(e.clientX - start[0], e.clientY - start[1]) > 5) return;
      const rect = this.renderer.domElement.getBoundingClientRect();
      const ray = new THREE.Raycaster();
      ray.setFromCamera(
        new THREE.Vector2(
          ((e.clientX - rect.left) / rect.width) * 2 - 1,
          (-(e.clientY - rect.top) / rect.height) * 2 + 1,
        ),
        this.camera,
      );
      const hit = ray.intersectObjects(
        [...this.bins.values()].filter((m) => m.visible),
        false,
      )[0];
      if (hit) select(hit.object.userData.id);
    });
    this.observer = new ResizeObserver(() => this.resize());
    this.observer.observe(container);
    this.resize();
    this.update(snapshot, snapshot.robot);
    this.renderer.setAnimationLoop(() => {
      this.controls.update();
      this.renderer.render(this.scene, this.camera);
    });
  }
  dispose() {
    this.renderer.setAnimationLoop(null);
    this.observer.disconnect();
    this.controls.dispose();
    const geometries = new Set<THREE.BufferGeometry>(),
      materials = new Set<THREE.Material>(),
      textures = new Set<THREE.Texture>();
    this.scene.traverse((object) => {
      const mesh = object as THREE.Mesh;
      if (mesh.geometry) geometries.add(mesh.geometry);
      if (mesh.material)
        for (const material of Array.isArray(mesh.material)
          ? mesh.material
          : [mesh.material])
          materials.add(material);
    });
    for (const material of materials) {
      const map = (material as THREE.MeshStandardMaterial).map;
      if (map) textures.add(map);
      material.dispose();
    }
    for (const texture of textures) texture.dispose();
    for (const geometry of geometries) geometry.dispose();
    this.renderer.dispose();
    this.renderer.domElement.remove();
  }
  resize() {
    const { clientWidth: w, clientHeight: h } = this.container;
    if (!w || !h) return;
    this.renderer.setSize(w, h);
    this.camera.aspect = w / h;
    this.camera.updateProjectionMatrix();
  }
  update(snapshot: Scene, pose: Pose) {
    this.snapshot = snapshot;
    this.pose = pose;
    for (const m of this.bins.values()) m.visible = false;
    for (const [stack, bins] of Object.entries(snapshot.stacks)) {
      const xy = this.config.stacks[stack].xy;
      bins.forEach((id, k) => {
        const m = this.bins.get(id)!;
        m.position.set(xy[0], xy[1], k + 0.5);
        m.visible =
          k < this.cutaway || (this.pinSelected && id === this.selected);
      });
    }
    if (snapshot.ws) {
      const m = this.bins.get(snapshot.ws)!;
      m.visible = true;
      m.position.set(1, -1, 0.5);
    }
    if (snapshot.robot.cargo) {
      const m = this.bins.get(snapshot.robot.cargo)!;
      m.visible = true;
      m.position.set(pose.xy[0], pose.xy[1], pose.grip_z - 0.5);
    }
    for (const [id, m] of this.bins) {
      (m.material as THREE.MeshStandardMaterial).color.set(
        id === this.selected
          ? "#edb34e"
          : id === snapshot.robot.cargo
            ? "#40aa8e"
            : "#78a8df",
      );
    }
    this.robot.position.set(pose.xy[0], pose.xy[1], 0);
    this.gripper.position.set(pose.xy[0], pose.xy[1], pose.grip_z);
    this.cable.geometry.setFromPoints([
      new THREE.Vector3(pose.xy[0], pose.xy[1], RAIL_Z),
      new THREE.Vector3(pose.xy[0], pose.xy[1], pose.grip_z),
    ]);
    for (const o of this.scene.children)
      if (o.userData.rail) o.visible = this.cutaway === 4;
  }
  top() {
    this.camera.position.set(1, -0.01, 13);
    this.controls.target.set(1, 1, 0);
    this.controls.update();
    this.camera.updateMatrixWorld();
  }
  home() {
    this.camera.position.set(8, -10, 9);
    this.controls.target.set(1, 0.5, 2.2);
    this.controls.update();
  }
  projectBin(id: string) {
    const m = this.bins.get(id)!;
    const p = m.position.clone().project(this.camera);
    const rect = this.renderer.domElement.getBoundingClientRect();
    return {
      x: rect.left + ((p.x + 1) * rect.width) / 2,
      y: rect.top + ((1 - p.y) * rect.height) / 2,
      visible: m.visible,
    };
  }
}
