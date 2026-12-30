// Musique du film Novyance, composée en code (aucun droit d'auteur) : 128 BPM, 28 s, 15 mesures, La mineur.
// Production : grosse caisse (sub + attaque), clap avec réverbération, charlestons en doubles croches,
// basse et nappes « pompées » par la grosse caisse (sidechain), arpège pincé, montées et impacts calés
// sur les scènes du film (4, 8, 12, 15, 19, 24 s), respiration cinéma à 12-14 s, coupure à 26-28 s,
// accord final. Bruitages (clavier, envoi, notifications, souffles) par-dessus.
// Sortie : public/musique.wav (44,1 kHz, stéréo, 16 bits).
import { writeFileSync, mkdirSync } from "node:fs";

const K = 120 / 128;                                            // tempo 128 : on écrit en « temps 120 », on resserre
const SR = 44100, DUREE = 30 * K, N = Math.ceil(SR * DUREE), BEAT = 0.5 * K, DC = BEAT / 4;
const L = new Float32Array(N), R = new Float32Array(N);       // piste principale
const EL = new Float32Array(N), ER = new Float32Array(N);     // envoi vers la réverbération
const SC = new Float32Array(N).fill(1);                         // courbe de sidechain (1 = plein volume)
let graine = 11;
const bruit = () => ((graine = (graine * 16807) % 2147483647) / 2147483647) * 2 - 1;
const hz = (midi) => 440 * Math.pow(2, (midi - 69) / 12);

function ajoute(t0, son, gain = 1, pan = 0, envoi = 0, pompe = false) {
  const i0 = Math.floor(t0 * K * SR);
  const gl = gain * Math.min(1, 1 - pan), gr = gain * Math.min(1, 1 + pan);
  for (let i = 0; i < son.length && i0 + i < N; i++) {
    if (i0 + i < 0) continue;
    const k = pompe ? SC[i0 + i] : 1, x = son[i] * k;
    L[i0 + i] += x * gl; R[i0 + i] += x * gr;
    if (envoi) { EL[i0 + i] += x * gl * envoi; ER[i0 + i] += x * gr * envoi; }
  }
}

// ---------------------------------------------------------------- instruments
function kick() {
  const n = Math.floor(0.45 * SR), s = new Float32Array(n); let ph = 0;
  for (let i = 0; i < n; i++) {
    const t = i / SR, f = 48 + 130 * Math.exp(-t * 32);
    ph += (2 * Math.PI * f) / SR;
    s[i] = (Math.tanh(Math.sin(ph) * 1.6) * Math.exp(-t * 5.5) + bruit() * Math.exp(-t * 900) * 0.5) * 0.95;
  }
  return s;
}
function clap() {
  const n = Math.floor(0.35 * SR), s = new Float32Array(n); let lp = 0;
  for (let i = 0; i < n; i++) {
    const t = i / SR;
    const salves = [0, 0.011, 0.022].reduce((a, d) => a + (t >= d ? Math.exp(-(t - d) * 140) : 0), 0) + Math.exp(-t * 18) * 0.5;
    const b = bruit(); lp += (b - lp) * 0.35;
    s[i] = (b - lp) * salves * 0.8;
  }
  return s;
}
function caisse() {
  const n = Math.floor(0.2 * SR), s = new Float32Array(n);
  for (let i = 0; i < n; i++) { const t = i / SR; s[i] = (Math.sin(2 * Math.PI * 185 * t) * Math.exp(-t * 30) * 0.8 + bruit() * Math.exp(-t * 22) * 0.6); }
  return s;
}
function hat(ouvert, eclat = 1) {
  const n = Math.floor((ouvert ? 0.22 : 0.045) * SR), s = new Float32Array(n); let prev = 0;
  for (let i = 0; i < n; i++) {
    const t = i / SR, b = bruit();
    const metal = Math.sign(Math.sin(2 * Math.PI * 6800 * t)) * 0.3 + Math.sign(Math.sin(2 * Math.PI * 9100 * t)) * 0.2;
    s[i] = ((b - prev) * 0.7 + metal * 0.3) * Math.exp(-t * (ouvert ? 12 : 85)) * 0.35 * eclat; prev = b;
  }
  return s;
}
function basse(midi, duree) {
  const n = Math.floor(duree * SR), s = new Float32Array(n), f = hz(midi); let lp = 0;
  for (let i = 0; i < n; i++) {
    const t = i / SR, env = Math.min(1, t * 400) * Math.exp(-t * 2.2);
    let x = 0; for (let h = 1; h <= 6; h++) x += Math.sin(2 * Math.PI * f * h * t) / h;
    lp += (x - lp) * (0.06 + 0.25 * Math.exp(-t * 14));
    s[i] = (lp * 0.8 + Math.sin(2 * Math.PI * f * t) * 0.6) * env * 0.55;
  }
  return s;
}
function pince(midi, duree = 0.32) {
  const n = Math.floor(duree * SR), s = new Float32Array(n), f = hz(midi);
  for (let i = 0; i < n; i++) {
    const t = i / SR, env = Math.min(1, t * 900) * Math.exp(-t * 11);
    s[i] = Math.sin(2 * Math.PI * f * t + Math.sin(2 * Math.PI * f * 2 * t) * 1.2 * Math.exp(-t * 18)) * env * 0.32;
  }
  return s;
}
function nappe(midis, duree, ouverture = 1) {
  const n = Math.floor(duree * SR), s = new Float32Array(n); let lp = 0;
  for (let i = 0; i < n; i++) {
    const t = i / SR, env = Math.min(1, t / 0.25) * Math.min(1, (duree - t) / 0.35);
    let x = 0;
    for (const m of midis) for (const d of [-0.11, 0, 0.12]) {
      const f = hz(m + d);
      x += Math.sin(2 * Math.PI * f * t) + Math.sin(2 * Math.PI * f * 2 * t) * 0.35 + Math.sin(2 * Math.PI * f * 3 * t) * 0.15;
    }
    lp += (x - lp) * (0.05 + 0.12 * ouverture);
    s[i] = lp * env * 0.045;
  }
  return s;
}
function impact() {
  const n = Math.floor(1.6 * SR), s = new Float32Array(n); let ph = 0;
  for (let i = 0; i < n; i++) {
    const t = i / SR, f = 36 + 70 * Math.exp(-t * 9); ph += (2 * Math.PI * f) / SR;
    s[i] = (Math.tanh(Math.sin(ph) * 2) * 0.9 + bruit() * 0.3 * Math.exp(-t * 14)) * Math.exp(-t * 2.2);
  }
  return s;
}
function montee(duree) {
  const n = Math.floor(duree * SR), s = new Float32Array(n); let lp = 0;
  for (let i = 0; i < n; i++) {
    const t = i / n; lp += (bruit() - lp) * (0.02 + 0.5 * t * t);
    s[i] = lp * t * t * 0.9 + Math.sin(2 * Math.PI * (200 + 1400 * t * t) * (i / SR)) * t * t * 0.06;
  }
  return s;
}

// ---------------------------------------------------------------- arrangement (Am, F, C, G)
const GRILLE = [
  { b: 45, n: [57, 60, 64, 69] }, { b: 41, n: [53, 57, 60, 65] },
  { b: 48, n: [55, 60, 64, 67] }, { b: 43, n: [55, 59, 62, 67] },
];
const ARP = [0, 2, 1, 3, 2, 1, 3, 2];
const respiration = (m) => m === 6;                    // 12-14 s : le plan photo, on respire
const plein = (m) => m >= 2 && !respiration(m) && m !== 13;
const KI = kick(), CL = clap(), K2 = caisse();

// sidechain : chaque grosse caisse creuse le volume des nappes et de la basse
const tempsKick = [];
for (let m = 0; m < 15; m++) for (let b = 0; b < 4; b++) {
  if (m === 13 || (m < 2 && b % 2) || (respiration(m) && b !== 0)) continue;
  tempsKick.push(m * 2 + b * 0.5);
}
for (const t of tempsKick) {
  const i0 = Math.floor(t * K * SR);
  for (let i = 0; i < 0.32 * SR && i0 + i < N; i++) SC[i0 + i] = Math.min(SC[i0 + i], 0.25 + 0.75 * Math.min(1, i / (0.32 * SR)) ** 1.6);
}

for (let m = 0; m < 15; m++) {
  const t0 = m * 2, g = GRILLE[m % 4];
  if (m === 13) continue;
  const ouv = m < 2 ? 0.25 : respiration(m) ? 0.5 : 1;
  ajoute(t0, nappe(g.n, 2.05, ouv), m < 2 ? 0.7 : 0.55, 0, 0.3, true);
  for (let d = 0; d < 16; d++) {
    if (m < 1 && d < 8) continue;
    const note = g.n[ARP[d % 8]] + (d >= 8 && m % 2 ? 12 : 0);
    ajoute(t0 + d * 0.125, pince(note), (d % 4 === 0 ? 0.75 : 0.45) * (respiration(m) ? 1.4 : 1), d % 2 ? 0.35 : -0.35, 0.5);
  }
  if (m >= 2 && !respiration(m)) for (let c = 0; c < 8; c++) ajoute(t0 + c * 0.25, basse(g.b + (c === 7 ? 12 : 0), BEAT / 2), 0.9, 0, 0, true);
}
for (const t of tempsKick) ajoute(t, KI, 1.25);
for (let m = 0; m < 15; m++) {
  if (!plein(m)) continue;
  const t0 = m * 2;
  for (const b of [1, 3]) { ajoute(t0 + b * 0.5, CL, 0.85, 0.05, 0.4); ajoute(t0 + b * 0.5, K2, 0.35); }
  for (let d = 0; d < 16; d++) { const off = d % 4 === 2; ajoute(t0 + d * 0.125, hat(off, d % 2 ? 0.6 : 1), off ? 0.55 : 0.4, 0.3); }
}
ajoute(2.4, montee(1.6), 0.7);
for (const t of [4, 8, 12, 15, 19, 24]) ajoute(t, impact(), t === 4 ? 0.9 : 0.7, 0, 0.3);
ajoute(26, montee(2), 1);
ajoute(28, impact(), 0.95, 0, 0.4);
ajoute(28, nappe([45, 57, 60, 64, 69, 72], 2, 1), 1.6, 0, 0.6);
[69, 72, 76, 81].forEach((n, i) => ajoute(28 + i * 0.12, pince(n, 1.2), 0.8, i % 2 ? 0.3 : -0.3, 0.7));

// ---------------------------------------------------------------- bruitages
function clic() {
  const n = Math.floor(0.028 * SR), s = new Float32Array(n), f = 1800 + Math.abs(bruit()) * 1400;
  for (let i = 0; i < n; i++) { const t = i / SR; s[i] = (bruit() * 0.6 + Math.sin(2 * Math.PI * f * t) * 0.4) * Math.exp(-t * 260); }
  return s;
}
function ding(f0) {
  const n = Math.floor(0.9 * SR), s = new Float32Array(n);
  for (let i = 0; i < n; i++) { const t = i / SR; s[i] = (Math.sin(2 * Math.PI * f0 * t) + 0.5 * Math.sin(2 * Math.PI * f0 * 2.01 * t) + 0.2 * Math.sin(2 * Math.PI * f0 * 3 * t)) * Math.exp(-t * 6) * 0.5; }
  return s;
}
function souffle(duree) {
  const n = Math.floor(duree * SR), s = new Float32Array(n); let lp = 0;
  for (let i = 0; i < n; i++) { const t = i / n; lp += (bruit() - lp) * (0.04 + 0.25 * t); s[i] = lp * Math.sin(Math.PI * t) * 0.9; }
  return s;
}
let tc = 4.64;
while (tc < 6.8) { if (tc < 6.18 || tc > 6.3) ajoute(tc, clic(), 0.22, bruit() * 0.4); tc += (0.045 + Math.abs(bruit()) * 0.06) / K; }
function pop(f0) { const n = Math.floor(0.14 * SR), s = new Float32Array(n); let ph = 0; for (let i = 0; i < n; i++) { const t = i / SR; ph += 2 * Math.PI * (f0 + 900 * t * 4) / SR; s[i] = Math.sin(ph) * Math.exp(-t * 34); } return s; }
for (let i = 1; i < 6; i++) ajoute(i * 0.5, pop(260 + i * 40), 0.7, i % 2 ? 0.3 : -0.3, 0.2);
ajoute(7.3, clic(), 0.9); ajoute(7.32, pop(500), 0.6);
ajoute(7.62, souffle(0.5), 1);
for (const t of [3.6, 11.7, 14.7, 18.7, 23.7]) ajoute(t, souffle(0.4), 0.7);
ajoute(16.35, ding(1760), 0.35, -0.3, 0.4);
[[19.72, 1318.5], [20.47, 1568], [21.22, 1760], [21.97, 2093]].forEach(([t, f]) => ajoute(t, ding(f), 0.55, 0, 0.4));

// ---------------------------------------------------------------- réverbération (Schroeder : 4 peignes + 2 passe-tout)
function reverb(x, decal) {
  const y = new Float32Array(N);
  for (const [d, g] of [[1557, 0.82], [1617, 0.81], [1491, 0.83], [1422, 0.8]]) {
    const buf = new Float32Array(d + decal); let k = 0, lp = 0;
    for (let i = 0; i < N; i++) { const o = buf[k]; lp += (o - lp) * 0.4; buf[k] = x[i] + lp * g; k = (k + 1) % buf.length; y[i] += o * 0.25; }
  }
  for (const [d, g] of [[225, 0.5], [556, 0.5]]) {
    const buf = new Float32Array(d); let k = 0;
    for (let i = 0; i < N; i++) { const b = buf[k], v = y[i] + b * g; y[i] = b - v * g; buf[k] = v; k = (k + 1) % d; }
  }
  return y;
}
const RL = reverb(EL, 0), RR = reverb(ER, 23);
for (let i = 0; i < N; i++) { L[i] += RL[i] * 0.55; R[i] += RR[i] * 0.55; }

// ---------------------------------------------------------------- mastering : saturation douce, normalisation, fondu
let max = 0;
for (let i = 0; i < N; i++) { L[i] = Math.tanh(L[i] * 0.9); R[i] = Math.tanh(R[i] * 0.9); max = Math.max(max, Math.abs(L[i]), Math.abs(R[i])); }
const buf = Buffer.alloc(44 + N * 4);
buf.write("RIFF", 0); buf.writeUInt32LE(36 + N * 4, 4); buf.write("WAVE", 8); buf.write("fmt ", 12);
buf.writeUInt32LE(16, 16); buf.writeUInt16LE(1, 20); buf.writeUInt16LE(2, 22); buf.writeUInt32LE(SR, 24);
buf.writeUInt32LE(SR * 4, 28); buf.writeUInt16LE(4, 32); buf.writeUInt16LE(16, 34); buf.write("data", 36); buf.writeUInt32LE(N * 4, 40);
for (let i = 0; i < N; i++) {
  const fondu = Math.min(1, (N - i) / (SR * 0.8)) * Math.min(1, i / (SR * 0.02));
  buf.writeInt16LE(Math.round((L[i] / max) * 0.9 * fondu * 32767), 44 + i * 4);
  buf.writeInt16LE(Math.round((R[i] / max) * 0.9 * fondu * 32767), 46 + i * 4);
}
mkdirSync("public", { recursive: true });
writeFileSync("public/musique.wav", buf);
console.log("public/musique.wav", (buf.length / 1e6).toFixed(1), "Mo");
