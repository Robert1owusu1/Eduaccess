export const RATE = 16_000;
export const MAX_SECONDS = 30;

/** Mono 16-bit WAV, the format the speech engine reads. */
export function encodeWav(samples: Float32Array, rate = RATE): ArrayBuffer {
  const out = new DataView(new ArrayBuffer(44 + samples.length * 2));
  const text = (at: number, s: string) => [...s].forEach((c, i) => out.setUint8(at + i, c.charCodeAt(0)));
  text(0, "RIFF");
  out.setUint32(4, 36 + samples.length * 2, true);
  text(8, "WAVEfmt ");
  out.setUint32(16, 16, true);
  out.setUint16(20, 1, true);
  out.setUint16(22, 1, true);
  out.setUint32(24, rate, true);
  out.setUint32(28, rate * 2, true);
  out.setUint16(32, 2, true);
  out.setUint16(34, 16, true);
  text(36, "data");
  out.setUint32(40, samples.length * 2, true);
  samples.forEach((x, i) => out.setInt16(44 + i * 2, Math.round(Math.max(-1, Math.min(1, x)) * 32767), true));
  return out.buffer as ArrayBuffer;
}

/** Any sound the browser can open, turned into mono 16 kHz WAV on this computer. */
export async function toWav(sound: Blob): Promise<ArrayBuffer> {
  const context = new AudioContext();
  try {
    const decoded = await context.decodeAudioData(await sound.arrayBuffer());
    if (decoded.duration > MAX_SECONDS + 0.5) throw new RangeError("too long");
    const offline = new OfflineAudioContext(1, Math.max(1, Math.min(Math.ceil(decoded.duration * RATE), MAX_SECONDS * RATE)), RATE);
    const source = offline.createBufferSource();
    source.buffer = decoded;
    source.connect(offline.destination);
    source.start();
    return encodeWav((await offline.startRendering()).getChannelData(0));
  } finally {
    await context.close();
  }
}
