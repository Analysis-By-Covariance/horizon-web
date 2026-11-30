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
  const ringkasanHasil = { perhatian: null, fleksibilitas: null, memori: null };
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

  /* ========================================================================
     TEXT-TO-SPEECH (TOMBOL DENGARKAN) & TOOLTIP (i)
     ======================================================================== */
  const bicara = () => {
    if (!('speechSynthesis' in window)) return;
    const teks = [...layar.querySelectorAll('h1, h2, p:not(.tip-popover)')]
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

  document.addEventListener('click', (e) => {
    const btn = e.target.closest('.tip-btn');
    document.querySelectorAll('.tip-wrap.open').forEach((el) => {
      if (!btn || !el.contains(btn)) el.classList.remove('open');
    });
    if (btn) {
      e.stopPropagation();
      btn.closest('.tip-wrap').classList.toggle('open');
    }
  });

  /* ========================================================================
     HELPER TAMPILAN & KARTU STATISTIK
     ======================================================================== */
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

  const kartuMetrikHTML = ({ label, value, tagText, tagType, tip }) => `
    <div class="metrik-item">
      <div class="metrik-atas">
        <span class="metrik-lbl">${label}</span>
        <span class="tip-wrap">
          <button type="button" class="tip-btn" aria-label="Info ${label}">i</button>
          <span class="tip-popover" role="tooltip">${tip}</span>
        </span>
      </div>
      <div class="metrik-val">${value}</div>
      <span class="metrik-tag tag-${tagType}">${tagText}</span>
    </div>
  `;

  const tampilHasilGame = async ({ judul, feedback, kartuList, teksTombol, peringatanDemo }) => {
    if (demo) {
      layar.innerHTML = `
        <div class="hasil-kartu">
          <h2 class="hasil-judul">${judul}</h2>
          <p class="hasil-feedback">
            ${peringatanDemo || 'Permainan selesai! Masuk ke akun terlebih dahulu untuk melihat rincian statistik dan rekomendasi pendampingan belajar.'}
          </p>
          <div class="hasil-bawah">
            <button type="button" class="btn utama">${teksTombol}</button>
          </div>
        </div>
      `;
      await klik(layar.querySelector('.utama'));
      diam();
      return;
    }

    layar.innerHTML = `
      <div class="hasil-kartu">
        <h2 class="hasil-judul">${judul}</h2>
        <p class="hasil-feedback">${feedback}</p>
        <div class="metrik-baris">
          ${kartuList.map(kartuMetrikHTML).join('')}
        </div>
        <div class="hasil-bawah">
          <button type="button" class="btn utama">${teksTombol}</button>
        </div>
      </div>
    `;
    await klik(layar.querySelector('.utama'));
    diam();
  };

  const terlihat = async () => {
    while (document.hidden) await tunggu(tidur(200));
  };

  /* ========================================================================
     GAME 1: CARI BINTANG (GO / NO-GO — ANTI-SPAM, 1000ms + GRACE 300ms)
     ======================================================================== */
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

      const tekan = () => {
        if (kunciInput) return;
        jumlahTekan += 1;
        // Catat hanya tekanan pertama; tekanan ke-2 dst dihitung sebagai spam
        if (waktu !== null) return;
        waktu = Math.round(performance.now() - mulai);
        tombol.classList.add('aktif');
        setTimeout(() => tombol.classList.remove('aktif'), 130);
      };

      const kunci = (e) => {
        if (e.code !== 'Space') return;
        e.preventDefault();
        if (!e.repeat) tekan();
      };
      const sembunyi = () => {
        if (document.hidden) terganggu = true;
      };
      const sentuh = (e) => {
        e.preventDefault();
        tekan();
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
    const daftar = buatUrutanBintang(demo ? 6 : 20);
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
          blok: item.blok,
          target: res.target,
          waktu: res.waktu,
          jumlahTekan: res.jumlahTekan,
        });
        maju.style.width = `${(trial.length / daftar.length) * 100}%`;
      }
    } finally {
      kamera?.jeda();
      data.game.perhatian.durasi = Math.round((performance.now() - mulai) / 1000);
    }

    // Hitung statistik Game 1 + deteksi sesi spam
    const stars = trial.filter((t) => t.target);
    const bombs = trial.filter((t) => !t.target);

    const missed = stars.filter((t) => t.waktu === null).length;
    const omissionPct = stars.length ? Math.round((missed / stars.length) * 100) : 0;

    const falsePress = bombs.filter((t) => t.waktu !== null).length;
    const commissionPct = bombs.length ? Math.round((falsePress / bombs.length) * 100) : 0;

    // Filter tebakan < 150 ms
    const validRTs = stars
      .filter((t) => t.waktu !== null && t.waktu >= 150)
      .map((t) => t.waktu);

    const spamCount = trial.filter(
      (t) => t.jumlahTekan >= 2 || (t.waktu !== null && t.waktu < 150)
    ).length;
    const sesiSpam = spamCount >= Math.ceil(trial.length * 0.4) || validRTs.length < 2;

    const meanRT = validRTs.length
      ? Math.round(validRTs.reduce((a, b) => a + b, 0) / validRTs.length)
      : 0;
    const sdRT =
      validRTs.length > 1
        ? Math.sqrt(validRTs.reduce((s, v) => s + Math.pow(v - meanRT, 2), 0) / validRTs.length)
        : 0;
    const cvRT = meanRT > 0 ? Number((sdRT / meanRT).toFixed(2)) : 0;

    const b1Stars = stars.filter((t) => t.blok === 1);
    const b3Stars = stars.filter((t) => t.blok === 3);
    const b1Acc = b1Stars.length
      ? Math.round((b1Stars.filter((t) => t.waktu !== null).length / b1Stars.length) * 100)
      : 100;
    const b3Acc = b3Stars.length
      ? Math.round((b3Stars.filter((t) => t.waktu !== null).length / b3Stars.length) * 100)
      : 100;

    ringkasanHasil.perhatian = {
      cvRT,
      omissionPct,
      commissionPct,
      meanRT,
      b1Acc,
      b3Acc,
      sesiSpam,
    };

    const feedback = sesiSpam
      ? 'Umpan Balik: Tombol ditekan terlalu cepat atau berkali-kali secara asal, sehingga pola fokus belum dapat dibaca akurat. Ulangi dan tekan satu kali saja saat bintang muncul.'
      : cvRT <= 0.28 && commissionPct <= 25
      ? 'Umpan Balik: Kecepatan reaksi anak stabil dan mampu menahan diri saat bukan bintang muncul.'
      : 'Umpan Balik: Ritme fokus anak cenderung naik-turun di tengah tugas. Berikan jeda singkat setiap 5–10 menit saat belajar.';

    await tampilHasilGame({
      judul: 'Hasil Game 1: Cari Bintang',
      feedback,
      peringatanDemo: sesiSpam ? feedback : null,
      kartuList: [
        {
          label: 'VARIABILITAS REAKSI',
          value: sesiSpam ? '—' : cvRT.toFixed(2),
          tagText: sesiSpam ? 'Perlu Diulang' : cvRT <= 0.28 ? 'Konsisten' : 'Fluktuatif',
          tagType: sesiSpam ? 'warn' : cvRT <= 0.28 ? 'ok' : 'warn',
          tip: 'Simpangan baku waktu reaksi dibagi rata-rata RT (tekanan < 150 ms disaring). Mengukur kestabilan atensi.',
        },
        {
          label: 'BINTANG TERLEWAT',
          value: `${omissionPct}%`,
          tagText: omissionPct <= 15 ? 'Atensi Terjaga' : 'Mudah Lengah',
          tagType: omissionPct <= 15 ? 'ok' : 'warn',
          tip: 'Persentase bintang yang tidak sempat ditekan anak.',
        },
        {
          label: 'SALAH TEKAN',
          value: `${commissionPct}%`,
          tagText: commissionPct <= 25 ? 'Kontrol Baik' : 'Cenderung Impulsif',
          tagType: commissionPct <= 25 ? 'ok' : 'warn',
          tip: 'Persentase tekanan saat gambar bukan bintang muncul.',
        },
      ],
      teksTombol: 'Lanjut ke Game 2 →',
    });
  };

  /* ========================================================================
     GAME 2: SORTIR KARTU (FLEKSIBILITAS KOGNITIF — ATURAN BERGANTI)
     ======================================================================== */
  const buatDekSortir = (fase) => {
    const jumlah = demo ? 6 : 12;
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
    const pilihan = await tunggu(
      new Promise((resolve) => {
        const pilihKiri = () => resolve('left');
        const pilihKanan = () => resolve('right');
        const onKey = (e) => {
          if (e.key === 'ArrowLeft') {
            e.preventDefault();
            resolve('left');
          } else if (e.key === 'ArrowRight') {
            e.preventDefault();
            resolve('right');
          }
        };

        kiriBtn.onclick = pilihKiri;
        kananBtn.onclick = pilihKanan;
        document.addEventListener('keydown', onKey);

        // Bersihkan listener setelah selesai
        const bersihkan = () => {
          kiriBtn.onclick = null;
          kananBtn.onclick = null;
          document.removeEventListener('keydown', onKey);
        };
        const origResolve = resolve;
        resolve = (val) => {
          bersihkan();
          origResolve(val);
        };
      })
    );

    const waktuDetik = (performance.now() - mulai) / 1000;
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
      warna: kartu.warna,
      bentuk: kartu.bentuk,
      pilihan,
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
    data.game.fleksibilitas = { trial, durasi: 0 };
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
      data.game.fleksibilitas.durasi = Math.round((performance.now() - mulai) / 1000);
    }

    // Hitung statistik Game 2
    const p1 = trial.filter((t) => t.fase === 1);
    const p2 = trial.filter((t) => t.fase === 2);

    const p1Acc = p1.length ? Math.round((p1.filter((t) => t.benar).length / p1.length) * 100) : 100;
    const p2Acc = p2.length ? Math.round((p2.filter((t) => t.benar).length / p2.length) * 100) : 100;

    const p1Mean = p1.length ? p1.reduce((s, t) => s + t.waktu, 0) / p1.length : 0;
    const first3 = p2.slice(0, 3);
    const first3Mean = first3.length ? first3.reduce((s, t) => s + t.waktu, 0) / first3.length : 0;

    const switchCost = Number((first3Mean - p1Mean).toFixed(2));
    const persevPct = p2.length
      ? Math.round((p2.filter((t) => t.perseveratif).length / p2.length) * 100)
      : 0;

    ringkasanHasil.fleksibilitas = { p1Acc, p2Acc, switchCost, persevPct };

    const feedback =
      switchCost <= 0.6 && persevPct <= 20
        ? 'Umpan Balik: Anak cepat menyesuaikan diri saat aturan berubah dari warna ke bentuk.'
        : 'Umpan Balik: Anak butuh waktu ekstra saat berpindah aturan. Beri aba-aba 10–15 detik sebelum berganti jenis soal.';

    await tampilHasilGame({
      judul: 'Hasil Game 2: Sortir Kartu',
      feedback,
      kartuList: [
        {
          label: 'BIAYA PERGANTIAN',
          value: `${switchCost >= 0 ? '+' : ''}${switchCost} dtk`,
          tagText: switchCost <= 0.6 ? 'Adaptasi Cepat' : 'Butuh Jeda Transisi',
          tagType: switchCost <= 0.6 ? 'ok' : 'warn',
          tip: 'Selisih rata-rata waktu 3 kartu awal aturan baru dikurangi rata-rata aturan lama.',
        },
        {
          label: 'SALAH PERSEVERATIF',
          value: `${persevPct}%`,
          tagText: persevPct <= 20 ? 'Fleksibel' : 'Terbawa Aturan Lama',
          tagType: persevPct <= 20 ? 'ok' : 'warn',
          tip: 'Persentase kartu yang masih dipilah memakai aturan warna setelah aturan berganti ke bentuk.',
        },
        {
          label: 'AKURASI FASE 1 / 2',
          value: `${p1Acc}% / ${p2Acc}%`,
          tagText: p2Acc >= 75 ? 'Akurasi Baik' : 'Perlu Contoh Visual',
          tagType: p2Acc >= 75 ? 'ok' : 'warn',
          tip: 'Ketepatan memilah kartu sebelum dan sesudah aturan berganti.',
        },
      ],
      teksTombol: 'Lanjut ke Game 3 →',
    });
  };

  /* ========================================================================
     GAME 3: INGAT URUTAN KOTAK (SPATIAL SPAN — MEMORI KERJA)
     ======================================================================== */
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

    let maxSpan = 0;
    try {
      for (let panjang = 2; panjang <= (demo ? 5 : 8); panjang++) {
        let berhasil = false;
        for (let coba = 0; coba < 2; coba++) {
          const benar = await mainSatuPutaran(panjang);
          trial.push({ panjang, benar });
          if (benar) {
            berhasil = true;
            maxSpan = Math.max(maxSpan, panjang);
            break;
          }
        }
        if (!berhasil) break;
      }
    } finally {
      kamera?.jeda();
      data.game.memori.durasi = Math.round((performance.now() - mulai) / 1000);
    }

    const total = trial.length;
    const correct = trial.filter((t) => t.benar).length;
    const acc = total ? Math.round((correct / total) * 100) : 0;

    ringkasanHasil.memori = { maxSpan, acc, correct, total };

    const feedback =
      maxSpan >= 4
        ? 'Umpan Balik: Kapasitas memori kerja visual baik. Anak mampu mengingat rangkaian 4 langkah atau lebih.'
        : 'Umpan Balik: Anak lebih nyaman dengan informasi bertahap (1–2 langkah per kartu) dan bantuan peta konsep visual.';

    await tampilHasilGame({
      judul: 'Hasil Game 3: Urutan Kotak',
      feedback,
      kartuList: [
        {
          label: 'RENTANG MAKSIMUM',
          value: `${maxSpan} Kotak`,
          tagText: maxSpan >= 4 ? 'Memadai' : 'Perlu Chunking',
          tagType: maxSpan >= 4 ? 'ok' : 'warn',
          tip: 'Panjang urutan kotak terpanjang yang berhasil diingat dengan benar (Spatial Span).',
        },
        {
          label: 'PERCOBAAN BENAR',
          value: `${acc}%`,
          tagText: `${correct} dari ${total} sesi`,
          tagType: 'neutral',
          tip: 'Persentase sesi urutan yang berhasil diulang tanpa salah.',
        },
        {
          label: 'SARAN INSTRUKSI',
          value: maxSpan >= 4 ? '2–3 Langkah' : '1 Langkah',
          tagText: 'Panduan Guru',
          tagType: 'ok',
          tip: 'Jumlah tahapan instruksi yang ideal diberikan sekaligus kepada anak.',
        },
      ],
      teksTombol: 'Lihat Ringkasan Akhir →',
    });
  };

  const GAME = [
    ['perhatian', gameCariBintang],
    ['fleksibilitas', gameSortirKartu],
    ['memori', gameMemori],
  ];

  /* ========================================================================
     INTEGRASI KAMERA (kamera.mjs) & PENYIMPANAN BACKEND DJANGO
     ======================================================================== */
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
      'Duduk supaya wajah dan bahumu terlihat. Gambarmu tidak disimpan dan tidak dikirim.',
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
      if (kamera) video.hidden = false;
      else siap.then((k) => k.tutup(), () => {});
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
          headers: {
            'Content-Type': 'application/json',
            'X-CSRFToken':
              document.cookie.match(/(?:^|; )csrftoken=([^;]+)/)?.[1] || akar.dataset.csrf,
          },
          body: JSON.stringify(data),
          redirect: 'manual',
        });
        if (jawab.ok) return true;
        if (jawab.status === 400) return false;
        if (jawab.type === 'opaqueredirect' || jawab.status === 403) {
          gagal = 'Waktunya habis. Masuk lagi di tab lain, lalu coba lagi.';
        }
      } catch {
        // Jaringan terputus, ulangi prompt
      }
      const tombol = tampil('Belum tersimpan.', gagal, '', 'Coba lagi');
      await new Promise((r) => tombol.addEventListener('click', r, { once: true }));
    }
  };

  /* ========================================================================
     RINGKASAN AKHIR, REKOMENDASI PPI, & SIMULASI ADAPTASI MATERI IPA
     ======================================================================== */
  const tampilRingkasanAkhir = (statusSimpanText) => {
    const g1 = ringkasanHasil.perhatian;
    const g2 = ringkasanHasil.fleksibilitas;
    const g3 = ringkasanHasil.memori;

    const kartu4 = [
      kartuMetrikHTML({
        label: 'VARIABILITAS FOKUS',
        value: !g1 || g1.sesiSpam ? '—' : g1.cvRT.toFixed(2),
        tagText: !g1 ? 'Dilewati' : g1.sesiSpam ? 'Perlu Diulang' : g1.cvRT <= 0.28 ? 'Stabil' : 'Perlu Jeda Mikro',
        tagType: !g1 ? 'neutral' : g1.sesiSpam ? 'warn' : g1.cvRT <= 0.28 ? 'ok' : 'warn',
        tip: 'Koefisien variasi waktu reaksi pada Game 1 (Cari Bintang).',
      }),
      kartuMetrikHTML({
        label: 'KONTROL IMPULS',
        value: g1 ? `${100 - g1.commissionPct}%` : '—',
        tagText: !g1 ? 'Dilewati' : g1.commissionPct <= 25 ? 'Terkendali' : 'Butuh Pengingat',
        tagType: !g1 ? 'neutral' : g1.commissionPct <= 25 ? 'ok' : 'warn',
        tip: 'Kemampuan menahan tekanan saat bukan bintang muncul.',
      }),
      kartuMetrikHTML({
        label: 'BIAYA PERGANTIAN',
        value: g2 ? `${g2.switchCost >= 0 ? '+' : ''}${g2.switchCost} dtk` : '—',
        tagText: !g2 ? 'Dilewati' : g2.switchCost <= 0.6 ? 'Adaptif' : 'Transisi Bertahap',
        tagType: !g2 ? 'neutral' : g2.switchCost <= 0.6 ? 'ok' : 'warn',
        tip: 'Waktu tambahan yang dibutuhkan saat aturan berganti di Game 2.',
      }),
      kartuMetrikHTML({
        label: 'MEMORI KERJA',
        value: g3 ? `${g3.maxSpan} Kotak` : '—',
        tagText: !g3 ? 'Dilewati' : g3.maxSpan >= 4 ? 'Memadai' : 'Gunakan Visual',
        tagType: !g3 ? 'neutral' : g3.maxSpan >= 4 ? 'ok' : 'warn',
        tip: 'Panjang urutan kotak terpanjang yang diingat di Game 3.',
      }),
    ].join('');

    // Data fusi sensor dari kamera.mjs (jika kamera menyala)
    const cam = data.kamera;
    const adaKamera = cam && cam.terbaca > 0;
    const tolehPct = adaKamera ? Math.min(100, Math.round(cam.menoleh * 100)) : 0;
    const tatapLayarPct = adaKamera ? Math.max(0, 100 - tolehPct) : 0;
    const blokAkhirPct = g1 ? g1.b3Acc : 0;

    const blokSensorHTML = adaKamera
      ? `
        <div class="fusi-daftar">
          <div>
            <div class="fusi-baris"><span>Arah Pandang ke Layar (On-Screen)</span><span>${tatapLayarPct}%</span></div>
            <div class="fusi-jalur"><div class="fusi-isi" style="width:${tatapLayarPct}%"></div></div>
          </div>
          <div>
            <div class="fusi-baris"><span>Menoleh dari Layar (Off-Screen)</span><span>${tolehPct}%</span></div>
            <div class="fusi-jalur"><div class="fusi-isi terra" style="width:${tolehPct}%"></div></div>
          </div>
          <div>
            <div class="fusi-baris"><span>Ketahanan Blok Akhir (Blok 3 vs Blok 1)</span><span>${g1 ? `${g1.b3Acc}% (awal ${g1.b1Acc}%)` : '—'}</span></div>
            <div class="fusi-jalur"><div class="fusi-isi gold" style="width:${blokAkhirPct}%"></div></div>
          </div>
        </div>
      `
      : `
        <div class="fusi-daftar">
          <div>
            <div class="fusi-baris"><span>Ketahanan Fokus Blok Awal (Blok 1)</span><span>${g1 ? `${g1.b1Acc}%` : '—'}</span></div>
            <div class="fusi-jalur"><div class="fusi-isi" style="width:${g1 ? g1.b1Acc : 0}%"></div></div>
          </div>
          <div>
            <div class="fusi-baris"><span>Ketahanan Fokus Blok Akhir (Blok 3)</span><span>${g1 ? `${g1.b3Acc}%` : '—'}</span></div>
            <div class="fusi-jalur"><div class="fusi-isi gold" style="width:${blokAkhirPct}%"></div></div>
          </div>
          <p class="blok-ket" style="margin-top:4px; margin-bottom:0 !important;">
            Sesi dijalankan tanpa kamera. Profil dihitung dari kestabilan respons perilaku.
          </p>
        </div>
      `;

    // Rekomendasi Praktis Guru (PPI)
    const ppi = [];
    if (adaKamera && tolehPct >= 25) {
      ppi.push('<strong>Posisi Duduk:</strong> Tempatkan anak di baris depan jauh dari pintu/jendela untuk mengurangi distraksi visual.');
    } else {
      ppi.push('<strong>Isyarat Perhatian:</strong> Panggil nama anak secara lembut sebelum menyampaikan instruksi inti.');
    }

    if (g2 && (g2.switchCost > 0.6 || g2.persevPct > 20)) {
      ppi.push('<strong>Aba-aba Transisi:</strong> Beri peringatan 15 detik sebelum berganti topik pelajaran atau aturan tugas.');
    } else {
      ppi.push('<strong>Transisi Tugas:</strong> Anak cukup adaptif saat berpindah aktivitas dengan petunjuk singkat.');
    }

    if (g3 && g3.maxSpan <= 3) {
      ppi.push('<strong>Pecah Instruksi (Chunking):</strong> Berikan instruksi maksimal 1–2 langkah per kartu dan gunakan peta konsep visual.');
    } else {
      ppi.push('<strong>Kartu Terstruktur:</strong> Gunakan daftar langkah singkat agar anak mudah memantau progres tugas.');
    }

    layar.innerHTML = `
      <div class="laporan-wadah">
        <div class="laporan-kepala">
          <div>
            <h1>Ringkasan <span class="gold-underline">Profil</span> Fokus</h1>
            <p class="sub-teks">${statusSimpanText}</p>
          </div>
          <div class="laporan-aksi">
            <button type="button" class="btn outline" onclick="window.print()">Cetak</button>
            <a class="btn utama" href="${akar.dataset.pulang}">Selesai</a>
          </div>
        </div>

        <div class="blok-putih">
          <h2 class="blok-judul">1. Ringkasan Tiga Domain Kognitif</h2>
          <div class="metrik-baris kolom-4">${kartu4}</div>
        </div>

        <div class="laporan-dua-kolom">
          <div class="blok-putih">
            <h2 class="blok-judul">2. Pola Kehilangan Fokus (Sensor & Tugas)</h2>
            <p class="blok-ket">Membedakan target terlewat karena anak menoleh vs. kestabilan atensi sepanjang sesi.</p>
            ${blokSensorHTML}
          </div>

          <div class="blok-putih">
            <h2 class="blok-judul">3. Rekomendasi Praktis untuk Guru (PPI)</h2>
            <p class="blok-ket">Strategi penyesuaian kelas otomatis berdasarkan profil permainan anak.</p>
            <ul class="ppi-daftar">${ppi.map((t) => `<li>${t}</li>`).join('')}</ul>
          </div>
        </div>
      </div>
    `;
  };

  /* ========================================================================
     ALUR UTAMA SESI PERMAINAN
     ======================================================================== */
  const jalan = async () => {
    try {
      await klik(
        tampil(
          'Yuk, <span class="gold-underline">main</span> game!',
          demo
            ? 'Ini hanya contoh. Hasilnya tidak disimpan.'
            : 'Ada 3 game singkat. Kamu boleh berhenti kapan saja.',
          '',
          'Mulai'
        )
      );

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
      const tujuanMasuk = akar.dataset.masuk || '/accounts/login/';
      layar.innerHTML = `
        <h1 tabindex="-1">Demo <span class="gold-underline">selesai!</span></h1>
        <p class="sub-teks">
          Hasil demo tidak disimpan. Masuk atau daftar sebagai guru maupun orang tua untuk menyimpan skrining serta melihat rincian skor dan rekomendasi PPI.
        </p>
        <div class="pilihan">
          <a class="btn utama" href="${tujuanMasuk}">Masuk</a>
          <a class="btn outline" href="${akar.dataset.pulang}">Kembali ke Beranda</a>
        </div>
      `;
      layar.querySelector('h1').focus();
      return;
    }

    const ada = Object.values(data.game).some((g) => g.trial.length > 0);
    const simpan = ada && (await kirim());
    berjalan = false;

    tampilRingkasanAkhir(
      simpan
        ? 'Hasil skrining berhasil disimpan. Panduan berikut membantu penyesuaian belajar di kelas (bukan diagnosis medis).'
        : 'Data permainan belum cukup untuk disimpan ke akun, namun ringkasan sesi ini tetap dapat dilihat di bawah.'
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