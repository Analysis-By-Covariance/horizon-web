document.querySelectorAll('.lihat').forEach(b => b.addEventListener('click', () => {
  const isi = b.previousElementSibling;
  const buka = isi.type === 'password';
  isi.type = buka ? 'text' : 'password';
  b.textContent = buka ? 'Tutup' : 'Lihat';
  b.setAttribute('aria-pressed', buka);
}));
