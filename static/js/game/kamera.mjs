const VERSI = '1.2.3';
const PUSTAKA = `https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@${VERSI}`;
const MODEL = 'https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_lite/float16/1/pose_landmarker_lite.task';
const MODEL_WAJAH = 'https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task';
const JEDA = 100;
const ACUAN = 10;
const DERAJAT = 180 / Math.PI;

const bahuTerlihat = titik => !!titik && [0, 11, 12].every(i => titik[i] && (titik[i].visibility ?? 1) > 0.5);

const median = a => [...a].sort((x, y) => x - y)[Math.floor(a.length / 2)];

export class Pencatat {
  constructor() {
    this.frame = 0;
    this.terbaca = 0;
    this.jarak = 0;
    this.detik = 0;
    this.toleh = 0;
    this.akhir = null;
    this.wajahFrame = 0;
    this.wajah = 0;
    this.acuan = null;
    this.awal = [];
    this.dinilai = 0;
    this.lepas = 0;
    this.pejam = 0;
    this.pejamSejak = null;
    this.senyum = 0;
    this.kerut = 0;
    this.mulut = 0;
  }

  catat(titik, waktu) {
    this.frame += 1;
    const jelas = bahuTerlihat(titik);
    const lebar = jelas ? Math.hypot(titik[11].x - titik[12].x, titik[11].y - titik[12].y) : 0;
    if (lebar < 0.02) {
      this.akhir = null;
      return;
    }
    this.terbaca += 1;
    const x = (titik[11].x + titik[12].x) / 2;
    const y = (titik[11].y + titik[12].y) / 2;
    if (Math.abs(titik[0].x - x) > lebar * 0.5) this.toleh += 1;
    if (this.akhir && waktu - this.akhir.waktu < 1000) {
      this.jarak += Math.hypot(x - this.akhir.x, y - this.akhir.y) / lebar;
      this.detik += (waktu - this.akhir.waktu) / 1000;
    }
    this.akhir = { x, y, waktu };
  }

  arah(bentuk, matriks) {
    const nilai = n => bentuk[n] || 0;
    return [
      Math.atan2(matriks[8], matriks[10]) * DERAJAT,
      Math.atan2(matriks[9], Math.hypot(matriks[8], matriks[10])) * DERAJAT,
      (nilai('eyeLookOutRight') - nilai('eyeLookInRight') + nilai('eyeLookInLeft') - nilai('eyeLookOutLeft')) / 2,
      (nilai('eyeLookUpLeft') + nilai('eyeLookUpRight') - nilai('eyeLookDownLeft') - nilai('eyeLookDownRight')) / 2,
    ];
  }

  siapkan(bentuk, matriks) {
    this.awal.push(this.arah(bentuk, matriks));
    if (this.awal.length > ACUAN) this.awal.shift();
    if (this.awal.length === ACUAN) this.acuan = this.awal[0].map((_, i) => median(this.awal.map(a => a[i])));
  }

  catatWajah(bentuk, matriks, waktu) {
    this.wajahFrame += 1;
    if (!bentuk || !matriks) {
      this.pejamSejak = null;
      return;
    }
    this.wajah += 1;
    const nilai = n => bentuk[n] || 0;
    const rata = n => (nilai(`${n}Left`) + nilai(`${n}Right`)) / 2;
    if (rata('mouthSmile') > 0.45) this.senyum += 1;
    if (rata('browDown') > 0.45) this.kerut += 1;
    if (nilai('jawOpen') > 0.4) this.mulut += 1;
    if (rata('eyeBlink') > 0.55) {
      this.pejamSejak ??= waktu;
      if (waktu - this.pejamSejak > 800) this.pejam += 1;
      return;
    }
    this.pejamSejak = null;
    if (!this.acuan) {
      this.siapkan(bentuk, matriks);
      return;
    }
    const [putar, angguk, samping, tegak] = this.arah(bentuk, matriks).map((v, i) => Math.abs(v - this.acuan[i]));
    this.dinilai += 1;
    const kepala = putar > 25 || angguk > 22;
    const mata = putar < 12 && angguk < 12 && (samping > 0.4 || tegak > 0.5);
    if (kepala || mata) this.lepas += 1;
  }

  hasil() {
    const bagi = (a, b) => (b ? a / b : 0);
    return {
      frame: this.frame,
      terbaca: this.terbaca,
      detik: Math.round(this.detik),
      gerak: bagi(this.jarak, this.detik),
      menoleh: bagi(this.toleh, this.terbaca),
      wajah_frame: this.wajahFrame,
      wajah: this.wajah,
      dinilai: this.dinilai,
      lepas: bagi(this.lepas, this.dinilai),
      terpejam: bagi(this.pejam, this.wajah),
      senyum: bagi(this.senyum, this.wajah),
      kerut: bagi(this.kerut, this.wajah),
      mulut: bagi(this.mulut, this.wajah),
    };
  }
}

export async function buka(video) {
  const aliran = await navigator.mediaDevices.getUserMedia({ video: { width: 640, height: 480, facingMode: 'user' }, audio: false });
  let badan;
  let muka = null;
  try {
    const { FilesetResolver, PoseLandmarker, FaceLandmarker } = await import(`${PUSTAKA}/vision_bundle.mjs`);
    const berkas = await FilesetResolver.forVisionTasks(`${PUSTAKA}/wasm`);
    badan = await PoseLandmarker.createFromOptions(berkas, {
      baseOptions: { modelAssetPath: MODEL },
      runningMode: 'VIDEO',
      numPoses: 1,
    });
    muka = await FaceLandmarker.createFromOptions(berkas, {
      baseOptions: { modelAssetPath: MODEL_WAJAH },
      runningMode: 'VIDEO',
      numFaces: 1,
      outputFaceBlendshapes: true,
      outputFacialTransformationMatrixes: true,
    }).catch(() => null);
    video.srcObject = aliran;
    await video.play();
  } catch (e) {
    aliran.getTracks().forEach(t => t.stop());
    badan?.close();
    muka?.close();
    throw e;
  }
  const pencatat = new Pencatat();
  let aktif = false;
  let terakhir = -1;
  let giliran = 0;
  const jam = () => {
    terakhir = Math.max(performance.now(), terakhir + 1);
    return terakhir;
  };
  const bacaBadan = waktu => {
    const keluar = badan.detectForVideo(video, waktu);
    const titik = keluar.landmarks[0];
    keluar.close?.();
    return titik;
  };
  const bacaWajah = waktu => {
    const keluar = muka.detectForVideo(video, waktu);
    const bentuk = keluar.faceBlendshapes[0]?.categories;
    return [
      bentuk && Object.fromEntries(bentuk.map(b => [b.categoryName, b.score])),
      keluar.facialTransformationMatrixes[0]?.data,
    ];
  };
  const timer = setInterval(() => {
    if (!aktif || document.hidden || video.readyState < 2) return;
    const waktu = jam();
    giliran += 1;
    if (giliran % 2) pencatat.catat(bacaBadan(waktu), waktu);
    else if (muka) pencatat.catatWajah(...bacaWajah(waktu), waktu);
  }, JEDA);
  return {
    periksa() {
      if (video.readyState < 2) return { wajah: false, bahu: false };
      const bahu = bahuTerlihat(bacaBadan(jam()));
      if (!muka) return { wajah: bahu, bahu };
      const [bentuk, matriks] = bacaWajah(jam());
      if (bentuk && matriks) pencatat.siapkan(bentuk, matriks);
      return { wajah: !!bentuk, bahu };
    },
    mulai() { aktif = true; },
    jeda() {
      aktif = false;
      pencatat.akhir = null;
      pencatat.pejamSejak = null;
    },
    tutup() {
      clearInterval(timer);
      aliran.getTracks().forEach(t => t.stop());
      video.srcObject = null;
      badan.close();
      muka?.close();
      return pencatat.hasil();
    },
  };
}
