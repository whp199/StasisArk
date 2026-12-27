// Ford circles: on every fraction p/q of a line stands a circle with the radius 1/(2q²). Two of them
// may touch, but they never cross. L. R. Ford found that in 1938.

export const ford = (p, q) => ({ p, q, x: p / q, r: 1 / (2 * q * q) });
// The one point that two of them share, if they do: p·Q and P·q differ by exactly one.
export const touch = (a, b) => Math.abs(a.p * b.q - b.p * a.q) === 1;
export const kiss = (a, b) => { const n = a.q * a.q + b.q * b.q; return [(a.p * a.q + b.p * b.q) / n, 1 / n]; };
// 1/1, 3/2, 7/5, 17/12, 41/29 …: the best fractions for the root of two. Each touches the next, and every one of those points lies on x² + y² = 2.
export function rootTwo(n) { const all = [ford(1, 1), ford(3, 2)]; while (all.length < n) { const [a, b] = all.slice(-2); all.push(ford(2 * b.p + a.p, 2 * b.q + a.q)); } return all.slice(0, n); }
// All of them from 0 to `end`, up to this denominator, the largest first.
export function upTo(end, most) { const all = []; for (let q = 1; q <= most; q++) for (let p = 0; p <= end * q; p++) if (gcd(p, q) === 1) all.push(ford(p, q)); return all; }
const gcd = (a, b) => (b ? gcd(b, a % b) : a);
