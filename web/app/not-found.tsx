import Link from "next/link";

export default function NotFound() {
  return (
    <div className="page-head"><div className="wrap">
      <h1>This page does not exist</h1>
      <p className="lede">The address may be old or mistyped. <Link href="/">Go to the front page</Link>.</p>
    </div></div>
  );
}
