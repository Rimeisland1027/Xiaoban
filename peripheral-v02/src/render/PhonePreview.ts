import * as THREE from 'three';
import type { PrototypeConfig } from '../config';
import type { PhoneScreenQuad } from '../focus/PhoneHitTest';
import { createPhoneCornerLocal } from './Cameras';

export interface NearSceneBundle {
  nearScene: THREE.Scene;
  phoneRoot: THREE.Group;
  screenMesh: THREE.Mesh;
  screenMaterial: THREE.ShaderMaterial;
  handMaterial: THREE.MeshStandardMaterial;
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
  // Phone UI UV top-left -> world RT UV bottom-left crop.
  vec2 local = vec2(vUv.x, 1.0 - vUv.y);
  vec2 uv = uCrop.xy + local * uCrop.zw;
  vec3 color = texture2D(tWorld, clamp(uv, 0.0, 1.0)).rgb;
  // Subtle camera chrome, non-interactive.
  float frame = smoothstep(0.01, 0.03, min(min(local.x, 1.0 - local.x), min(local.y, 1.0 - local.y)));
  color = mix(vec3(0.05), color, frame);
  gl_FragColor = vec4(color, 1.0);
}
`;

export function buildNearScene(config: PrototypeConfig): NearSceneBundle {
  const nearScene = new THREE.Scene();
  const phoneRoot = new THREE.Group();
  nearScene.add(phoneRoot);

  const light = new THREE.DirectionalLight(0xffffff, 1.1);
  light.position.set(0.4, 0.8, 1.2);
  nearScene.add(light, new THREE.AmbientLight(0xffffff, 0.45));

  const bodyMat = new THREE.MeshStandardMaterial({ color: 0x1b1d21, metalness: 0.55, roughness: 0.35 });
  const handMaterial = new THREE.MeshStandardMaterial({ color: 0xd2a58a, roughness: 0.7, metalness: 0.05 });

  const body = new THREE.Mesh(
    new THREE.BoxGeometry(config.phoneWidth + 0.01, config.phoneHeight + 0.012, 0.01),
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
    new THREE.PlaneGeometry(config.phoneWidth * 0.9, config.phoneHeight * 0.9),
    screenMaterial,
  );
  screenMesh.position.z = 0.006;
  phoneRoot.add(screenMesh);

  const leftHand = new THREE.Mesh(new THREE.CapsuleGeometry(0.035, 0.12, 4, 8), handMaterial);
  leftHand.position.set(-0.07, -0.08, 0.03);
  leftHand.rotation.z = 0.5;
  const rightHand = leftHand.clone();
  rightHand.position.set(0.075, -0.09, 0.035);
  rightHand.rotation.z = -0.55;
  phoneRoot.add(leftHand, rightHand);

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
      leftHand.geometry.dispose();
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
  const offset = new THREE.Vector3(0.02, -0.04, -config.phoneDistance);
  offset.applyQuaternion(camera.quaternion);
  phoneRoot.position.copy(camera.position).add(offset);
  phoneRoot.quaternion.copy(camera.quaternion);
  phoneRoot.rotateX(-0.1);
  phoneRoot.rotateY(0.04);
  phoneRoot.rotateZ(0.02);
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

/** Window-style crop from the same eye camera frame, matching phone aspect. */
export function computePhoneCrop(
  phoneQuad: PhoneScreenQuad,
  zoom: number,
): THREE.Vector4 {
  const aspect = Math.max((phoneQuad.right - phoneQuad.left) / Math.max(phoneQuad.bottom - phoneQuad.top, 1e-6), 1e-6);
  const cx = (phoneQuad.left + phoneQuad.right) * 0.5;
  let cy = (phoneQuad.top + phoneQuad.bottom) * 0.5;

  // Window crop: sample the same eye frame behind the phone, matching phone aspect.
  // Bias the crop slightly upward so the street plate fills more of the handset.
  let ch = Math.min(0.62, Math.max(0.36, (phoneQuad.bottom - phoneQuad.top) * 1.05));
  let cw = ch * aspect;
  cw /= zoom;
  ch /= zoom;
  cy = Math.max(0.18, cy - 0.08);

  // Keep crop inside [0,1].
  const x = THREE.MathUtils.clamp(cx - cw * 0.5, 0, 1 - cw);
  const yTop = THREE.MathUtils.clamp(cy - ch * 0.5, 0, 1 - ch);
  // Convert top-left crop to bottom-left UV for sampling.
  const y = 1 - (yTop + ch);
  return new THREE.Vector4(x, y, cw, ch);
}
