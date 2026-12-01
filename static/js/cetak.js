const tombol = document.querySelector('.cetak');
tombol?.addEventListener('click', () => print());
addEventListener('beforeprint', () => document.querySelectorAll('details').forEach(d => { d.dataset.buka = d.open; d.open = true; }));
addEventListener('afterprint', () => document.querySelectorAll('details').forEach(d => { d.open = d.dataset.buka === 'true'; }));
