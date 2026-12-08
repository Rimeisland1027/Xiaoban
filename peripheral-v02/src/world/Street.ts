import * as THREE from 'three';
import type { Pedestrian } from './Pedestrian';

export interface StreetResources {
  worldScene: THREE.Scene;
  streetRoot: THREE.Group;
  humanRoot: THREE.Group;
  cartoonRoot: THREE.Group;
  humanMeshes: Map<string, THREE.Object3D>;
  cartoonMeshes: Map<string, THREE.Object3D>;
  dispose: () => void;
}

export async function buildStreet(loader: THREE.TextureLoader): Promise<StreetResources> {
  const worldScene = new THREE.Scene();
  worldScene.background = new THREE.Color(0x9eb6c8);
  worldScene.fog = new THREE.Fog(0x9eb6c8, 28, 70);

  const streetRoot = new THREE.Group();
  const humanRoot = new THREE.Group();
  const cartoonRoot = new THREE.Group();
  worldScene.add(streetRoot, humanRoot, cartoonRoot);

  const hemi = new THREE.HemisphereLight(0xdde7ef, 0x4a4038, 1.15);
  const sun = new THREE.DirectionalLight(0xfff2dd, 1.35);
  sun.position.set(-8, 18, 4);
  worldScene.add(hemi, sun);

  const streetTex = await loader.loadAsync('/assets/textures/street.webp');
  streetTex.colorSpace = THREE.SRGBColorSpace;
  const backdrop = new THREE.Mesh(
    new THREE.PlaneGeometry(42, 23.6),
    new THREE.MeshBasicMaterial({ map: streetTex, side: THREE.DoubleSide }),
  );
  // PlaneGeometry faces +Z by default; rotate so the photo faces the window camera.
  // Center the plate near eye height so facades fill the far view.
  backdrop.position.set(0, 5.6, 20);
  backdrop.rotation.y = Math.PI;
  streetRoot.add(backdrop);

  const road = new THREE.Mesh(
    new THREE.PlaneGeometry(40, 18),
    new THREE.MeshBasicMaterial({ color: 0x5c6066 }),
  );
  road.rotation.x = -Math.PI / 2;
  road.position.set(0, 0, 8);
  streetRoot.add(road);

  const nearWalk = new THREE.Mesh(
    new THREE.PlaneGeometry(40, 1.6),
    new THREE.MeshBasicMaterial({ color: 0xc0c4c8 }),
  );
  nearWalk.rotation.x = -Math.PI / 2;
  nearWalk.position.set(0, 0.02, 4.6);
  streetRoot.add(nearWalk);

  const railing = new THREE.Mesh(
    new THREE.BoxGeometry(6, 0.7, 0.06),
    new THREE.MeshBasicMaterial({ color: 0x2c3136 }),
  );
  railing.position.set(0, 0.4, 2.2);
  streetRoot.add(railing);

  for (const x of [-10, -5, 0, 5, 10]) {
    const lamp = new THREE.Mesh(
      new THREE.CylinderGeometry(0.08, 0.1, 4.2, 8),
      new THREE.MeshBasicMaterial({ color: 0x7a8086 }),
    );
    lamp.position.set(x, 2.1, 5.2);
    streetRoot.add(lamp);
  }

  const dogTeal = await loader.loadAsync('/assets/textures/dog-teal.webp');
  const dogYellow = await loader.loadAsync('/assets/textures/dog-yellow.webp');
  for (const tex of [dogTeal, dogYellow]) {
    tex.colorSpace = THREE.SRGBColorSpace;
    tex.magFilter = THREE.NearestFilter;
    tex.minFilter = THREE.NearestFilter;
    tex.wrapS = THREE.ClampToEdgeWrapping;
    tex.wrapT = THREE.ClampToEdgeWrapping;
  }

  const humanMeshes = new Map<string, THREE.Object3D>();
  const cartoonMeshes = new Map<string, THREE.Object3D>();

  return {
    worldScene,
    streetRoot,
    humanRoot,
    cartoonRoot,
    humanMeshes,
    cartoonMeshes,
    dispose: () => {
      streetTex.dispose();
      dogTeal.dispose();
      dogYellow.dispose();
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

    placePedestrian(human, ped);
    placePedestrian(cartoon, ped);
    if (camera && !(cartoon instanceof THREE.Sprite)) {
      // Non-sprite cartoons (frogs) face the eye camera.
      cartoon.quaternion.copy(camera.quaternion);
    }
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

function makeHumanMesh(ped: Pedestrian): THREE.Group {
  const g = new THREE.Group();
  const body = new THREE.Mesh(
    new THREE.CapsuleGeometry(0.22, ped.height * 0.55, 4, 8),
    new THREE.MeshBasicMaterial({ color: ped.color }),
  );
  body.position.y = ped.height * 0.45;
  const head = new THREE.Mesh(
    new THREE.SphereGeometry(0.16, 10, 10),
    new THREE.MeshBasicMaterial({ color: 0xf0c29a }),
  );
  head.position.y = ped.height * 0.92;
  g.add(body, head);

  if (ped.action === 'phoneWalk') {
    const phone = new THREE.Mesh(
      new THREE.BoxGeometry(0.08, 0.14, 0.02),
      new THREE.MeshBasicMaterial({ color: 0x222222 }),
    );
    phone.position.set(0.2, ped.height * 0.55, 0.18);
    g.add(phone);
  }
  return g;
}

function makeCartoonMesh(
  ped: Pedestrian,
  textures: { dogTeal: THREE.Texture; dogYellow: THREE.Texture },
): THREE.Object3D {
  if (ped.variant === 'frog') {
    const frog = new THREE.Mesh(
      new THREE.SphereGeometry(0.45, 12, 12),
      new THREE.MeshBasicMaterial({ color: 0x6fbf73 }),
    );
    frog.position.y = 0.45;
    const eyeL = new THREE.Mesh(new THREE.SphereGeometry(0.1, 8, 8), new THREE.MeshBasicMaterial({ color: 0xffffff }));
    const eyeR = eyeL.clone();
    eyeL.position.set(-0.18, 0.7, 0.28);
    eyeR.position.set(0.18, 0.7, 0.28);
    const group = new THREE.Group();
    group.add(frog, eyeL, eyeR);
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
    alphaTest: 0.12,
    depthWrite: false,
    sizeAttenuation: true,
  });
  // Key out solid black sprite-sheet background while keeping dark outlines.
  mat.onBeforeCompile = (shader) => {
    shader.fragmentShader = shader.fragmentShader.replace(
      '#include <map_fragment>',
      `#include <map_fragment>
       if (diffuseColor.r < 0.04 && diffuseColor.g < 0.04 && diffuseColor.b < 0.04) discard;`,
    );
  };

  const sprite = new THREE.Sprite(mat);
  sprite.scale.set(1.8, 1.8, 1);
  sprite.center.set(0.5, 0);
  sprite.userData.spriteMap = map;
  sprite.userData.isBillboard = true;
  return sprite;
}

function placePedestrian(obj: THREE.Object3D, ped: Pedestrian): void {
  obj.position.set(ped.position.x, ped.position.y, ped.position.z);
  if (!(obj instanceof THREE.Sprite)) {
    obj.rotation.y = ped.heading;
  }
}

function advanceSprite(obj: THREE.Object3D, ped: Pedestrian): void {
  const map = obj.userData.spriteMap as THREE.Texture | undefined;
  if (!map) return;
  const frame = Math.floor(ped.gaitPhase * 12) % 12;
  map.offset.x = frame / 12;
}
