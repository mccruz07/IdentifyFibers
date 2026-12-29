// Flat page addresses circulated with the first RC1 archive.
(() => {
  const tag=document.currentScript;
  let id;
  try { id=decodeURIComponent(location.hash.slice(1)); } catch { return; }
  const aliases=JSON.parse(tag.dataset.anchors);
  const dir=Object.prototype.hasOwnProperty.call(aliases,id)?aliases[id]:tag.dataset.route;
  location.replace(dir+(location.protocol==='file:'?'index.html':'')+location.search+location.hash);
})();
