// The crayon.
//
// Everything aboard is drawn as plain vector shapes on three flat layers (fill,
// marks, ink). One shader then roughens all three against the same sheet of
// paper: edges break up, colour misses the line here and there, wax skips over
// the grain. Because the hand is in the shader and not in the drawings, anything
// that can be described as shapes comes out looking like it belongs.

const VERT = `#version 300 es
in vec2 p; out vec2 uv;
void main() { uv = p * .5 + .5; gl_Position = vec4(p, 0., 1.); }`;

const FRAG = `#version 300 es
precision highp float;
in vec2 uv; out vec4 outColor;
uniform sampler2D uFill, uMarks, uInk;
uniform vec2 uSize;                 // pixels
uniform float uGrain;               // pixels per unit of paper
uniform float uSeed, uWobble, uScratch, uDry, uHalo;
uniform vec3 uPaper;

float hash(vec2 p) { p = fract(p * vec2(123.34, 456.21)); p += dot(p, p + 45.32); return fract(p.x * p.y); }          // the little hash from The Art of Code's shader lessons
float noise(vec2 p) {
  vec2 i = floor(p), f = fract(p); f = f * f * (3. - 2. * f);
  return mix(mix(hash(i), hash(i + vec2(1, 0)), f.x), mix(hash(i + vec2(0, 1)), hash(i + vec2(1, 1)), f.x), f.y);
}
float fbm(vec2 p) { return noise(p) * .5 + noise(p * 2.03 + 7.1) * .3 + noise(p * 4.1 + 3.7) * .2; }

vec4 soft(sampler2D t, vec2 u, float r) {
  vec2 e = r / uSize; vec4 s = texture(t, u) * .28;
  s += (texture(t, u + vec2(e.x, 0)) + texture(t, u - vec2(e.x, 0)) + texture(t, u + vec2(0, e.y)) + texture(t, u - vec2(0, e.y))) * .11;
  s += (texture(t, u + e * .7) + texture(t, u - e * .7) + texture(t, u + vec2(e.x, -e.y) * .7) + texture(t, u + vec2(-e.x, e.y) * .7)) * .07;
  return s;
}
vec3 unmul(vec4 c) { return c.a > .002 ? c.rgb / c.a : vec3(0); }

void main() {
  vec2 px = vec2(uv.x, 1. - uv.y) * uSize;
  vec2 q = px / uGrain;
  float sd = uSeed * 17.31;

  // The hand is not steady: a slow drift, and a tremor.
  vec2 drift = (vec2(noise(q * .045 + sd), noise(q * .045 + sd + 31.7)) - .5) * 2.4
             + (vec2(noise(q * .28 + sd * 1.7), noise(q * .28 + sd + 9.1)) - .5) * 1.1;
  vec2 lineOff = drift * uWobble * uGrain / uSize * vec2(1, -1);
  // Colour is laid down separately from line, so it never quite registers.
  vec2 fillOff = lineOff * .55 + (vec2(noise(q * .09 + 91. + sd), noise(q * .09 + 57. + sd)) - .5) * 1.5 * uWobble * uGrain / uSize;

  float grain = fbm(q * 1.15 + 3.), grain2 = fbm(q * 1.6 + 40.), low = noise(q * .075 + 11.);
  // Long diagonal skips, as from the side of the crayon.
  vec2 d = mat2(.819, -.574, .574, .819) * q;
  float streak = noise(vec2(d.x * .085, d.y * 1.25) + 5.) * .6 + noise(vec2(d.x * .2, d.y * 2.6) + 77.) * .4;
  streak *= .62 + .62 * noise(q * .05 + 130.);

  vec4 acc = vec4(0);
  if (uHalo > 0.) {                                    // cut-out paper edge
    float a = 0.;
    for (int i = 0; i < 16; i++) {
      float t = float(i) * .3927; vec2 o = vec2(cos(t), sin(t)) * uHalo / uSize;
      a = max(a, max(texture(uFill, uv + o).a, texture(uInk, uv + o).a));
      a = max(a, max(texture(uFill, uv + o * .5).a, texture(uInk, uv + o * .5).a));
    }
    a = smoothstep(.35, .65, a + (grain - .5) * .35);
    acc = vec4(uPaper * a, a);
  }

  vec4 f = soft(uFill, uv + fillOff, 1.1 * uGrain);
  vec3 fc = unmul(f);
  float fa = smoothstep(.40, .60, f.a + (grain - .5) * .62 + (low - .5) * .34 - .02);
  float lum = dot(fc, vec3(.3, .59, .11));
  float skip = smoothstep(.60, .70, streak + (grain2 - .5) * .16);
  // On light colours the paper shows; on dark ones the wax only thins, or a night
  // sky would look like rain.
  vec3 under = mix(fc * 1.25 + vec3(.10, .11, .15), uPaper, smoothstep(.22, .70, lum));
  fc = mix(fc, under, skip * mix(.55, .32, smoothstep(.12, .75, lum)) * uScratch);
  fc *= 1. + (low - .5) * .07 + (grain - .5) * .05;
  acc = vec4(fc, 1.) * fa + acc * (1. - fa);

  vec4 m = soft(uMarks, uv + fillOff, .8 * uGrain);
  float ma = smoothstep(.36, .62, m.a + (grain2 - .5) * .95) * min(1., m.a * 3.);
  acc = vec4(unmul(m), 1.) * ma + acc * (1. - ma);

  vec4 k = soft(uInk, uv + lineOff, .75 * uGrain);
  float ia = smoothstep(.34, .60, k.a * 1.12 + (grain - .5) * .85 * uDry - (1. - smoothstep(.3, .9, low + grain2 * .4)) * .10 * uDry);
  ia *= min(1., k.a * 4.);
  acc = vec4(unmul(k), 1.) * ia + acc * (1. - ia);
  outColor = acc;
}`;

export class Crayon {
  constructor() {
    this.canvas = document.createElement('canvas');
    const gl = this.gl = this.canvas.getContext('webgl2', { premultipliedAlpha: true, preserveDrawingBuffer: true, alpha: true, antialias: false });
    if (!gl) { console.warn('No WebGL 2 here, so the crayon draws flat.'); this.lost = true; this.max = 4096; return; }
    this.canvas.addEventListener('webglcontextlost', e => { e.preventDefault(); this.lost = true; });
    this.canvas.addEventListener('webglcontextrestored', () => { this.#setup(); this.lost = false; document.dispatchEvent(new Event('crayon')); });       // whoever keeps drawings makes them afresh
    this.#setup();
    this.max = Math.min(gl.getParameter(gl.MAX_TEXTURE_SIZE), 8192);
  }

  #setup() {
    const gl = this.gl;
    const compile = (type, src) => {
      const s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s);
      if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s));
      return s;
    };
    const prog = gl.createProgram();
    gl.attachShader(prog, compile(gl.VERTEX_SHADER, VERT));
    gl.attachShader(prog, compile(gl.FRAGMENT_SHADER, FRAG));
    gl.linkProgram(prog);
    if (!gl.getProgramParameter(prog, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(prog));
    gl.useProgram(prog);
    gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);
    const loc = gl.getAttribLocation(prog, 'p');
    gl.enableVertexAttribArray(loc); gl.vertexAttribPointer(loc, 2, gl.FLOAT, false, 0, 0);
    this.tex = ['uFill', 'uMarks', 'uInk'].map((name, i) => {
      const t = gl.createTexture(); gl.activeTexture(gl.TEXTURE0 + i); gl.bindTexture(gl.TEXTURE_2D, t);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
      gl.uniform1i(gl.getUniformLocation(prog, name), i);
      return t;
    });
    this.u = {};
    for (const n of ['uSize', 'uGrain', 'uSeed', 'uWobble', 'uScratch', 'uDry', 'uHalo', 'uPaper']) this.u[n] = gl.getUniformLocation(prog, n);
  }

  // Bake a sketch. `grain` is the size of the paper's tooth in pixels; `seed`
  // redraws the same shapes with a different hand, which is how lines boil.
  bake(sketch, { seed = 1, grain = 1, wobble = 1, scratch = 1, dry = 1, halo = 0, paper = [1, .992, .96] } = {}) {
    if (this.lost) return this.#flat(sketch, halo, paper);
    const gl = this.gl, { w, h } = sketch;
    if (this.canvas.width !== w || this.canvas.height !== h) { this.canvas.width = w; this.canvas.height = h; }
    gl.viewport(0, 0, w, h);
    gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, true);
    gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, true);
    [sketch.fillCanvas, sketch.marksCanvas, sketch.inkCanvas].forEach((c, i) => {
      gl.activeTexture(gl.TEXTURE0 + i); gl.bindTexture(gl.TEXTURE_2D, this.tex[i]);
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, c);
    });
    const u = this.u;
    gl.uniform2f(u.uSize, w, h); gl.uniform1f(u.uGrain, grain); gl.uniform1f(u.uSeed, seed);
    gl.uniform1f(u.uWobble, wobble); gl.uniform1f(u.uScratch, scratch); gl.uniform1f(u.uDry, dry);
    gl.uniform1f(u.uHalo, halo); gl.uniform3f(u.uPaper, ...paper);
    gl.disable(gl.BLEND); gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT);
    gl.drawArrays(gl.TRIANGLES, 0, 3);
    const out = document.createElement('canvas'); out.width = w; out.height = h;
    out.getContext('2d').drawImage(this.canvas, 0, 0);
    return out;
  }

  // Without a graphics card, or while the card is away: the same shapes, laid on flat. Not as pretty, but never an empty ship.
  #flat({ fillCanvas, marksCanvas, inkCanvas, w, h }, halo, paper) {
    const out = document.createElement('canvas'); out.width = w; out.height = h; const c = out.getContext('2d');
    if (halo) {
      for (let i = 0; i < 12; i++) for (const l of [fillCanvas, inkCanvas]) c.drawImage(l, Math.cos(i * Math.PI / 6) * halo, Math.sin(i * Math.PI / 6) * halo);
      c.globalCompositeOperation = 'source-in'; c.fillStyle = `rgb(${paper.map(v => Math.round(v * 255))})`; c.fillRect(0, 0, w, h); c.globalCompositeOperation = 'source-over';
    }
    for (const l of [fillCanvas, marksCanvas, inkCanvas]) c.drawImage(l, 0, 0);
    return out;
  }
}
