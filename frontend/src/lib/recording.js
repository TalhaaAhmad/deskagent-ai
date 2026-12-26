// What a recording is called, and what its picture and its sound are made of.

const TYPES = ["audio/webm;codecs=opus", "audio/mp4", "audio/ogg;codecs=opus"]; // the server knows these three

/** The first type this browser can record. Safari has mp4, and the others webm. */
export const recordingType = (supported) => TYPES.find(supported) ?? null;

/** 65 -> "1:05" */
export const clock = (seconds) => `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, "0")}`;

/** The loudest moment of each part, from 0 to 1, where 1 is the loudest of all: the bars of a voice message. */
export function barsOf(samples, count) {
  const step = Math.max(1, samples.length / count);
  const bars = Array.from({ length: count }, (_, n) => {
    let loudest = 0;
    for (let i = Math.floor(n * step); i < Math.min(samples.length, (n + 1) * step); i++) loudest = Math.max(loudest, Math.abs(samples[i]));
    return loudest;
  });
  const top = Math.max(...bars);
  return top > 0.01 ? bars.map((bar) => bar / top) : bars.map(() => 0); // silence stays flat
}

/** The samples as a WAV file. Every browser plays it, knows how long it is and can jump in it. */
export function wavOf(samples, rate) {
  const view = new DataView(new ArrayBuffer(44 + samples.length * 2));
  const write = (at, letters) => [...letters].forEach((letter, n) => view.setUint8(at + n, letter.charCodeAt(0)));
  write(0, "RIFF");
  view.setUint32(4, 36 + samples.length * 2, true);
  write(8, "WAVEfmt ");
  view.setUint32(16, 16, true);
  view.setUint16(20, 1, true); // plain samples
  view.setUint16(22, 1, true); // one channel
  view.setUint32(24, rate, true);
  view.setUint32(28, rate * 2, true);
  view.setUint16(32, 2, true);
  view.setUint16(34, 16, true);
  write(36, "data");
  view.setUint32(40, samples.length * 2, true);
  samples.forEach((sample, n) => view.setInt16(44 + n * 2, Math.max(-1, Math.min(1, sample)) * 32767, true));
  return view.buffer;
}
