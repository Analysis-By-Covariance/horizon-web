const VERSI = '1.2.3';
const PUSTAKA = `https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@${VERSI}`;
const MODEL = 'https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_lite/float16/1/pose_landmarker_lite.task';
const JEDA = 200;

export class Pencatat {
  constructor() {
    this.frame = 0;
    this.terbaca = 0;
    this.jarak = 0;
    this.detik = 0;
    this.toleh = 0;
    this.akhir = null;
  }

  catat(titik, waktu) {
    this.frame += 1;
    const jelas = titik && [0, 11, 12].every(i => titik[i] && (titik[i].visibility ?? 1) > 0.5);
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

  hasil() {
    return {
      frame: this.frame,
      terbaca: this.terbaca,
      detik: Math.round(this.detik),
      gerak: this.detik ? this.jarak / this.detik : 0,
      menoleh: this.terbaca ? this.toleh / this.terbaca : 0,
    };
  }
}

export async function buka(video) {
  const aliran = await navigator.mediaDevices.getUserMedia({ video: { width: 640, height: 480, facingMode: 'user' }, audio: false });
  let model;
  try {
    const { FilesetResolver, PoseLandmarker } = await import(`${PUSTAKA}/vision_bundle.mjs`);
    const berkas = await FilesetResolver.forVisionTasks(`${PUSTAKA}/wasm`);
    model = await PoseLandmarker.createFromOptions(berkas, {
      baseOptions: { modelAssetPath: MODEL },
      runningMode: 'VIDEO',
      numPoses: 1,
    });
    video.srcObject = aliran;
    await video.play();
  } catch (e) {
    aliran.getTracks().forEach(t => t.stop());
    model?.close();
    throw e;
  }
  const pencatat = new Pencatat();
  let aktif = false;
  let terakhir = -1;
  const timer = setInterval(() => {
    if (!aktif || document.hidden || video.readyState < 2) return;
    const waktu = Math.max(performance.now(), terakhir + 1);
    terakhir = waktu;
    const keluar = model.detectForVideo(video, waktu);
    pencatat.catat(keluar.landmarks[0], waktu);
    keluar.close?.();
  }, JEDA);
  return {
    mulai() { aktif = true; },
    jeda() { aktif = false; pencatat.akhir = null; },
    tutup() {
      clearInterval(timer);
      aliran.getTracks().forEach(t => t.stop());
      video.srcObject = null;
      model.close();
      return pencatat.hasil();
    },
  };
}
