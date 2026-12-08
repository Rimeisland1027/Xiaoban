export const compositeVertex = /* glsl */ `
varying vec2 vUv;
void main() {
  vUv = uv;
  gl_Position = vec4(position.xy, 0.0, 1.0);
}
`;

export const compositeFragment = /* glsl */ `
precision highp float;

uniform sampler2D tWorld0;
uniform sampler2D tWorld1;
uniform sampler2D tWorld2;
uniform sampler2D tWorld3;
uniform sampler2D tNearSharp;
uniform sampler2D tNearBlur;
uniform vec2 uCssResolution;
uniform vec2 uGazePx;
uniform float uNearFocus;
uniform float uDepthBlur;
uniform float uPeripheralBlur;
uniform float uPhoneBlur;
uniform float uR0;
uniform float uR1;
uniform float uHasLevel3;

varying vec2 vUv;

float eccentricity(float d) {
  return smoothstep(uR0, uR1, d);
}

vec4 sampleWorld(float blurPx) {
  float maxBlur = max(uDepthBlur, uPeripheralBlur);
  float t = clamp(blurPx / max(maxBlur, 1.0), 0.0, 1.0);
  float level = t * (2.0 + step(0.5, uHasLevel3));
  float base = floor(level);
  float frac = fract(level);
  vec4 a;
  vec4 b;
  if (base < 0.5) {
    a = texture2D(tWorld0, vUv);
    b = texture2D(tWorld1, vUv);
  } else if (base < 1.5) {
    a = texture2D(tWorld1, vUv);
    b = texture2D(tWorld2, vUv);
  } else {
    a = texture2D(tWorld2, vUv);
    b = mix(texture2D(tWorld2, vUv), texture2D(tWorld3, vUv), uHasLevel3);
  }
  return mix(a, b, frac);
}

void main() {
  vec2 px = vec2(vUv.x, 1.0 - vUv.y) * uCssResolution;
  float d = length(px - uGazePx) / min(uCssResolution.x, uCssResolution.y);
  float e = eccentricity(d);
  float blurWorld = length(vec2(uNearFocus * uDepthBlur, (1.0 - uNearFocus) * uPeripheralBlur * e));
  float blurNear = (1.0 - uNearFocus) * uPhoneBlur;

  vec4 world = sampleWorld(blurWorld);
  float nearMix = smoothstep(0.0, max(uPhoneBlur, 1.0), blurNear);
  vec4 nearSharp = texture2D(tNearSharp, vUv);
  vec4 nearBlur = texture2D(tNearBlur, vUv);
  vec4 nearLayer = mix(nearSharp, nearBlur, nearMix);

  // Premultiplied-style over: near over world.
  vec3 rgb = nearLayer.rgb + world.rgb * (1.0 - nearLayer.a);
  gl_FragColor = vec4(rgb, 1.0);
}
`;
