import * as THREE from 'three';
import type { PrototypeConfig } from '../config';

export function createEyeCamera(config: PrototypeConfig, aspect: number): THREE.PerspectiveCamera {
  const camera = new THREE.PerspectiveCamera(56, aspect, 0.05, 120);
  placeEyeCamera(camera, config);
  return camera;
}

export function placeEyeCamera(camera: THREE.PerspectiveCamera, config: PrototypeConfig): void {
  // Window perch looking out toward +Z street content.
  camera.position.set(0, config.eyeHeight, 0);
  const lookDistance = 12;
  const drop = Math.tan(THREE.MathUtils.degToRad(config.lookDownDeg)) * lookDistance;
  camera.up.set(0, 1, 0);
  camera.lookAt(0, config.eyeHeight - drop, lookDistance);
  camera.updateMatrixWorld(true);
}

export function createPhoneCornerLocal(config: PrototypeConfig): THREE.Vector3[] {
  const hw = config.phoneWidth * 0.5;
  const hh = config.phoneHeight * 0.5;
  // Screen slightly inset from bezel.
  const inset = 0.004;
  return [
    new THREE.Vector3(-hw + inset, hh - inset, 0.001),
    new THREE.Vector3(hw - inset, hh - inset, 0.001),
    new THREE.Vector3(hw - inset, -hh + inset, 0.001),
    new THREE.Vector3(-hw + inset, -hh + inset, 0.001),
  ];
}
