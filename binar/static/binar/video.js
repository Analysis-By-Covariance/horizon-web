(() => {
  const tenang = matchMedia('(prefers-reduced-motion: reduce)').matches || navigator.connection?.saveData;
  const youtube = a => {
    const f = document.createElement('iframe');
    f.src = `https://www.youtube-nocookie.com/embed/${a.dataset.video}?autoplay=1&rel=0&playsinline=1`;
    f.title = 'Video BINAR';
    f.allow = 'autoplay; encrypted-media; picture-in-picture; fullscreen';
    f.allowFullscreen = true;
    f.referrerPolicy = 'strict-origin-when-cross-origin';
    a.replaceWith(f);
    f.focus();
  };
  document.querySelectorAll('a.putar').forEach(a => {
    a.addEventListener('click', e => {
      if (e.ctrlKey || e.metaKey || e.shiftKey) return;
      e.preventDefault();
      youtube(a);
    });
    if (tenang) return;
    const gambar = a.querySelector('img');
    const v = document.createElement('video');
    v.className = 'latar';
    v.muted = v.defaultMuted = v.loop = v.autoplay = v.playsInline = true;
    v.disablePictureInPicture = true;
    v.poster = gambar.src;
    v.setAttribute('aria-label', gambar.alt);
    v.src = a.dataset.berkas;
    v.addEventListener('error', () => { if (v.isConnected) v.replaceWith(a); });
    a.replaceWith(v);
    v.play().catch(() => { if (v.isConnected) v.replaceWith(a); });
  });
})();
