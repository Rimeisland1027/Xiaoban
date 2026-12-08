export const blurVertex = /* glsl */ `
varying vec2 vUv;
void main() {
  vUv = uv;
  gl_Position = vec4(position.xy, 0.0, 1.0);
}
`;

export const blurFragment = /* glsl */ `
precision highp float;
uniform sampler2D tDiffuse;
uniform vec2 uDirection;
uniform vec2 uTexel;
varying vec2 vUv;

void main() {
  vec4 color = texture2D(tDiffuse, vUv) * 0.227027;
  vec2 off1 = uDirection * 1.384615 * uTexel;
  vec2 off2 = uDirection * 3.230769 * uTexel;
  color += texture2D(tDiffuse, clamp(vUv + off1, 0.0, 1.0)) * 0.316216;
  color += texture2D(tDiffuse, clamp(vUv - off1, 0.0, 1.0)) * 0.316216;
  color += texture2D(tDiffuse, clamp(vUv + off2, 0.0, 1.0)) * 0.070270;
  color += texture2D(tDiffuse, clamp(vUv - off2, 0.0, 1.0)) * 0.070270;
  gl_FragColor = color;
}
`;
