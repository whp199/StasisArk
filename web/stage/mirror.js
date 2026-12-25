// The darkroom's easel. The server gives this page one scene and photographs it, so
// that a girl can see herself, something she made, or the room she is standing in.

import { draw } from './picture.js';

const canvas = Object.assign(document.querySelector('canvas'), { width: innerWidth, height: innerHeight }), answer = await fetch(`/scene/${location.search.slice(1)}`);
if (answer.ok) await draw(canvas, await answer.json());
globalThis.ready = true;
