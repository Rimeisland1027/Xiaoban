import * as THREE from 'three';
import type { PrototypeConfig } from '../config';
import type { PhoneScreenQuad } from '../focus/PhoneHitTest';
import { createPhoneCornerLocal } from './Cameras';

export interface NearSceneBundle {
  nearScene: THREE.Scene;
  phoneRoot: THREE.Group;
  screenMesh: THREE.Mesh;
  screenMaterial: THREE.ShaderMaterial;
  handMaterial: THREE.MeshBasicMaterial;
  dispose: () => void;
}

const phoneScreenVertex = /* glsl */ `
varying vec2 vUv;
void main() {
  vUv = uv;
  gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
}
`;

const phoneScreenFragment = /* glsl */ `
precision highp float;
uniform sampler2D tWorld;
uniform vec4 uCrop; // x,y,w,h in UV bottom-left space
varying vec2 vUv;

void main() {
  // Plane UV (0,0) is the bottom of the handset; world RT (0,0) is also bottom-left.
  vec2 uv = uCrop.xy + vUv * uCrop.zw;
  vec3 color = texture2D(tWorld, clamp(uv, 0.0, 1.0)).rgb;
  float edge = min(min(vUv.x, 1.0 - vUv.x), min(vUv.y, 1.0 - vUv.y));
  float frame = smoothstep(0.0, 0.02, edge);
  color = mix(vec3(0.05), color, frame);
  gl_FragColor = vec4(color, 1.0);
}
`;

function makeHandTexture(): THREE.CanvasTexture {
  const canvas = document.createElement('canvas');
  canvas.width = 80;
  canvas.height = 110;
  const ctx = canvas.getContext('2d');
  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  if (!ctx) return tex;
  ctx.clearRect(0, 0, 80, 110);
  ctx.fillStyle = '#f0c2a4';
  ctx.beginPath();
  ctx.roundRect(16, 36, 48, 64, 18);
  ctx.fill();
  for (let i = 0; i < 4; i += 1) {
    ctx.beginPath();
    ctx.roundRect(14 + i * 14, 8, 12, 40, 6);
    ctx.fill();
  }
  tex.needsUpdate = true;
  return tex;
}

export function buildNearScene(config: PrototypeConfig): NearSceneBundle {
  const nearScene = new THREE.Scene();
  const phoneRoot = new THREE.Group();
  nearScene.add(phoneRoot);

  const bodyMat = new THREE.MeshBasicMaterial({ color: 0x14161a });
  const handMaterial = new THREE.MeshBasicMaterial({ color: 0xf0c2a4 });

  const body = new THREE.Mesh(
    new THREE.BoxGeometry(config.phoneWidth + 0.012, config.phoneHeight + 0.014, 0.008),
    bodyMat,
  );
  phoneRoot.add(body);

  const screenMaterial = new THREE.ShaderMaterial({
    uniforms: {
      tWorld: { value: null },
      uCrop: { value: new THREE.Vector4(0.35, 0.2, 0.3, 0.55) },
    },
    vertexShader: phoneScreenVertex,
    fragmentShader: phoneScreenFragment,
    transparent: false,
  });
  const screenMesh = new THREE.Mesh(
    new THREE.PlaneGeometry(config.phoneWidth * 0.94, config.phoneHeight * 0.96),
    screenMaterial,
  );
  screenMesh.position.z = 0.006;
  phoneRoot.add(screenMesh);

  const handMap = makeHandTexture();
  const handMat = new THREE.MeshBasicMaterial({
    map: handMap,
    transparent: true,
    depthWrite: false,
    side: THREE.DoubleSide,
  });
  const grips: THREE.Mesh[] = [];
  for (const side of [-1, 1]) {
    const hand = new THREE.Mesh(new THREE.PlaneGeometry(0.05, 0.062), handMat);
    hand.position.set(side * config.phoneWidth * 0.46, -config.phoneHeight * 0.42, 0.012);
    hand.scale.x = side;
    phoneRoot.add(hand);
    grips.push(hand);
  }

  // Local pose is applied relative to the eye camera each frame via syncPhoneToCamera.
  phoneRoot.position.set(0, 0, 0);
  phoneRoot.rotation.set(0, 0, 0);

  return {
    nearScene,
    phoneRoot,
    screenMesh,
    screenMaterial,
    handMaterial,
    dispose: () => {
      body.geometry.dispose();
      screenMesh.geometry.dispose();
      bodyMat.dispose();
      screenMaterial.dispose();
      handMaterial.dispose();
      handMat.dispose();
      handMap.dispose();
      grips.forEach((mesh) => mesh.geometry.dispose());
    },
  };
}

/** Keep the virtual phone glued in front of the eye camera (camera-local offset). */
export function syncPhoneToCamera(
  phoneRoot: THREE.Group,
  camera: THREE.PerspectiveCamera,
  config: PrototypeConfig,
): void {
  camera.updateMatrixWorld(true);
  const offset = new THREE.Vector3(0.0, -0.015, -config.phoneDistance);
  offset.applyQuaternion(camera.quaternion);
  phoneRoot.position.copy(camera.position).add(offset);
  phoneRoot.quaternion.copy(camera.quaternion);
  phoneRoot.rotateX(-0.04);
  phoneRoot.rotateZ(0.01);
  phoneRoot.updateMatrixWorld(true);
}

export function projectPhoneQuad(
  phoneRoot: THREE.Group,
  camera: THREE.PerspectiveCamera,
  config: PrototypeConfig,
): PhoneScreenQuad {
  const locals = createPhoneCornerLocal(config);
  phoneRoot.updateMatrixWorld(true);
  camera.updateMatrixWorld(true);

  const ndc = locals.map((local) => {
    const world = local.clone().applyMatrix4(phoneRoot.matrixWorld);
    const projected = world.project(camera);
    return {
      x: (projected.x * 0.5 + 0.5),
      y: 1 - (projected.y * 0.5 + 0.5),
    };
  });

  const xs = ndc.map((p) => p.x);
  const ys = ndc.map((p) => p.y);
  return {
    left: Math.min(...xs),
    right: Math.max(...xs),
    top: Math.min(...ys),
    bottom: Math.max(...ys),
  };
}

/** Window crop: the phone shows the same frame region sitting behind the handset. */
export function computePhoneCrop(
  phoneQuad: PhoneScreenQuad,
  zoom: number,
): THREE.Vector4 {
  const cx = (phoneQuad.left + phoneQuad.right) * 0.5;
  const cy = (phoneQuad.top + phoneQuad.bottom) * 0.5;
  const cw = THREE.MathUtils.clamp((phoneQuad.right - phoneQuad.left) / Math.max(zoom, 0.2), 0.05, 1);
  const ch = THREE.MathUtils.clamp((phoneQuad.bottom - phoneQuad.top) / Math.max(zoom, 0.2), 0.05, 1);
  const x = THREE.MathUtils.clamp(cx - cw * 0.5, 0, 1 - cw);
  const yTop = THREE.MathUtils.clamp(cy - ch * 0.5, 0, 1 - ch);
  const y = 1 - (yTop + ch);
  return new THREE.Vector4(x, y, cw, ch);
}
