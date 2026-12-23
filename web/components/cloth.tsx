import { PARTS, type State } from "@/lib/content";

// Strip-woven cloth, as in a northern Ghanaian smock: narrow strips sewn side by side.
// Each strip is one part of the study. Woven cloth is finished work; bare threads are work still to do.
const C = { cotton: "#f4f6ff", sky: "#8fa6f2", night: "#0d1440", gold: "#ffc540", leaf: "#3fae7c" };
type Stripe = [width: number, colour: string];
const STRIPES: Stripe[][] = [
  [[8, C.night], [10, C.cotton], [4, C.night], [10, C.cotton], [32, C.gold], [10, C.cotton], [4, C.night], [10, C.cotton], [8, C.night]],
  [[22, C.cotton], [6, C.night], [6, C.sky], [6, C.night], [16, C.cotton], [6, C.night], [6, C.sky], [6, C.night], [22, C.cotton]],
  [[12, C.leaf], [6, C.cotton], [12, C.night], [6, C.cotton], [24, C.leaf], [6, C.cotton], [12, C.night], [6, C.cotton], [12, C.leaf]],
  [[6, C.cotton], [18, C.sky], [6, C.cotton], [12, C.night], [12, C.gold], [12, C.night], [6, C.cotton], [18, C.sky], [6, C.cotton]],
  [[30, C.sky], [6, C.night], [24, C.cotton], [6, C.night], [30, C.sky]],
  [[10, C.gold], [10, C.cotton], [10, C.gold], [36, C.cotton], [10, C.gold], [10, C.cotton], [10, C.gold]],
];
const WIDTH = 96;
const WOVEN: Record<State, number> = { done: 1, ready: 0.34, waiting: 0.05 };

function Strip({ index, state, length, id }: { index: number; state: State; length: number; id: string }) {
  const woven = length * WOVEN[state];
  let x = 0;
  const bands = STRIPES[index]!.map(([w, colour]) => {
    const at = x;
    x += w;
    return { at, w, colour };
  });
  const thread = (colour: string) => (colour === C.night ? C.sky : colour);
  return (
    <>
      {bands.flatMap((b) =>
        Array.from({ length: Math.max(1, Math.round(b.w / 6)) }, (_, i) => (
          <line key={`${b.at}-${i}`} x1={b.at + 3 + i * 6} x2={b.at + 3 + i * 6} y1={0} y2={length}
                stroke={thread(b.colour)} strokeWidth={1.25} opacity={0.75} />
        )),
      )}
      <g className="woven" style={{ animationDelay: `${index * 90}ms` }}>
        {bands.map((b) => <rect key={b.at} x={b.at} width={b.w} height={woven} fill={b.colour} />)}
        <rect width={WIDTH} height={woven} fill={`url(#${id})`} />
      </g>
    </>
  );
}

function Weave({ id }: { id: string }) {
  return (
    <pattern id={id} width="6" height="6" patternUnits="userSpaceOnUse">
      <path d="M0 1.5h3M3 4.5h3" stroke="#0d1440" strokeOpacity=".3" strokeWidth="1.4" />
      <path d="M3 1.5h3M0 4.5h3" stroke="#fff" strokeOpacity=".22" strokeWidth="1.4" />
    </pattern>
  );
}

/** The whole cloth. Decorative: the same facts are written out in the progress list. */
export function Cloth() {
  const length = 760;
  return (
    <svg className="cloth" viewBox={`0 0 ${PARTS.length * (WIDTH + 3)} ${length}`} preserveAspectRatio="none" aria-hidden="true">
      <defs><Weave id="weave" /></defs>
      {PARTS.map((p, i) => (
        <g key={p.title} transform={`translate(${i * (WIDTH + 3)} 0)`}>
          <Strip index={i} state={p.state} length={length} id="weave" />
        </g>
      ))}
    </svg>
  );
}

/** One strip lying on its side, beside its line in the progress list. */
export function StripRow({ index, state }: { index: number; state: State }) {
  const id = `weave-${index}`;
  return (
    <svg className="strip-row" viewBox={`0 0 300 ${WIDTH}`} preserveAspectRatio="xMinYMid slice" aria-hidden="true">
      <defs><Weave id={id} /></defs>
      <g transform={`matrix(0 1 1 0 0 0)`}>
        <Strip index={index} state={state} length={300} id={id} />
      </g>
    </svg>
  );
}
