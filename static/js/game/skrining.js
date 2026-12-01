(() => {
  const akar = document.getElementById('skrining');
  const demo = akar.hasAttribute('data-demo');
  const modeLatihan = akar.dataset.latihan || '';
  const singkat = demo || modeLatihan !== '';
  const izin = akar.hasAttribute('data-kamera');
  const layar = akar.querySelector('.layar');
  const langkah = akar.querySelector('.langkah');
  const tahap = akar.querySelector('.tahap');
  const video = akar.querySelector('video');
  const berhenti = akar.querySelector('.berhenti');
  const lewati = akar.querySelector('.lewati');
  const dengar = akar.querySelector('.dengar');

  const BENTUK = {
    bintang: '<polygon points="50,6 61,38 95,38 68,58 78,91 50,71 22,91 32,58 5,38 39,38"/>',
    bom: '<circle cx="50" cy="54" r="32"/><rect x="44" y="14" width="12" height="12" rx="2"/><path d="M50 14 Q62 4 70 10" fill="none" stroke="currentColor" stroke-width="5" stroke-linecap="round"/>',
    bulat: '<circle cx="50" cy="50" r="36"/>',
    kotak: '<rect x="16" y="16" width="68" height="68" rx="8"/>',
  };

  const gambar = (b, kelasLain = '') =>
    `<svg class="bentuk ${kelasLain}" viewBox="0 0 100 100" role="img" aria-label="${b}">${BENTUK[b]}</svg>`;

  const tidur = (ms) => new Promise((r) => setTimeout(r, ms));

  const acak = (a) => {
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
    const h = [...b].map((x) => x.toString(16).padStart(2, '0')).join('');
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

  const hentikan = (galat) => {
    batal = galat;
    tolak?.(galat);
  };

  const tunggu = (janji) =>
    new Promise((ok, gagal) => {
      if (batal) return gagal(batal);
      tolak = gagal;
      janji.then((v) => {
        if (!batal) ok(v);
      }, gagal);
    });

  const klik = (tombol) =>
    tunggu(new Promise((r) => tombol.addEventListener('click', r, { once: true })));

  // Text-to-speech
  const bicara = () => {
    if (!('speechSynthesis' in window)) return;
    const teks = [...layar.querySelectorAll('h1, p, .daftar-game li, .siap')]
      .map((e) => e.textContent.trim())
      .join(' ');
    const kata = new SpeechSynthesisUtterance(teks);
    kata.lang = 'id-ID';
    kata.rate = 0.92;
    speechSynthesis.cancel();
    speechSynthesis.speak(kata);
  };

  const diam = () => {
    if ('speechSynthesis' in window) speechSynthesis.cancel();
  };

  // Helper tampilan
  const tampil = (judulHTML, teks, isi, tombol) => {
    layar.innerHTML = `
      <h1 tabindex="-1">${judulHTML}</h1>
      <p class="sub-teks">${teks}</p>
      ${isi || ''}
      ${tombol ? `<button class="btn utama" type="button">${tombol}</button>` : ''}
    `;
    layar.querySelector('h1').focus();
    return layar.querySelector('.utama');
  };

  const terlihat = async () => {
    while (document.hidden) await tunggu(tidur(200));
  };

  // Game 1: cari bintang
  const satuStimulusG1 = async (bentuk, target, lama, jeda, graceMs = 300) => {
    for (;;) {
      await terlihat();
      const papan = layar.querySelector('.papan');
      const tombol = layar.querySelector('.tekan');
      let waktu = null;
      let jumlahTekan = 0;
      let kunciInput = false;
      let terganggu = false;

      papan.innerHTML = gambar(bentuk, target ? '' : 'lain');
      const mulai = performance.now();

      const tekan = (e) => {
        if (kunciInput) return;
        jumlahTekan += 1;
        // Catat hanya tekanan pertama; tekanan ke-2 dst dihitung sebagai spam
        if (waktu !== null) return;
        waktu = Math.max(0, Math.round(e.timeStamp - mulai));
        tombol.classList.add('aktif');
        setTimeout(() => tombol.classList.remove('aktif'), 130);
      };

      const kunci = (e) => {
        if (e.code !== 'Space') return;
        e.preventDefault();
        if (!e.repeat) tekan(e);
      };
      const sembunyi = () => {
        if (document.hidden) terganggu = true;
      };
      const sentuh = (e) => {
        e.preventDefault();
        tekan(e);
      };

      tombol.addEventListener('pointerdown', sentuh);
      papan.addEventListener('pointerdown', sentuh);
      document.addEventListener('keydown', kunci);
      document.addEventListener('visibilitychange', sembunyi);

      const sisaJeda = Math.max(250, jeda - graceMs);
      try {
        // 1. Gambar tampil selama 1000 ms
        await tunggu(tidur(lama));
        // 2. Gambar menghilang, tapi jendela respons masih terbuka 300 ms (grace period)
        papan.innerHTML = '';
        await tunggu(tidur(graceMs));
        // 3. Kunci input di sisa jeda kosong agar klik telat tidak nyasar
        kunciInput = true;
        await tunggu(tidur(sisaJeda));
      } finally {
        tombol.removeEventListener('pointerdown', sentuh);
        papan.removeEventListener('pointerdown', sentuh);
        document.removeEventListener('keydown', kunci);
        document.removeEventListener('visibilitychange', sembunyi);
      }

      if (!terganggu) return { target, waktu, jumlahTekan };
    }
  };

  const buatUrutanBintang = (jumlahPerBlok) => {
    const semua = [];
    for (let b = 1; b <= 3; b++) {
      const jumlahBintang = Math.round(jumlahPerBlok * 0.75);
      const jumlahBom = jumlahPerBlok - jumlahBintang;
      const blok = acak([
        ...Array(jumlahBintang).fill('bintang'),
        ...Array(jumlahBom).fill('bom'),
      ]);
      blok.forEach((bentuk) => semua.push({ blok: b, bentuk }));
    }
    return semua;
  };

  const gameCariBintang = async () => {
    const tombolCoba = tampil(
      'Cari <span class="gold-underline">bintang.</span>',
      'Tekan tombol satu kali saat bintang muncul. Jangan tekan kalau yang muncul bukan bintang.',
      `<div class="contoh">${gambar('bintang')}</div>`,
      'Coba dulu'
    );
    await klik(tombolCoba);
    diam();

    // Latihan singkat 4 percobaan (maksimal 3x sesi latihan agar tidak terjebak loop)
    const latihan = ['bintang', 'bom', 'bintang', 'bom'];
    let percobaanLatihan = 0;

    for (;;) {
      percobaanLatihan += 1;
      layar.innerHTML = `
        <p class="petunjuk" aria-live="polite">Latihan dulu, ya</p>
        <div class="papan"></div>
        <button class="tekan" type="button">Tekan</button>
      `;
      const pesan = layar.querySelector('.petunjuk');
      let benar = 0;
      let pernahSpam = false;

      for (const b of latihan) {
        const hasil = await satuStimulusG1(b, b === 'bintang', 1100, 750, 300);
        const spam = hasil.jumlahTekan >= 2;
        const ok = !spam && hasil.target === (hasil.waktu !== null);
        benar += ok ? 1 : 0;

        if (spam) {
          pernahSpam = true;
          pesan.textContent = 'Jangan ditekan berkali-kali, ya. Cukup tekan satu kali saat bintang muncul.';
          await tunggu(tidur(950));
        } else {
          pesan.textContent = ok ? 'Bagus!' : 'Tekan hanya saat bintang muncul.';
        }
      }

      if (benar >= 3 || percobaanLatihan >= 3) break;

      const pesanUlang = pernahSpam
        ? 'Jangan menekan tombol berkali-kali secara asal. Tekan satu kali hanya saat bintang muncul.'
        : 'Tekan tombol satu kali hanya saat bintang muncul.';

      const ulang = tampil(
        'Coba sekali lagi, ya.',
        pesanUlang,
        `<div class="contoh">${gambar('bintang')}</div>`,
        'Ulangi latihan'
      );
      await klik(ulang);
    }

    await klik(tampil('Siap?', 'Sekarang permainan utama dimulai.', '', 'Mulai'));

    layar.innerHTML = `
      <p class="petunjuk">Tekan saat bintang muncul.</p>
      <div class="papan"></div>
      <button class="tekan" type="button">Tekan</button>
      <div class="maju"><i></i></div>
    `;
    const pesanUtama = layar.querySelector('.petunjuk');
    const maju = layar.querySelector('.maju i');
    // Demo: 3 blok x 6 = 18 gambar | Full: 3 blok x 20 = 60 gambar (~2 menit)
    const daftar = buatUrutanBintang(singkat ? 6 : 20);
    const trial = [];
    data.game.perhatian = { trial, durasi: 0 };

    const mulai = performance.now();
    kamera?.mulai();
    try {
      await tunggu(tidur(700));
      for (const item of daftar) {
        const res = await satuStimulusG1(
          item.bentuk,
          item.bentuk === 'bintang',
          1000,
          700 + Math.floor(Math.random() * 200),
          300
        );
        if (res.jumlahTekan >= 2) {
          pesanUtama.textContent = 'Pelan-pelan, tekan satu kali saja saat bintang muncul.';
        } else {
          pesanUtama.textContent = 'Tekan saat bintang muncul.';
        }
        trial.push({
          target: res.target,
          waktu: res.waktu,
          tekan: res.jumlahTekan,
        });
        maju.style.width = `${(trial.length / daftar.length) * 100}%`;
      }
    } finally {
      kamera?.jeda();
      data.game.perhatian.durasi = Math.round((performance.now() - mulai) / 1000);
    }

  };

  // Game 2: sortir kartu
  const buatDekSortir = (fase) => {
    const jumlah = singkat ? 6 : 12;
    const pool =
      fase === 1
        ? [
            { warna: 'red', bentuk: 'circle' },
            { warna: 'red', bentuk: 'square' },
            { warna: 'blue', bentuk: 'circle' },
            { warna: 'blue', bentuk: 'square' },
          ]
        : [
            // Fase 2 memakai kartu konflik agar kesalahan aturan lama (perseveratif) terdeteksi jelas
            { warna: 'red', bentuk: 'square' },
            { warna: 'blue', bentuk: 'circle' },
          ];

    const dek = [];
    for (let i = 0; i < jumlah; i++) dek.push(pool[i % pool.length]);
    return acak(dek);
  };

  const satuKartuSortir = async (kartu, fase) => {
    await terlihat();
    const kiriBtn = layar.querySelector('.sort-bin.kiri');
    const kananBtn = layar.querySelector('.sort-bin.kanan');
    const shapeEl = layar.querySelector('#g2-shape');
    const pesan = layar.querySelector('.petunjuk');

    shapeEl.className = `shape-${kartu.bentuk} shape-${kartu.warna}`;
    pesan.textContent = fase === 1 ? 'Pilah menurut warna' : 'Pilah menurut bentuk';

    const mulai = performance.now();
    let tekanKunci = null;
    let saat = mulai;
    let pilihan;
    try {
      pilihan = await tunggu(
        new Promise((resolve) => {
          const pilih = (sisi, e) => {
            saat = e.timeStamp;
            resolve(sisi);
          };
          tekanKunci = (e) => {
            if (e.key !== 'ArrowLeft' && e.key !== 'ArrowRight') return;
            e.preventDefault();
            if (!e.repeat) pilih(e.key === 'ArrowLeft' ? 'left' : 'right', e);
          };
          kiriBtn.onclick = (e) => pilih('left', e);
          kananBtn.onclick = (e) => pilih('right', e);
          document.addEventListener('keydown', tekanKunci);
        })
      );
    } finally {
      kiriBtn.onclick = null;
      kananBtn.onclick = null;
      document.removeEventListener('keydown', tekanKunci);
    }

    const waktuDetik = Math.min(30, Math.max(0, (saat - mulai) / 1000));
    const targetBenar =
      fase === 1
        ? kartu.warna === 'red'
          ? 'left'
          : 'right'
        : kartu.bentuk === 'circle'
        ? 'left'
        : 'right';

    const benar = pilihan === targetBenar;
    const aturanLama = kartu.warna === 'red' ? 'left' : 'right';
    const perseveratif = fase === 2 && !benar && pilihan === aturanLama;

    pesan.textContent = benar ? 'Bagus!' : 'Kurang tepat';
    await tunggu(tidur(320));

    return {
      fase,
      benar,
      waktu: Number(waktuDetik.toFixed(3)),
      perseveratif,
    };
  };

  const gameSortirKartu = async () => {
    const ilustrasi = `
      <div class="contoh">
        <div class="mini-sort-preview">
          <span class="mini-bin">← Merah</span>
          <span class="mini-dot"></span>
          <span class="mini-bin">Biru →</span>
        </div>
      </div>
    `;
    const mulaiCoba = tampil(
      'Sortir <span class="gold-underline">kartu.</span>',
      'Pilih kotak kiri atau kanan sesuai aturan warna. Di tengah permainan, aturan akan berganti ke bentuk.',
      ilustrasi,
      'Coba dulu'
    );
    await klik(mulaiCoba);
    diam();

    // Latihan singkat 3 kartu warna
    layar.innerHTML = `
      <div class="sort-bins">
        <button type="button" class="sort-bin kiri"><span class="bin-arrow">←</span><strong>Merah</strong></button>
        <button type="button" class="sort-bin kanan"><span class="bin-arrow">→</span><strong>Biru</strong></button>
      </div>
      <p class="petunjuk" aria-live="polite">Latihan warna dulu</p>
      <div class="papan"><div id="g2-shape" class="shape-circle shape-red"></div></div>
    `;
    for (const k of [
      { warna: 'red', bentuk: 'circle' },
      { warna: 'blue', bentuk: 'square' },
      { warna: 'red', bentuk: 'square' },
    ]) {
      await satuKartuSortir(k, 1);
    }

    await klik(tampil('Siap?', 'Sekarang permainan sortir kartu dimulai.', '', 'Mulai'));

    const trial = [];
    data.game.fleksibel = { trial, durasi: 0 };
    const mulai = performance.now();
    kamera?.mulai();

    try {
      // Fase 1: Warna
      layar.innerHTML = `
        <div class="sort-bins">
          <button type="button" class="sort-bin kiri"><span class="bin-arrow">←</span><strong>Merah</strong></button>
          <button type="button" class="sort-bin kanan"><span class="bin-arrow">→</span><strong>Biru</strong></button>
        </div>
        <p class="petunjuk" aria-live="polite">Pilah menurut warna</p>
        <div class="papan"><div id="g2-shape" class="shape-circle shape-red"></div></div>
      `;
      for (const k of buatDekSortir(1)) {
        trial.push(await satuKartuSortir(k, 1));
      }

      kamera?.jeda();

      // Layar Transisi Tunggal (1 Fokus Visual)
      const lanjutFase2 = tampil(
        'Aturan baru: <span class="gold-underline">Bentuk!</span>',
        'Abaikan warna. Kiri untuk Lingkaran, kanan untuk Persegi.',
        '',
        'Lanjut'
      );
      await klik(lanjutFase2);
      diam();

      kamera?.mulai();

      // Fase 2: Bentuk
      layar.innerHTML = `
        <div class="sort-bins">
          <button type="button" class="sort-bin kiri"><span class="bin-arrow">←</span><strong>Lingkaran</strong></button>
          <button type="button" class="sort-bin kanan"><span class="bin-arrow">→</span><strong>Persegi</strong></button>
        </div>
        <p class="petunjuk" aria-live="polite">Pilah menurut bentuk</p>
        <div class="papan"><div id="g2-shape" class="shape-circle shape-red"></div></div>
      `;
      for (const k of buatDekSortir(2)) {
        trial.push(await satuKartuSortir(k, 2));
      }
    } finally {
      kamera?.jeda();
      data.game.fleksibel.durasi = Math.round((performance.now() - mulai) / 1000);
    }

  };

  // Game 3: ingat urutan kotak
  const gameMemori = async () => {
    const ilustrasi = `
      <div class="contoh">
        <div class="mini-grid-preview">
          <span></span><span class="lit"></span><span></span>
          <span></span><span></span><span></span>
          <span class="lit"></span><span></span><span></span>
        </div>
      </div>
    `;
    const mulaiCoba = tampil(
      'Ingat <span class="gold-underline">urutan</span> kotak.',
      'Perhatikan kotak yang menyala, lalu tekan kembali dalam urutan yang sama.',
      ilustrasi,
      'Mulai'
    );
    await klik(mulaiCoba);
    diam();

    layar.innerHTML = `
      <p class="petunjuk" aria-live="polite"></p>
      <div class="petak">
        ${Array.from({ length: 9 }, (_, i) => `<button type="button" aria-label="Kotak ${i + 1}" disabled></button>`).join('')}
      </div>
    `;

    const pesan = layar.querySelector('.petunjuk');
    const petak = [...layar.querySelectorAll('.petak button')];
    const trial = [];
    const mulai = performance.now();
    data.game.memori = { trial, durasi: 0 };
    kamera?.mulai();

    const mainSatuPutaran = async (panjang) => {
      for (;;) {
        await terlihat();
        let terganggu = false;
        const sembunyi = () => {
          if (document.hidden) terganggu = true;
        };
        document.addEventListener('visibilitychange', sembunyi);
        const pola = acak([...petak.keys()]).slice(0, panjang);

        try {
          pesan.textContent = `Perhatikan ${panjang} kotak yang menyala...`;
          await tunggu(tidur(800));
          for (const i of pola) {
            petak[i].classList.add('nyala');
            await tunggu(tidur(620));
            petak[i].classList.remove('nyala');
            await tunggu(tidur(280));
          }
        } finally {
          document.removeEventListener('visibilitychange', sembunyi);
        }

        if (terganggu) continue;

        pesan.textContent = 'Sekarang giliranmu';
        petak.forEach((p) => {
          p.disabled = false;
        });

        let benar = true;
        try {
          for (const i of pola) {
            const pilih = await tunggu(
              new Promise((r) => {
                petak.forEach((p, n) => {
                  p.onclick = () => r(n);
                });
              })
            );

            if (pilih === i) {
              // Warna klik gelap (#072b32) + titik indikator tengah agar sangat jelas
              petak[pilih].classList.add('pilih');
              setTimeout(() => petak[pilih].classList.remove('pilih'), 380);
            } else {
              petak[pilih].classList.add('salah');
              setTimeout(() => petak[pilih].classList.remove('salah'), 380);
              benar = false;
              break;
            }
          }
        } finally {
          petak.forEach((p) => {
            p.disabled = true;
            p.onclick = null;
          });
        }

        pesan.textContent = benar ? 'Bagus!' : 'Tidak apa-apa, lanjut.';
        await tunggu(tidur(750));
        return benar;
      }
    };

    try {
      for (let panjang = 2; panjang <= (singkat ? 5 : 8); panjang++) {
        let berhasil = false;
        for (let coba = 0; coba < 2; coba++) {
          const benar = await mainSatuPutaran(panjang);
          trial.push({ panjang, benar });
          if (benar) {
            berhasil = true;
            break;
          }
        }
        if (!berhasil) break;
      }
    } finally {
      kamera?.jeda();
      data.game.memori.durasi = Math.round((performance.now() - mulai) / 1000);
    }

  };

  const GAME = [
    ['perhatian', gameCariBintang, 'Cari bintang'],
    ['fleksibel', gameSortirKartu, 'Sortir kartu'],
    ['memori', gameMemori, 'Urutan kotak'],
  ].filter(([kode]) => !modeLatihan || kode === modeLatihan);

  const tandaiTahap = (ke) => {
    tahap.hidden = ke < 0 || GAME.length < 2;
    tahap.innerHTML = GAME.map(([, , nama], i) => {
      const kelas = i < ke ? 'lewat' : i === ke ? 'kini' : '';
      return `<li class="${kelas}"${i === ke ? ' aria-current="step"' : ''}>${nama}</li>`;
    }).join('');
  };

  const pembuka = () => {
    if (modeLatihan) {
      return tampil(
        `Latihan <span class="gold-underline">${GAME[0][2].toLowerCase()}.</span>`,
        'Main pelan-pelan, ya. Kamu boleh berhenti kapan saja.',
        '',
        'Mulai'
      );
    }
    const tombol = tampil(
      'Yuk, <span class="gold-underline">main</span> game!',
      demo
        ? 'Ini hanya contoh. Hasilnya tidak disimpan.'
        : 'Ada 3 game singkat. Kamu boleh berhenti atau melewati game kapan saja.',
      `<ol class="daftar-game">${GAME.map(([, , nama]) => `<li>${nama}</li>`).join('')}</ol>
       <label class="siap"><input type="checkbox"> Aku sudah duduk nyaman dan siap.</label>`,
      'Mulai'
    );
    tombol.disabled = true;
    layar.querySelector('.siap input').onchange = (e) => {
      tombol.disabled = !e.target.checked;
    };
    return tombol;
  };

  // Integrasi kamera
  const periksaKamera = async () => {
    const lanjut = tampil(
      'Lihat ke layar, ya.',
      'Geser dudukmu sampai wajah dan bahumu terlihat di kamera.',
      '<p class="cek" aria-live="polite">Mencari wajahmu...</p>',
      'Lanjut'
    );
    const cek = layar.querySelector('.cek');
    const timer = setInterval(() => {
      const { wajah, bahu } = kamera.periksa();
      if (wajah && bahu) cek.textContent = 'Bagus, sudah terlihat!';
      else cek.textContent = wajah ? 'Mundur sedikit supaya bahumu terlihat.' : 'Wajahmu belum terlihat.';
    }, 400);
    video.classList.add('besar');
    try {
      await klik(lanjut);
    } finally {
      clearInterval(timer);
      video.classList.remove('besar');
    }
  };

  const siapkanKamera = async () => {
    if (!izin) return;
    const isi = `
      <div class="pilihan">
        <button class="btn utama" type="button">Nyalakan kamera</button>
        <button class="btn outline tanpa" type="button">Tanpa kamera</button>
      </div>
    `;
    tampil(
      'Nyalakan kamera.',
      'Duduk supaya wajah dan bahumu terlihat, lalu lihat ke layar. Gambarmu tidak disimpan dan tidak dikirim.',
      isi
    );

    const pakai = await tunggu(
      new Promise((r) => {
        layar.querySelector('.utama').onclick = () => r(true);
        layar.querySelector('.tanpa').onclick = () => r(false);
      })
    );
    if (!pakai) return;

    const tanpa = tampil(
      'Tunggu sebentar.',
      'Kamera sedang disiapkan. Pertama kali bisa sampai satu menit.',
      '',
      'Main tanpa kamera'
    );

    try {
      const { buka } = await import(akar.dataset.modul);
      const siap = buka(video);
      const waktu = tidur(120000).then(() => {
        throw new Error('lama');
      });
      const memilih = new Promise((r) =>
        tanpa.addEventListener('click', () => r(null), { once: true })
      );
      siap.catch(() => {});
      kamera = await tunggu(Promise.race([siap, waktu, memilih])).catch((e) => {
        siap.then((k) => k.tutup(), () => {});
        throw e;
      });
      if (kamera) {
        video.hidden = false;
        await periksaKamera();
      } else {
        siap.then((k) => k.tutup(), () => {});
      }
    } catch (e) {
      if (e instanceof Dihentikan) throw e;
      kamera = null;
      await klik(
        tampil('Kamera tidak menyala.', 'Tidak apa-apa. Kamu tetap bisa main.', '', 'Lanjut')
      );
    }
  };

  const tutupKamera = () => {
    if (!kamera) return;
    try {
      data.kamera = kamera.tutup();
    } catch (e) {
      console.error(e);
    }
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
          headers: {
            'Content-Type': 'application/json',
            'X-CSRFToken':
              document.cookie.match(/(?:^|; )csrftoken=([^;]+)/)?.[1] || akar.dataset.csrf,
          },
          body: JSON.stringify(data),
          redirect: 'manual',
        });
        if (jawab.ok) return 'simpan';
        if ([400, 404, 413].includes(jawab.status)) return 'kurang';
        if (jawab.type === 'opaqueredirect' || jawab.status === 403) {
          gagal = 'Waktunya habis. Masuk lagi di tab lain, lalu coba lagi.';
        }
      } catch {
        // Jaringan terputus, ulangi prompt
      }
      const isi = `
        <div class="pilihan">
          <button class="btn utama" type="button">Coba lagi</button>
          <button class="btn outline keluar" type="button">Keluar</button>
        </div>
      `;
      tampil('Belum tersimpan.', gagal, isi);
      const lagi = await new Promise((r) => {
        layar.querySelector('.utama').onclick = () => r(true);
        layar.querySelector('.keluar').onclick = () => r(false);
      });
      if (!lagi) return 'batal';
    }
  };

  // Alur utama sesi permainan
  const jalan = async () => {
    try {
      await klik(pembuka());

      berjalan = true;
      berhenti.hidden = false;
      await siapkanKamera();

      for (const [i, [kode, main]] of GAME.entries()) {
        langkah.textContent = modeLatihan ? 'Latihan' : `Game ${i + 1} dari ${GAME.length}`;
        tandaiTahap(i);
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
    tandaiTahap(-1);
    berhenti.hidden = lewati.hidden = dengar.hidden = true;

    if (demo) {
      berjalan = false;
      layar.innerHTML = `
        <h1 tabindex="-1">Demo <span class="gold-underline">selesai!</span></h1>
        <p class="sub-teks">
          Hasil demo tidak disimpan. Untuk skrining, guru perlu mendaftar lalu menambahkan orang tua dan murid.
        </p>
        <div class="pilihan">
          <a class="btn utama" href="${akar.dataset.contoh}">Lihat contoh hasil</a>
          <a class="btn outline" href="${akar.dataset.masuk}">Masuk</a>
          <a class="btn outline" href="${akar.dataset.pulang}">Kembali ke Beranda</a>
        </div>
      `;
      layar.querySelector('h1').focus();
      return;
    }

    const ada = Object.values(data.game).some((g) => g.trial.length > 0);
    const hasil = ada ? await kirim() : 'kurang';
    const simpan = hasil === 'simpan';
    berjalan = false;

    const catatan =
      simpan && akar.dataset.catatan
        ? `<a class="btn outline" href="${akar.dataset.catatan}">Lihat catatan orang tua</a>`
        : '';
    const pesan = modeLatihan
      ? 'Latihanmu sudah dicatat. Saatnya beristirahat.'
      : 'Terima kasih sudah bermain. Saatnya beristirahat.';
    tampil(
      simpan ? 'Hore, <span class="gold-underline">selesai!</span>' : 'Sampai jumpa!',
      simpan
        ? pesan
        : `Mainnya ${hasil === 'batal' ? 'tidak' : 'belum cukup untuk'} disimpan. Kamu boleh main lagi nanti.`,
      `<div class="pilihan"><a class="btn" href="${akar.dataset.pulang}">Selesai</a>${catatan}</div>`
    );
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
  addEventListener('beforeunload', (e) => {
    if (berjalan && !demo) e.preventDefault();
  });
  addEventListener('pagehide', diam);

  jalan();
})();
