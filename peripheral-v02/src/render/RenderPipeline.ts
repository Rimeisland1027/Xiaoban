import * as THREE from 'three';
import type { PrototypeConfig } from '../config';
import type { FocusState } from '../focus/FocusController';
import type { PhoneScreenQuad } from '../focus/PhoneHitTest';
import { compositeFragment, compositeVertex } from '../shaders/composite.glsl';
import { BlurPyramid } from './BlurPyramid';
import {
  buildNearScene,
  computePhoneCrop,
  projectPhoneQuad,
  syncPhoneToCamera,
  type NearSceneBundle,
} from './PhonePreview';
import { placeEyeCamera } from './Cameras';
export interface PipelineMetrics {
  cssWidth: number;
  cssHeight: number;
  rtWidth: number;
  rtHeight: number;
  fps: number;
  frameMs: number;
}

export class RenderPipeline {
  readonly eyeCamera: THREE.PerspectiveCamera;
  private near: NearSceneBundle;
  private normalRT: THREE.WebGLRenderTarget | null = null;
  private perceptualRT: THREE.WebGLRenderTarget | null = null;
  private nearRT: THREE.WebGLRenderTarget | null = null;
  private nearBlurRT: THREE.WebGLRenderTarget | null = null;
  private nearBlurTemp: THREE.WebGLRenderTarget | null = null;
  private blurPyramid: BlurPyramid;
  private compositeScene = new THREE.Scene();
  private compositeCamera = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);
  private compositeMaterial: THREE.ShaderMaterial;
  private nearBlurMaterial: THREE.ShaderMaterial;
  private nearBlurScene = new THREE.Scene();
  private cssWidth = 1;
  private cssHeight = 1;
  private rtWidth = 1;
  private rtHeight = 1;
  private phoneQuad: PhoneScreenQuad = { left: 0.35, top: 0.2, right: 0.65, bottom: 0.85 };
  private debugScene = new THREE.Scene();
  private debugGaze: THREE.Mesh;
  private debugPhone: THREE.LineLoop;
  private showDebug = true;

  constructor(
    private renderer: THREE.WebGLRenderer,
    private config: PrototypeConfig,
  ) {
    const aspect = 16 / 9;
    this.eyeCamera = new THREE.PerspectiveCamera(56, aspect, 0.05, 120);
    placeEyeCamera(this.eyeCamera, config);

    this.near = buildNearScene(config);
    this.blurPyramid = new BlurPyramid(config.blurLevels);

    this.compositeMaterial = new THREE.ShaderMaterial({
      uniforms: {
        tWorld0: { value: null },
        tWorld1: { value: null },
        tWorld2: { value: null },
        tWorld3: { value: null },
        tNearSharp: { value: null },
        tNearBlur: { value: null },
        uCssResolution: { value: new THREE.Vector2(1, 1) },
        uGazePx: { value: new THREE.Vector2(0.5, 0.5) },
        uNearFocus: { value: 1 },
        uDepthBlur: { value: config.depthBlurPx },
        uPeripheralBlur: { value: config.peripheralBlurPx },
        uPhoneBlur: { value: config.phoneBlurPx },
        uR0: { value: config.r0 },
        uR1: { value: config.r1 },
        uHasLevel3: { value: 0 },
      },
      vertexShader: compositeVertex,
      fragmentShader: compositeFragment,
      depthTest: false,
      depthWrite: false,
    });
    this.compositeScene.add(new THREE.Mesh(new THREE.PlaneGeometry(2, 2), this.compositeMaterial));

    this.nearBlurMaterial = new THREE.ShaderMaterial({
      uniforms: {
        tDiffuse: { value: null },
        uDirection: { value: new THREE.Vector2(1, 0) },
        uTexel: { value: new THREE.Vector2(1, 1) },
      },
      vertexShader: compositeVertex,
      fragmentShader: /* glsl */ `
        precision highp float;
        uniform sampler2D tDiffuse;
        uniform vec2 uDirection;
        uniform vec2 uTexel;
        varying vec2 vUv;
        void main() {
          vec4 c = texture2D(tDiffuse, vUv) * 0.227027;
          vec2 o1 = uDirection * 1.384615 * uTexel;
          vec2 o2 = uDirection * 3.230769 * uTexel;
          c += texture2D(tDiffuse, clamp(vUv + o1, 0.0, 1.0)) * 0.316216;
          c += texture2D(tDiffuse, clamp(vUv - o1, 0.0, 1.0)) * 0.316216;
          c += texture2D(tDiffuse, clamp(vUv + o2, 0.0, 1.0)) * 0.070270;
          c += texture2D(tDiffuse, clamp(vUv - o2, 0.0, 1.0)) * 0.070270;
          gl_FragColor = c;
        }
      `,
      depthTest: false,
      depthWrite: false,
      transparent: true,
    });
    this.nearBlurScene.add(new THREE.Mesh(new THREE.PlaneGeometry(2, 2), this.nearBlurMaterial));

    const gazeMat = new THREE.MeshBasicMaterial({ color: 0x7eb8a8, depthTest: false });
    this.debugGaze = new THREE.Mesh(new THREE.CircleGeometry(0.012, 20), gazeMat);
    this.debugGaze.position.z = 0.1;
    const phoneGeom = new THREE.BufferGeometry().setFromPoints([
      new THREE.Vector3(-0.1, 0.1, 0),
      new THREE.Vector3(0.1, 0.1, 0),
      new THREE.Vector3(0.1, -0.1, 0),
      new THREE.Vector3(-0.1, -0.1, 0),
    ]);
    this.debugPhone = new THREE.LineLoop(phoneGeom, new THREE.LineBasicMaterial({ color: 0xffcc66 }));
    this.debugScene.add(this.debugGaze, this.debugPhone);
  }

  setConfig(config: PrototypeConfig): void {
    this.config = config;
    this.blurPyramid.setLevelCount(config.blurLevels);
    placeEyeCamera(this.eyeCamera, config);
  }

  setShowDebug(show: boolean): void {
    this.showDebug = show;
  }

  getPhoneQuad(): PhoneScreenQuad {
    return this.phoneQuad;
  }

  resize(cssWidth: number, cssHeight: number): void {
    this.cssWidth = Math.max(1, cssWidth);
    this.cssHeight = Math.max(1, cssHeight);
    const dpr = Math.min(window.devicePixelRatio || 1, this.config.maxDpr);
    const scale = this.config.worldRenderScale;
    this.rtWidth = Math.max(2, Math.floor(this.cssWidth * dpr * scale));
    this.rtHeight = Math.max(2, Math.floor(this.cssHeight * dpr * scale));

    this.renderer.setPixelRatio(dpr);
    this.renderer.setSize(this.cssWidth, this.cssHeight, false);
    this.eyeCamera.aspect = this.cssWidth / this.cssHeight;
    this.eyeCamera.updateProjectionMatrix();

    this.disposeTargets();
    this.normalRT = makeColorDepthRT(this.rtWidth, this.rtHeight);
    this.perceptualRT = makeColorDepthRT(this.rtWidth, this.rtHeight);
    this.nearRT = makeColorDepthRT(this.rtWidth, this.rtHeight);
    this.nearBlurRT = makeColorDepthRT(this.rtWidth, this.rtHeight);
    this.nearBlurTemp = makeColorDepthRT(this.rtWidth, this.rtHeight);
    this.blurPyramid.ensureSize(this.rtWidth, this.rtHeight);
  }

  render(
    worldScene: THREE.Scene,
    focus: FocusState,
    prepareNormal: () => void,
    preparePerceptual: () => void,
  ): PipelineMetrics {
    if (!this.normalRT || !this.perceptualRT || !this.nearRT || !this.nearBlurRT || !this.nearBlurTemp) {
      throw new Error('RenderPipeline.resize must be called before render');
    }

    const t0 = performance.now();
    syncPhoneToCamera(this.near.phoneRoot, this.eyeCamera, this.config);
    this.phoneQuad = projectPhoneQuad(
      this.near.phoneRoot,
      this.eyeCamera,
      this.config,
    );
    const crop = computePhoneCrop(this.phoneQuad, this.config.phoneZoom);
    this.near.screenMaterial.uniforms.uCrop!.value.copy(crop);

    prepareNormal();
    this.renderer.setClearColor(0x9eb6c8, 1);
    this.renderer.setRenderTarget(this.normalRT);
    this.renderer.clear();
    this.renderer.render(worldScene, this.eyeCamera);

    this.near.screenMaterial.uniforms.tWorld!.value = this.normalRT.texture;
    preparePerceptual();
    this.renderer.setRenderTarget(this.perceptualRT);
    this.renderer.clear();
    this.renderer.render(worldScene, this.eyeCamera);

    const levels = this.blurPyramid.build(this.renderer, this.perceptualRT.texture);
    // Also keep unblurred perceptual as level mix source 0 via direct texture.
    const world0 = this.perceptualRT.texture;
    const world1 = levels[0] ?? world0;
    const world2 = levels[1] ?? world1;
    const world3 = levels[2] ?? world2;

    this.renderer.setClearColor(0x000000, 0);
    this.renderer.setRenderTarget(this.nearRT);
    this.renderer.clear(true, true, true);
    this.renderer.render(this.near.nearScene, this.eyeCamera);

    this.blurNearLayer(this.nearRT.texture);

    const u = this.compositeMaterial.uniforms;
    u.tWorld0!.value = world0;
    u.tWorld1!.value = world1;
    u.tWorld2!.value = world2;
    u.tWorld3!.value = world3;
    u.tNearSharp!.value = this.nearRT.texture;
    u.tNearBlur!.value = this.nearBlurRT.texture;
    u.uCssResolution!.value.set(this.cssWidth, this.cssHeight);
    u.uGazePx!.value.set(focus.gazeX * this.cssWidth, focus.gazeY * this.cssHeight);
    u.uNearFocus!.value = focus.nearFocus;
    u.uDepthBlur!.value = this.config.depthBlurPx;
    u.uPeripheralBlur!.value = this.config.peripheralBlurPx;
    u.uPhoneBlur!.value = this.config.phoneBlurPx;
    u.uR0!.value = this.config.r0;
    u.uR1!.value = this.config.r1;
    u.uHasLevel3!.value = levels.length >= 3 ? 1 : 0;

    this.renderer.setRenderTarget(null);
    this.renderer.setClearColor(0x0d1114, 1);
    this.renderer.clear();
    this.renderer.render(this.compositeScene, this.compositeCamera);

    if (this.showDebug) {
      this.drawDebugOverlay(focus);
    }

    const frameMs = performance.now() - t0;
    return {
      cssWidth: this.cssWidth,
      cssHeight: this.cssHeight,
      rtWidth: this.rtWidth,
      rtHeight: this.rtHeight,
      fps: 0,
      frameMs,
    };
  }

  projectWorldPoint(position: THREE.Vector3): { x: number; y: number; onScreen: boolean } {
    const p = position.clone().project(this.eyeCamera);
    const x = p.x * 0.5 + 0.5;
    const y = 1 - (p.y * 0.5 + 0.5);
    const onScreen = p.z > -1 && p.z < 1 && x > -0.05 && x < 1.05 && y > -0.05 && y < 1.05;
    return { x, y, onScreen };
  }

  dispose(): void {
    this.disposeTargets();
    this.blurPyramid.dispose();
    this.near.dispose();
    this.compositeMaterial.dispose();
    this.nearBlurMaterial.dispose();
  }

  private blurNearLayer(source: THREE.Texture): void {
    if (!this.nearBlurRT || !this.nearBlurTemp) return;
    const radius = Math.max(1, this.config.phoneBlurPx * 0.35);
    const texelX = radius / this.rtWidth;
    const texelY = radius / this.rtHeight;

    this.nearBlurMaterial.uniforms.tDiffuse!.value = source;
    this.nearBlurMaterial.uniforms.uDirection!.value.set(1, 0);
    this.nearBlurMaterial.uniforms.uTexel!.value.set(texelX, texelY);
    this.renderer.setRenderTarget(this.nearBlurTemp);
    this.renderer.clear(true, true, true);
    this.renderer.render(this.nearBlurScene, this.compositeCamera);

    this.nearBlurMaterial.uniforms.tDiffuse!.value = this.nearBlurTemp.texture;
    this.nearBlurMaterial.uniforms.uDirection!.value.set(0, 1);
    this.renderer.setRenderTarget(this.nearBlurRT);
    this.renderer.clear(true, true, true);
    this.renderer.render(this.nearBlurScene, this.compositeCamera);
  }

  private drawDebugOverlay(focus: FocusState): void {
    const x = focus.gazeX * 2 - 1;
    const y = (1 - focus.gazeY) * 2 - 1;
    this.debugGaze.position.set(x, y, 0);

    const l = this.phoneQuad.left * 2 - 1;
    const r = this.phoneQuad.right * 2 - 1;
    const t = (1 - this.phoneQuad.top) * 2 - 1;
    const b = (1 - this.phoneQuad.bottom) * 2 - 1;
    const positions = this.debugPhone.geometry.attributes.position as THREE.BufferAttribute;
    positions.setXYZ(0, l, t, 0);
    positions.setXYZ(1, r, t, 0);
    positions.setXYZ(2, r, b, 0);
    positions.setXYZ(3, l, b, 0);
    positions.needsUpdate = true;

    const prevAuto = this.renderer.autoClear;
    this.renderer.autoClear = false;
    this.renderer.render(this.debugScene, this.compositeCamera);
    this.renderer.autoClear = prevAuto;
  }

  private disposeTargets(): void {
    this.normalRT?.dispose();
    this.perceptualRT?.dispose();
    this.nearRT?.dispose();
    this.nearBlurRT?.dispose();
    this.nearBlurTemp?.dispose();
    this.normalRT = null;
    this.perceptualRT = null;
    this.nearRT = null;
    this.nearBlurRT = null;
    this.nearBlurTemp = null;
  }
}

function makeColorDepthRT(width: number, height: number): THREE.WebGLRenderTarget {
  return new THREE.WebGLRenderTarget(width, height, {
    minFilter: THREE.LinearFilter,
    magFilter: THREE.LinearFilter,
    format: THREE.RGBAFormat,
    type: THREE.UnsignedByteType,
    depthBuffer: true,
    stencilBuffer: false,
  });
}
