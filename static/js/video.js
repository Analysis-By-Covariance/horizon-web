(() => {
  const tenang = matchMedia('(prefers-reduced-motion: reduce)').matches || navigator.connection?.saveData;
  const buat = a => {
    const gambar = a.querySelector('img');
    const v = document.createElement('video');
    v.muted = v.defaultMuted = v.autoplay = v.playsInline = true;
    v.disablePictureInPicture = true;
    v.poster = gambar.src;
    v.setAttribute('aria-label', gambar.alt);
    v.src = a.href;
    return v;
  };
  document.querySelectorAll('a.putar').forEach(a => {
    a.addEventListener('click', e => {
      if (e.ctrlKey || e.metaKey || e.shiftKey) return;
      e.preventDefault();
      const v = buat(a);
      v.controls = true;
      a.replaceWith(v);
      v.focus();
    });
    if (tenang) return;
    const v = buat(a);
    v.className = 'latar';
    v.loop = true;
    v.addEventListener('error', () => { if (v.isConnected) v.replaceWith(a); });
    a.replaceWith(v);
    v.play().catch(() => { if (v.isConnected) v.replaceWith(a); });
  });
})();
