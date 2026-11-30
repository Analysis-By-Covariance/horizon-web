(() => {
  const akar = document.getElementById('skrining');
  const demo = akar.hasAttribute('data-demo');
  const izin = akar.hasAttribute('data-kamera');
  const layar = akar.querySelector('.layar');
  const langkah = akar.querySelector('.langkah');
  const video = akar.querySelector('video');
  const berhenti = akar.querySelector('.berhenti');
  const lewati = akar.querySelector('.lewati');
  const dengar = akar.querySelector('.dengar');

  const BENTUK = {
    bintang: '<polygon points="50,6 61,38 95,38 68,58 78,91 50,71 22,91 32,58 5,38 39,38"/>',
    awan: '<path d="M26 76a18 18 0 0 1-2-36 24 24 0 0 1 46-6 21 21 0 0 1 4 42z"/>',
    bulat: '<circle cx="50" cy="50" r="38"/>',
    kotak: '<rect x="15" y="15" width="70" height="70"/>',
    segitiga: '<polygon points="50,10 92,86 8,86"/>',
  };
  const gambar = b => `<svg class="bentuk" viewBox="0 0 100 100" role="img" aria-label="${b}">${BENTUK[b]}</svg>`;
  const tidur = ms => new Promise(r => setTimeout(r, ms));
  const acak = a => {
    for (let i = a.length - 1; i > 0; i--) {
      const j = Math.floor(Math.random() * (i + 1));
      [a[i], a[j]] = [a[j], a[i]];
    }
    return a;
  };
  const buatKode = () => {
    if (crypto.randomUUID) return crypto.randomUUID();
    const b = crypto.getRandomValues(new Uint8Array(16));
    b[6] = (b[6] & 15) | 64;
    b[8] = (b[8] & 63) | 128;
    const h = [...b].map(x => x.toString(16).padStart(2, '0')).join('');
    return `${h.slice(0, 8)}-${h.slice(8, 12)}-${h.slice(12, 16)}-${h.slice(16, 20)}-${h.slice(20)}`;
  };

  class Dilewati extends Error {}
  class Dihentikan extends Error {}
  let batal = null;
  let tolak = null;
  const data = { kode: buatKode(), game: {}, bantuan: {}, kamera: null };
  let sedang = null;
  let kamera = null;
  let berjalan = false;

  const hentikan = galat => {
    batal = galat;
    tolak?.(galat);
  };
  const tunggu = janji => new Promise((ok, gagal) => {
    if (batal) return gagal(batal);
    tolak = gagal;
    janji.then(v => { if (!batal) ok(v); }, gagal);
  });
  const klik = tombol => tunggu(new Promise(r => tombol.addEventListener('click', r, { once: true })));

  const bicara = () => {
    if (!('speechSynthesis' in window)) return;
    const teks = [...layar.querySelectorAll('h1, p')].map(e => e.textContent.trim()).join(' ');
    const kata = new SpeechSynthesisUtterance(teks);
    kata.lang = 'id-ID';
    kata.rate = .9;
    speechSynthesis.cancel();
    speechSynthesis.speak(kata);
  };
  const diam = () => { if ('speechSynthesis' in window) speechSynthesis.cancel(); };

  const tampil = (judul, teks, isi, tombol) => {
    layar.innerHTML = `<h1 tabindex="-1">${judul}</h1><p>${teks}</p>${isi || ''}${tombol ? `<button class="btn utama" type="button">${tombol}</button>` : ''}`;
    layar.querySelector('h1').focus();
    return layar.querySelector('.utama');
  };

  const terlihat = async () => {
    while (document.hidden) await tunggu(tidur(200));
  };

  const satu = async (bentuk, target, lama, jeda) => {
    for (;;) {
      await terlihat();
      const papan = layar.querySelector('.papan');
      const tombol = layar.querySelector('.tekan');
      let waktu = null;
      let terganggu = false;
      papan.innerHTML = gambar(bentuk);
      const mulai = performance.now();
      const tekan = e => {
        if (waktu !== null) return;
        waktu = Math.max(0, Math.round(e.timeStamp - mulai));
        tombol.classList.add('aktif');
        setTimeout(() => tombol.classList.remove('aktif'), 120);
      };
      const kunci = e => {
        if (e.code !== 'Space') return;
        e.preventDefault();
        if (!e.repeat) tekan(e);
      };
      const sembunyi = () => { if (document.hidden) terganggu = true; };
      const sentuh = e => { e.preventDefault(); tekan(e); };
      tombol.addEventListener('pointerdown', sentuh);
      document.addEventListener('keydown', kunci);
      document.addEventListener('visibilitychange', sembunyi);
      try {
        await tunggu(tidur(lama));
        papan.innerHTML = '';
        await tunggu(tidur(jeda));
      } finally {
        tombol.removeEventListener('pointerdown', sentuh);
        document.removeEventListener('keydown', kunci);
        document.removeEventListener('visibilitychange', sembunyi);
      }
      if (!terganggu) return { target, waktu };
    }
  };

  const urutan = (jumlah, jarang, ada) => {
    for (;;) {
      const a = acak([...Array(jarang).fill(true), ...Array(jumlah - jarang).fill(false)]);
      if (!a.some((v, i) => v && a[i + 1] && a[i + 2])) return a.map(ada);
    }
  };

  const gameTekan = aturan => async () => {
    const mulaiTekan = tampil(aturan.judul, aturan.teks, `<div class="contoh">${gambar(aturan.contoh)}</div>`, 'Coba dulu');
    await klik(mulaiTekan);
    diam();
    for (;;) {
      layar.innerHTML = `<p class="petunjuk" aria-live="polite">Latihan</p><div class="papan"></div><button class="tekan" type="button">Tekan</button>`;
      const pesan = layar.querySelector('.petunjuk');
      let benar = 0;
      for (const b of aturan.latihan) {
        const t = await satu(b, aturan.target(b), 1100, 700);
        const ok = t.target === (t.waktu !== null);
        benar += ok;
        pesan.textContent = ok ? 'Bagus!' : aturan.ingat;
      }
      if (benar >= aturan.latihan.length - 1) break;
      const ulang = tampil('Coba sekali lagi, ya.', aturan.teks, `<div class="contoh">${gambar(aturan.contoh)}</div>`, 'Ulangi latihan');
      await klik(ulang);
    }
    await klik(tampil('Siap?', 'Sekarang gamenya dimulai.', '', 'Mulai'));
    layar.innerHTML = `<p class="petunjuk">${aturan.pendek}</p><div class="papan"></div><button class="tekan" type="button">Tekan</button><div class="maju"><i></i></div>`;
    const maju = layar.querySelector('.maju i');
    const daftar = aturan.daftar();
    const trial = [];
    data.game[aturan.kode] = { trial, durasi: 0 };
    const mulai = performance.now();
    kamera?.mulai();
    try {
      await tunggu(tidur(800));
      for (const b of daftar) {
        trial.push(await satu(b, aturan.target(b), 800, 700 + Math.floor(Math.random() * 300)));
        maju.style.width = `${trial.length / daftar.length * 100}%`;
      }
    } finally {
      kamera?.jeda();
      data.game[aturan.kode].durasi = Math.round((performance.now() - mulai) / 1000);
    }
  };

  const gameMemori = async () => {
    await klik(tampil('Ingat urutannya.', 'Lihat kotak yang menyala. Lalu tekan kotak dengan urutan yang sama.', '', 'Mulai'));
    diam();
    layar.innerHTML = `<p class="petunjuk" aria-live="polite"></p><div class="petak">${Array.from({ length: 9 }, (_, i) => `<button type="button" aria-label="Kotak ${i + 1}" disabled></button>`).join('')}</div>`;
    const pesan = layar.querySelector('.petunjuk');
    const petak = [...layar.querySelectorAll('.petak button')];
    const trial = [];
    const mulai = performance.now();
    data.game.memori = { trial, durasi: 0 };
    kamera?.mulai();
    const main = async panjang => {
      for (;;) {
        await terlihat();
        let terganggu = false;
        const sembunyi = () => { if (document.hidden) terganggu = true; };
        document.addEventListener('visibilitychange', sembunyi);
        const pola = acak([...petak.keys()]).slice(0, panjang);
        try {
          pesan.textContent = 'Lihat dulu';
          await tunggu(tidur(900));
          for (const i of pola) {
            petak[i].classList.add('nyala');
            await tunggu(tidur(650));
            petak[i].classList.remove('nyala');
            await tunggu(tidur(300));
          }
        } finally {
          document.removeEventListener('visibilitychange', sembunyi);
        }
        if (terganggu) continue;
        pesan.textContent = 'Sekarang giliranmu';
        petak.forEach(p => { p.disabled = false; });
        let benar = true;
        try {
          for (const i of pola) {
            const pilih = await tunggu(new Promise(r => {
              petak.forEach((p, n) => { p.onclick = () => r(n); });
            }));
            petak[pilih].classList.add('pilih');
            setTimeout(() => petak[pilih].classList.remove('pilih'), 200);
            if (pilih !== i) { benar = false; break; }
          }
        } finally {
          petak.forEach(p => { p.disabled = true; p.onclick = null; });
        }
        pesan.textContent = benar ? 'Bagus!' : 'Tidak apa-apa, lanjut.';
        await tunggu(tidur(900));
        return benar;
      }
    };
    try {
      for (let panjang = 2; panjang <= (demo ? 4 : 7); panjang++) {
        let berhasil = false;
        for (let coba = 0; coba < 2; coba++) {
          const benar = await main(panjang);
          trial.push({ panjang, benar });
          berhasil ||= benar;
        }
        if (!berhasil) break;
      }
    } finally {
      kamera?.jeda();
      data.game.memori.durasi = Math.round((performance.now() - mulai) / 1000);
    }
  };

  const lain = ['bulat', 'kotak', 'segitiga'];
  const perhatian = {
    kode: 'perhatian',
    judul: 'Cari bintang.',
    teks: 'Tekan tombol saat bintang muncul. Jangan tekan kalau yang muncul bukan bintang.',
    pendek: 'Tekan saat bintang muncul.',
    ingat: 'Tekan hanya saat bintang muncul.',
    contoh: 'bintang',
    latihan: ['bintang', 'bulat', 'bintang', 'kotak', 'bintang'],
    target: b => b === 'bintang',
    daftar: () => urutan(demo ? 12 : 48, demo ? 4 : 15, v => (v ? 'bintang' : lain[Math.floor(Math.random() * 3)])),
  };
  const impuls = {
    kode: 'impuls',
    judul: 'Awas, ada awan.',
    teks: 'Tekan tombol setiap bintang muncul. Jangan tekan saat awan muncul.',
    pendek: 'Jangan tekan saat awan muncul.',
    ingat: 'Tekan bintang, tahan saat awan.',
    contoh: 'awan',
    latihan: ['bintang', 'bintang', 'awan', 'bintang', 'awan'],
    target: b => b === 'bintang',
    daftar: () => urutan(demo ? 12 : 40, demo ? 3 : 10, v => (v ? 'awan' : 'bintang')),
  };
  const GAME = [['perhatian', gameTekan(perhatian)], ['impuls', gameTekan(impuls)], ['memori', gameMemori]];

  const siapkanKamera = async () => {
    if (!izin) return;
    const isi = '<div class="pilihan"><button class="btn utama" type="button">Nyalakan kamera</button><button class="btn outline tanpa" type="button">Tanpa kamera</button></div>';
    tampil('Nyalakan kamera.', 'Duduk supaya wajah dan bahumu terlihat. Gambarmu tidak disimpan dan tidak dikirim.', isi);
    const pakai = await tunggu(new Promise(r => {
      layar.querySelector('.utama').onclick = () => r(true);
      layar.querySelector('.tanpa').onclick = () => r(false);
    }));
    if (!pakai) return;
    const tanpa = tampil('Tunggu sebentar.', 'Kamera sedang disiapkan. Pertama kali bisa sampai satu menit.', '', 'Main tanpa kamera');
    try {
      const { buka } = await import(akar.dataset.modul);
      const siap = buka(video);
      const waktu = tidur(120000).then(() => { throw new Error('lama'); });
      const memilih = new Promise(r => tanpa.addEventListener('click', () => r(null), { once: true }));
      siap.catch(() => {});
      kamera = await tunggu(Promise.race([siap, waktu, memilih])).catch(e => {
        siap.then(k => k.tutup(), () => {});
        throw e;
      });
      if (kamera) video.hidden = false;
      else siap.then(k => k.tutup(), () => {});
    } catch (e) {
      if (e instanceof Dihentikan) throw e;
      kamera = null;
      await klik(tampil('Kamera tidak menyala.', 'Tidak apa-apa. Kamu tetap bisa main.', '', 'Lanjut'));
    }
  };

  const tutupKamera = () => {
    if (!kamera) return;
    data.kamera = kamera.tutup();
    kamera = null;
    video.hidden = true;
  };

  const kirim = async () => {
    for (;;) {
      tampil('Tunggu sebentar.', 'Hasil mainmu sedang disimpan.');
      let gagal = 'Periksa internetmu, lalu coba lagi.';
      try {
        const jawab = await fetch(akar.dataset.kirim, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json', 'X-CSRFToken': document.cookie.match(/(?:^|; )csrftoken=([^;]+)/)?.[1] || akar.dataset.csrf },
          body: JSON.stringify(data),
          redirect: 'manual',
        });
        if (jawab.ok) return true;
        if (jawab.status === 400) return false;
        if (jawab.type === 'opaqueredirect' || jawab.status === 403) gagal = 'Waktunya habis. Masuk lagi di tab lain, lalu coba lagi.';
      } catch {
      }
      const tombol = tampil('Belum tersimpan.', gagal, '', 'Coba lagi');
      await new Promise(r => tombol.addEventListener('click', r, { once: true }));
    }
  };

  const jalan = async () => {
    const pulang = `<a class="btn" href="${akar.dataset.pulang}">Selesai</a>`;
    try {
      await klik(tampil('Yuk, main game!', demo ? 'Ini hanya contoh. Hasilnya tidak disimpan.' : 'Ada 3 game. Kamu boleh berhenti kapan saja.', '', 'Mulai'));
      berjalan = true;
      berhenti.hidden = false;
      await siapkanKamera();
      for (const [i, [kode, main]] of GAME.entries()) {
        langkah.textContent = `Game ${i + 1} dari ${GAME.length}`;
        sedang = kode;
        lewati.hidden = false;
        try {
          await main();
        } catch (e) {
          if (!(e instanceof Dilewati)) throw e;
          batal = null;
        }
        diam();
        lewati.hidden = true;
        sedang = null;
        if (i < GAME.length - 1) {
          langkah.textContent = '';
          await klik(tampil('Hebat!', 'Istirahat sebentar, ya. Kalau sudah siap, lanjut.', '', 'Lanjut'));
        }
      }
    } catch (e) {
      if (!(e instanceof Dihentikan)) console.error(e);
    }
    batal = null;
    sedang = null;
    diam();
    tutupKamera();
    langkah.textContent = '';
    berhenti.hidden = lewati.hidden = dengar.hidden = true;
    if (demo) {
      berjalan = false;
      tampil('Demo selesai!', 'Hasil demo tidak disimpan. Untuk skrining, guru perlu mendaftar dulu.', pulang);
      return;
    }
    const ada = Object.values(data.game).some(g => g.trial.length);
    const simpan = ada && await kirim();
    berjalan = false;
    tampil(simpan ? 'Hore, selesai!' : 'Sampai jumpa!', simpan ? 'Terima kasih sudah bermain.' : 'Mainnya belum cukup untuk disimpan. Kamu boleh main lagi nanti.', pulang);
  };

  lewati.addEventListener('click', () => hentikan(new Dilewati()));
  berhenti.addEventListener('click', () => {
    if (confirm('Berhenti bermain?')) hentikan(new Dihentikan());
  });
  dengar.addEventListener('click', () => {
    if (sedang) data.bantuan[sedang] = (data.bantuan[sedang] || 0) + 1;
    bicara();
  });
  if (!('speechSynthesis' in window)) dengar.hidden = true;
  addEventListener('beforeunload', e => { if (berjalan && !demo) e.preventDefault(); });
  addEventListener('pagehide', diam);
  jalan();
})();
