import * as THREE from 'three';
import { blurFragment, blurVertex } from '../shaders/blur.glsl';

export class BlurPyramid {
  private levels: THREE.WebGLRenderTarget[] = [];
  private temp: THREE.WebGLRenderTarget[] = [];
  private material: THREE.ShaderMaterial;
  private camera = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);
  private quad: THREE.Mesh;

  constructor(private levelCount = 3) {
    this.material = new THREE.ShaderMaterial({
      uniforms: {
        tDiffuse: { value: null },
        uDirection: { value: new THREE.Vector2(1, 0) },
        uTexel: { value: new THREE.Vector2(1, 1) },
      },
      vertexShader: blurVertex,
      fragmentShader: blurFragment,
      depthTest: false,
      depthWrite: false,
    });
    this.quad = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), this.material);
  }

  setLevelCount(count: number): void {
    this.levelCount = Math.max(2, Math.min(4, count));
  }

  ensureSize(width: number, height: number): void {
    const w = Math.max(2, Math.floor(width));
    const h = Math.max(2, Math.floor(height));
    this.disposeTargets();
    for (let i = 0; i < this.levelCount; i += 1) {
      const scale = 1 / 2 ** i;
      const tw = Math.max(2, Math.floor(w * scale));
      const th = Math.max(2, Math.floor(h * scale));
      this.levels.push(makeTarget(tw, th));
      this.temp.push(makeTarget(tw, th));
    }
  }

  build(renderer: THREE.WebGLRenderer, source: THREE.Texture): THREE.Texture[] {
    if (this.levels.length === 0) return [];

    // Level 0 is a lightly blurred copy of source for interpolation.
    this.blurTo(renderer, source, this.levels[0]!, this.temp[0]!, 2);
    for (let i = 1; i < this.levels.length; i += 1) {
      const prev = this.levels[i - 1]!.texture;
      this.blurTo(renderer, prev, this.levels[i]!, this.temp[i]!, 2 + i * 1.6);
    }
    return this.levels.map((l) => l.texture);
  }

  dispose(): void {
    this.disposeTargets();
    this.material.dispose();
    this.quad.geometry.dispose();
  }

  private blurTo(
    renderer: THREE.WebGLRenderer,
    source: THREE.Texture,
    dest: THREE.WebGLRenderTarget,
    temp: THREE.WebGLRenderTarget,
    radius: number,
  ): void {
    const texelX = radius / dest.width;
    const texelY = radius / dest.height;

    this.material.uniforms.tDiffuse!.value = source;
    this.material.uniforms.uDirection!.value.set(1, 0);
    this.material.uniforms.uTexel!.value.set(texelX, texelY);
    renderer.setRenderTarget(temp);
    renderer.render(this.quad, this.camera);

    this.material.uniforms.tDiffuse!.value = temp.texture;
    this.material.uniforms.uDirection!.value.set(0, 1);
    renderer.setRenderTarget(dest);
    renderer.render(this.quad, this.camera);
  }

  private disposeTargets(): void {
    for (const rt of [...this.levels, ...this.temp]) rt.dispose();
    this.levels = [];
    this.temp = [];
  }
}

function makeTarget(width: number, height: number): THREE.WebGLRenderTarget {
  const rt = new THREE.WebGLRenderTarget(width, height, {
    minFilter: THREE.LinearFilter,
    magFilter: THREE.LinearFilter,
    format: THREE.RGBAFormat,
    type: THREE.UnsignedByteType,
    depthBuffer: false,
    stencilBuffer: false,
  });
  rt.texture.wrapS = THREE.ClampToEdgeWrapping;
  rt.texture.wrapT = THREE.ClampToEdgeWrapping;
  return rt;
}
