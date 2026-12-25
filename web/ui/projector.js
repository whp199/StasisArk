// YouTube's own player, in a room of its own. This page has another origin than the
// ship's (localhost instead of 127.0.0.1), so a script from outside can never reach
// the ship. The two pass notes: "open" (with `wait`: ready, but it starts when the captain says so), "play", "pause", "seek" go in, the clock comes out.

const ship = `http://127.0.0.1:${location.port}`, tell = m => parent.postMessage({ projector: true, ...m }, ship);
let player = null, ready = false, wanted = null, timer = 0;
const state = () => tell({ ev: 'clock', t: player.getCurrentTime() || 0, seconds: player.getDuration() || 0, playing: player.getPlayerState() === 1, over: player.getPlayerState() === 0 });

function open({ id, t = 0, wait = false }) {
  if (!/^[\w-]{11}$/.test(id)) return tell({ ev: 'stuck', code: 2 });
  if (!ready) { wanted = { id, t, wait }; return; }
  player[wait ? 'cueVideoById' : 'loadVideoById']({ videoId: id, startSeconds: Number(t) || 0 });
}
window.onYouTubeIframeAPIReady = () => {
  player = new YT.Player('film', { width: '100%', height: '100%', host: 'https://www.youtube-nocookie.com', playerVars: { playsinline: 1, rel: 0, origin: location.origin }, events: {
    onReady() { ready = true; tell({ ev: 'ready' }); if (wanted) open(wanted); timer = timer || setInterval(state, 500); },
    onStateChange: state, onAutoplayBlocked: () => tell({ ev: 'press' }), onError: e => tell({ ev: 'stuck', code: e.data }),
  } });
};
addEventListener('message', e => {
  if (e.origin !== ship || e.source !== parent) return; const m = e.data || {};
  if (m.cmd === 'open') open(m); else if (!ready) { if (wanted && m.cmd === 'play') wanted.wait = false; } else if (m.cmd === 'play') player.playVideo(); else if (m.cmd === 'pause') player.pauseVideo(); else if (m.cmd === 'seek') player.seekTo(Number(m.t) || 0, true);
});
const s = document.createElement('script'); s.src = 'https://www.youtube.com/iframe_api'; s.onerror = () => tell({ ev: 'stuck', code: 0 }); document.head.append(s);
