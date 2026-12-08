import * as THREE from 'three';
import type { Pedestrian } from './Pedestrian';

export interface StreetResources {
  worldScene: THREE.Scene;
  streetRoot: THREE.Group;
  backdrop: THREE.Mesh;
  humanRoot: THREE.Group;
  cartoonRoot: THREE.Group;
  humanMeshes: Map<string, THREE.Object3D>;
  cartoonMeshes: Map<string, THREE.Object3D>;
  dispose: () => void;
}

export const PLATE_DISTANCE = 16;
export const ACTOR_DISTANCE = 15.15;

export async function buildStreet(loader: THREE.TextureLoader): Promise<StreetResources> {
  const worldScene = new THREE.Scene();
  worldScene.background = new THREE.Color(0xb7c6d2);

  const streetRoot = new THREE.Group();
  const humanRoot = new THREE.Group();
  const cartoonRoot = new THREE.Group();
  worldScene.add(streetRoot, humanRoot, cartoonRoot);

  const streetTex = await loader.loadAsync('/assets/textures/street.webp');
  streetTex.colorSpace = THREE.SRGBColorSpace;
  streetTex.magFilter = THREE.LinearFilter;
  streetTex.minFilter = THREE.LinearFilter;
  const backdrop = new THREE.Mesh(
    new THREE.PlaneGeometry(1, 1),
    new THREE.MeshBasicMaterial({ map: streetTex, side: THREE.DoubleSide }),
  );
  streetRoot.add(backdrop);

  const humanMeshes = new Map<string, THREE.Object3D>();
  const cartoonMeshes = new Map<string, THREE.Object3D>();

  return {
    worldScene,
    streetRoot,
    backdrop,
    humanRoot,
    cartoonRoot,
    humanMeshes,
    cartoonMeshes,
    dispose: () => {
      streetTex.dispose();
      worldScene.traverse((obj) => {
        const mesh = obj as THREE.Mesh;
        if (mesh.geometry) mesh.geometry.dispose();
        const mat = mesh.material as THREE.Material | THREE.Material[] | undefined;
        if (Array.isArray(mat)) mat.forEach((m) => m.dispose());
        else mat?.dispose();
      });
    },
  };
}

/** Fill the eye view with the street photograph. Plane +Z faces back toward the camera. */
export function fitStreetPlate(backdrop: THREE.Mesh, camera: THREE.PerspectiveCamera): void {
  const height = 2 * Math.tan(THREE.MathUtils.degToRad(camera.fov) / 2) * PLATE_DISTANCE;
  const width = height * camera.aspect;
  backdrop.scale.set(width, height, 1);
  const forward = new THREE.Vector3(0, 0, -1).applyQuaternion(camera.quaternion);
  backdrop.position.copy(camera.position).addScaledVector(forward, PLATE_DISTANCE);
  backdrop.quaternion.copy(camera.quaternion);
  backdrop.updateMatrixWorld(true);
}

/**
 * Path positions are screen lanes (x = u, y = v, z = frame-height fraction).
 * Convert them to world feet just in front of the photo, once per frame.
 */
export function placeActors(pedestrians: Pedestrian[], camera: THREE.PerspectiveCamera): void {
  const frustumH = 2 * Math.tan(THREE.MathUtils.degToRad(camera.fov) / 2) * ACTOR_DISTANCE;
  camera.updateMatrixWorld(true);
  for (const ped of pedestrians) {
    const u = ped.screenU;
    const v = ped.screenV;
    const frameH = ped.frameHeight;
    const ndc = new THREE.Vector3(u * 2 - 1, (1 - v) * 2 - 1, 0.5);
    ndc.unproject(camera);
    const dir = ndc.sub(camera.position).normalize();
    const world = camera.position.clone().addScaledVector(dir, ACTOR_DISTANCE);
    ped.position = { x: world.x, y: world.y, z: world.z };
    ped.height = Math.max(0.15, frameH) * frustumH;
  }
}

/** Turn a black-backed sprite sheet into a texture with real alpha. */
export function knockOutBlack(source: THREE.Texture): THREE.Texture {
  const image = source.image as CanvasImageSource & { width: number; height: number };
  const canvas = document.createElement('canvas');
  canvas.width = image.width;
  canvas.height = image.height;
  const ctx = canvas.getContext('2d', { willReadFrequently: true });
  if (!ctx) return source;
  ctx.drawImage(image, 0, 0);
  const img = ctx.getImageData(0, 0, canvas.width, canvas.height);
  const px = img.data;
  for (let i = 0; i < px.length; i += 4) {
    const maxChannel = Math.max(px[i]!, px[i + 1]!, px[i + 2]!);
    const alpha = maxChannel < 14 ? 0 : maxChannel < 42 ? Math.round(((maxChannel - 14) / 28) * 255) : 255;
    px[i + 3] = Math.min(px[i + 3]!, alpha);
  }
  ctx.putImageData(img, 0, 0);
  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.wrapS = THREE.ClampToEdgeWrapping;
  tex.wrapT = THREE.ClampToEdgeWrapping;
  tex.magFilter = THREE.NearestFilter;
  tex.minFilter = THREE.NearestFilter;
  tex.needsUpdate = true;
  return tex;
}

export function ensurePedestrianMeshes(
  resources: StreetResources,
  pedestrians: Pedestrian[],
  textures: { dogTeal: THREE.Texture; dogYellow: THREE.Texture },
): void {
  for (const ped of pedestrians) {
    if (!resources.humanMeshes.has(ped.id)) {
      const human = makeHumanMesh(ped);
      resources.humanMeshes.set(ped.id, human);
      resources.humanRoot.add(human);
    }
    if (!resources.cartoonMeshes.has(ped.id)) {
      const cartoon = makeCartoonMesh(ped, textures);
      resources.cartoonMeshes.set(ped.id, cartoon);
      resources.cartoonRoot.add(cartoon);
    }
  }
}

export function syncPedestrianMeshes(
  resources: StreetResources,
  pedestrians: Pedestrian[],
  mode: 'normal' | 'perceptual',
  camera?: THREE.Camera,
): void {
  for (const ped of pedestrians) {
    const human = resources.humanMeshes.get(ped.id);
    const cartoon = resources.cartoonMeshes.get(ped.id);
    if (!human || !cartoon) continue;

    placePedestrian(human, ped, camera);
    placePedestrian(cartoon, ped, camera);
    advanceSprite(cartoon, ped);

    if (mode === 'normal') {
      human.visible = true;
      cartoon.visible = false;
    } else if (ped.appearance === 'cartoon') {
      human.visible = false;
      cartoon.visible = true;
    } else {
      human.visible = true;
      cartoon.visible = false;
    }
  }
}

function makeHumanMesh(ped: Pedestrian): THREE.Sprite {
  const map = makePersonTexture(ped.color, ped.action === 'phoneWalk');
  const sprite = new THREE.Sprite(
    new THREE.SpriteMaterial({ map, transparent: true, depthWrite: false, sizeAttenuation: true }),
  );
  sprite.center.set(0.5, 0);
  return sprite;
}

function makePersonTexture(color: number, withPhone: boolean): THREE.CanvasTexture {
  const canvas = document.createElement('canvas');
  canvas.width = 64;
  canvas.height = 128;
  const ctx = canvas.getContext('2d');
  if (!ctx) return new THREE.CanvasTexture(canvas);
  ctx.clearRect(0, 0, 64, 128);
  ctx.fillStyle = '#243044';
  ctx.fillRect(18, 78, 10, 40);
  ctx.fillRect(36, 78, 10, 40);
  ctx.fillStyle = `#${color.toString(16).padStart(6, '0')}`;
  ctx.beginPath();
  ctx.roundRect(12, 40, 40, 46, 10);
  ctx.fill();
  ctx.fillStyle = '#f2c7a5';
  ctx.beginPath();
  ctx.arc(32, 26, 14, 0, Math.PI * 2);
  ctx.fill();
  if (withPhone) {
    ctx.fillStyle = '#111111';
    ctx.fillRect(44, 52, 8, 14);
  }
  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.needsUpdate = true;
  return tex;
}

function makeCartoonMesh(
  ped: Pedestrian,
  textures: { dogTeal: THREE.Texture; dogYellow: THREE.Texture },
): THREE.Object3D {
  if (ped.variant === 'frog') {
    const group = new THREE.Group();
    const body = new THREE.Mesh(
      new THREE.CircleGeometry(0.42, 20),
      new THREE.MeshBasicMaterial({ color: 0x6fbf73, side: THREE.DoubleSide }),
    );
    body.position.y = 0.42;
    const eyeL = new THREE.Mesh(
      new THREE.CircleGeometry(0.08, 12),
      new THREE.MeshBasicMaterial({ color: 0xffffff, side: THREE.DoubleSide }),
    );
    const eyeR = eyeL.clone();
    eyeL.position.set(-0.16, 0.55, 0.01);
    eyeR.position.set(0.16, 0.55, 0.01);
    group.add(body, eyeL, eyeR);
    return group;
  }

  const map = (ped.id.charCodeAt(ped.id.length - 1) % 2 === 0 ? textures.dogTeal : textures.dogYellow).clone();
  map.needsUpdate = true;
  map.repeat.set(1 / 12, 1);
  map.offset.set(0, 0);
  map.colorSpace = THREE.SRGBColorSpace;
  map.magFilter = THREE.NearestFilter;
  map.minFilter = THREE.NearestFilter;

  const mat = new THREE.SpriteMaterial({
    map,
    transparent: true,
    alphaTest: 0.08,
    depthWrite: false,
    sizeAttenuation: true,
  });

  const sprite = new THREE.Sprite(mat);
  sprite.center.set(0.5, 0);
  sprite.userData.spriteMap = map;
  return sprite;
}

function placePedestrian(obj: THREE.Object3D, ped: Pedestrian, camera?: THREE.Camera): void {
  const h = Math.max(ped.height, 0.2);
  obj.position.set(ped.position.x, ped.position.y, ped.position.z);
  if (obj instanceof THREE.Sprite) {
    const wide = obj.userData.spriteMap ? 1.15 : 0.5;
    obj.scale.set(h * wide, h, 1);
    return;
  }
  obj.scale.set(h, h, h);
  if (camera) obj.quaternion.copy(camera.quaternion);
}

function advanceSprite(obj: THREE.Object3D, ped: Pedestrian): void {
  const map = obj.userData.spriteMap as THREE.Texture | undefined;
  if (!map) return;
  const frame = Math.floor(ped.gaitPhase * 12) % 12;
  map.offset.x = frame / 12;
}
