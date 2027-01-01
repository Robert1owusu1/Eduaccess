export const RATE = 16_000;
export const MAX_SECONDS = 30;
export const PART_SECONDS = 29; // 15 was tried: no more accurate, and over twice the waiting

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

/**
 * Cuts long speech into parts that Whisper can read (30 seconds at most), at the quietest moment near the end of
 * each part. Speech that already fits is returned untouched. Parts with no sound in them are left out.
 */
export function splitSpeech(samples: Float32Array, longest = PART_SECONDS, rate = RATE): Float32Array[] {
  const step = rate / 20; // 50 ms
  const early = Math.round(longest * 0.4 * 20), late = longest * 20 - 5; // where a cut may be, in steps
  const loud: number[] = [];
  for (let i = 0; i + step <= samples.length; i += step)
    loud.push(samples.subarray(i, i + step).reduce((s, x) => s + x * x, 0));
  const parts: Float32Array[] = [];
  let from = 0;
  while (samples.length > MAX_SECONDS * rate && samples.length - from > longest * rate) {
    // Look for the quietest half second. Of equal ones, the latest wins, for fewer cuts.
    const start = from / step;
    let best = start + late, least = Infinity;
    for (let at = start + early; at <= start + late; at++) {
      let sum = 0;
      for (let k = at - 5; k < at + 5; k++) sum += loud[k]!;
      if (sum <= least) { least = sum; best = at; }
    }
    parts.push(samples.subarray(from, best * step));
    from = best * step;
  }
  parts.push(samples.subarray(from));
  if (parts.length === 1) return parts;
  return parts.filter((p) => p.length >= rate / 2 && p.some((x) => Math.abs(x) >= 0.01)); // the engine refuses less
}

/** Any sound the browser can open, turned into mono 16 kHz WAV on this computer. */
export const toWav = async (sound: Blob) => encodeWav(await toSamples(sound));

/** The same, before it is packed as WAV. A longer sound than `max` seconds is refused. */
export async function toSamples(sound: Blob, max = MAX_SECONDS): Promise<Float32Array> {
  const context = new AudioContext();
  try {
    const decoded = await context.decodeAudioData(await sound.arrayBuffer());
    if (decoded.duration > max + 0.5) throw new RangeError("too long");
    const offline = new OfflineAudioContext(1, Math.max(1, Math.min(Math.ceil(decoded.duration * RATE), max * RATE)), RATE);
    const source = offline.createBufferSource();
    source.buffer = decoded;
    source.connect(offline.destination);
    source.start();
    return (await offline.startRendering()).getChannelData(0);
  } finally {
    await context.close();
  }
}
