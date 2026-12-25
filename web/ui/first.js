// Runs before everything else and needs nothing. If the page's own script cannot start, the window does not just stay dark: a browser may have kept some old files
// that do not fit the new ones, so all of them are fetched once more. If that does not help either, the captain is told.
addEventListener('error', async e => {
  const paper = document.getElementById('sorry'); if (globalThis.ark || !paper?.hidden || !(e.target?.tagName === 'SCRIPT' || e.error instanceof SyntaxError)) return;
  const again = async () => { await Promise.allSettled(performance.getEntriesByType('resource').map(r => fetch(r.name, { cache: 'reload' }))); location.reload(); };
  if (Date.now() - (sessionStorage.dark || 0) > 60000) { sessionStorage.dark = Date.now(); return again(); }
  const say = document.createElement('p'), b = document.createElement('button'); say.textContent = e.message || 'One of the files of the page did not come.'; b.type = 'button'; b.textContent = 'Try again'; b.onclick = again; paper.append(say, b); paper.hidden = false;
}, true);
