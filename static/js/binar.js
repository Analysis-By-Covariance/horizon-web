document.querySelectorAll('a[href="#"]').forEach(a => a.addEventListener('click', e => e.preventDefault()));
document.addEventListener('submit', e => {
  const f = e.target;
  if (f.dataset.terkirim) return e.preventDefault();
  if (e.defaultPrevented) return;
  f.dataset.terkirim = '1';
  setTimeout(() => delete f.dataset.terkirim, 5000);
});
addEventListener('pageshow', () => document.querySelectorAll('[data-terkirim]').forEach(f => delete f.dataset.terkirim));
