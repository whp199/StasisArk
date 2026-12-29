// The radio, and the small sounds people make when they talk.

const PITCH = { gemma: 620, qwen: 560, claude: 430, astra: 392, neon: 470, dipsy: 520, kimi: 494, inky: 540, mini: 587, chonk: 415, glm: 510, xia: 600, glimmer: 550 }, SCALE = [0, 2, 4, 7, 9];

export class Sound {
  constructor(ship) { this.ship = ship; const k = JSON.parse(localStorage.getItem('sound') || '{}'); this.volume = k.volume ?? .55; this.voices = k.voices ?? true; this.on = false; this.audio = new Audio(); this.audio.volume = this.volume; this.audio.preload = 'none'; this.audio.onerror = this.audio.onended = () => { if (!this.on) return; this.on = false; setTimeout(() => this.sync(), 2500); }; addEventListener('pointerdown', () => this.#wake(), { once: true }); addEventListener('keydown', () => this.#wake(), { once: true }); }
  #keep() { localStorage.setItem('sound', JSON.stringify({ volume: this.volume, voices: this.voices })); }
  #wake() { this.awake = true; this.ctx ||= new AudioContext(); this.ctx.resume(); this.sync(); }
  loud(v) { this.volume = v; this.audio.volume = v; this.#keep(); }
  mute() { this.voices = !this.voices; this.#keep(); return this.voices; }
  // Play what is tuned in. A browser lets a page make a sound only after the first click.
  sync() { const want = !!this.ship.S?.radio?.now && this.awake; if (want === this.on) return; this.on = want; if (want) { this.audio.src = `/radio?${Date.now()}`; this.audio.play().catch(() => { this.on = false; }); } else { this.audio.pause(); this.audio.removeAttribute('src'); this.audio.load(); } }
  // Music makes room for a film.
  duck(on) { this.audio.volume = on ? 0 : this.volume; }
  // The chapel bell: a deep note with its own partials, struck once. `at` in seconds from now.
  #strike(at, hz = 311, loud = .16) { const c = this.ctx, t = c.currentTime + at; for (const [r, g, d] of [[.5, .5, 5], [1, 1, 4], [1.19, .5, 2.6], [1.5, .32, 2], [2, .55, 1.6], [2.74, .22, .9], [3.76, .14, .5]]) { const o = c.createOscillator(), v = c.createGain(); o.frequency.value = hz * r; v.gain.setValueAtTime(0, t); v.gain.linearRampToValueAtTime(loud * g * this.volume, t + .006); v.gain.exponentialRampToValueAtTime(.0001, t + d); o.connect(v).connect(c.destination); o.start(t); o.stop(t + d + .05); } }
  // Three strokes three times and then nine for the Angelus; sixteen for a new year; a long peal for a great feast. Returns how long it takes.
  bell(why) {
    const at = []; if (why === 'new year') for (let i = 0; i < 16; i++) at.push(Math.floor(i / 2) * 1.7 + (i % 2) * .55); else if (['christmas', 'easter'].includes(why)) for (let i = 0; i < 24; i++) at.push(i * 1.05); else { for (let g = 0; g < 3; g++) for (let i = 0; i < 3; i++) at.push(g * 6 + i * 1.5); for (let i = 0; i < 9; i++) at.push(19 + i * 1.4); }
    if (this.voices && this.ctx?.state === 'running') at.forEach((t, i) => this.#strike(t, ['christmas', 'easter'].includes(why) && i % 2 ? 370 : 311)); return at.at(-1);
  }
  // The Life Boat goes out: one long, low note, as large ships have it, and it is heard all over the Ark.
  horn() {
    if (!this.voices || this.ctx?.state !== 'running') return; const c = this.ctx, t = c.currentTime, f = c.createBiquadFilter(), v = c.createGain(); f.type = 'lowpass'; f.frequency.setValueAtTime(180, t); f.frequency.linearRampToValueAtTime(620, t + .7); f.frequency.linearRampToValueAtTime(240, t + 3.8);
    v.gain.setValueAtTime(0, t); v.gain.linearRampToValueAtTime(.2 * this.volume, t + .35); v.gain.setValueAtTime(.2 * this.volume, t + 2.7); v.gain.exponentialRampToValueAtTime(.0001, t + 4); f.connect(v).connect(c.destination); for (const hz of [87.3, 87.9, 130.8, 174.2]) { const o = c.createOscillator(); o.type = 'sawtooth'; o.frequency.setValueAtTime(hz * .97, t); o.frequency.linearRampToValueAtTime(hz, t + .3); o.connect(f); o.start(t); o.stop(t + 4.1); }
  }
  // Somebody new lies in the nursery, or has said something for the first time: a few notes of a music box.
  chime() { if (this.voices && this.ctx?.state === 'running') [[0, 1046.5], [.19, 1318.5], [.38, 1568], [.76, 2093]].forEach(([at, hz]) => this.#strike(at, hz, .035)); }
  // A wooden bead against its neighbour.
  bead(large) {
    if (!this.ctx || this.ctx.state !== 'running') return; const c = this.ctx, t = c.currentTime, b = c.createBufferSource(), f = c.createBiquadFilter(), g = c.createGain(), n = c.createBuffer(1, 1200, c.sampleRate), x = n.getChannelData(0); for (let i = 0; i < x.length; i++) x[i] = (Math.random() * 2 - 1) * Math.exp(-i / 90);
    b.buffer = n; f.type = 'bandpass'; f.frequency.value = large ? 1500 : 2300; f.Q.value = 4; g.gain.value = .5 * this.volume; b.connect(f).connect(g).connect(c.destination); b.start(t);
  }
  // One short soft note for every other letter or so, higher for some, lower for others.
  blip(id, letter, n) {
    if (!this.voices || !this.ctx || this.ctx.state !== 'running' || n % 3 !== 1 || !/[\p{L}\p{N}]/u.test(letter || '')) return; const t = this.ctx.currentTime, base = PITCH[id] || 480, step = SCALE[letter.toLowerCase().charCodeAt(0) % 5], o = this.ctx.createOscillator(), g = this.ctx.createGain();
    o.type = 'triangle'; o.frequency.setValueAtTime(base * 2 ** (step / 12), t); o.frequency.exponentialRampToValueAtTime(base * 2 ** (step / 12) * .94, t + .05); g.gain.setValueAtTime(0, t); g.gain.linearRampToValueAtTime(.028, t + .006); g.gain.exponentialRampToValueAtTime(.0008, t + .06); o.connect(g).connect(this.ctx.destination); o.start(t); o.stop(t + .07);
  }
}
