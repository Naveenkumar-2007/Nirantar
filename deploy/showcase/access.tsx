import Link from "next/link";
import Image from "next/image";

export default function Access() {
  return <main className="wrap accessPage">
    <div>
      <small>nirantar. · Workspace access</small>
      <h1>Choose your workspace.</h1>
      <article>
        <h2>Interactive demo</h2>
        <p>Explore eight fictional recovery cases, review a reminder and trace a payment to settlement. No account required.</p>
        <Link className="cta" href="/welcome/demo">Open demo workspace →</Link>
      </article>
      <article>
        <h2>Business sign-in</h2>
        <p>Business registration and sign-in are unavailable on this public sandbox. A private deployment with verified identity and persistent storage is required. Never enter business credentials here.</p>
        <Link href="/welcome/integrations">Review connection requirements</Link>
      </article>
      <article>
        <h2>Platform administration</h2>
        <p>Only provisioned operators can sign in through the private environment. There is no public administrator account.</p>
        <Link href="/welcome/security">Review safeguards</Link>
      </article>
    </div>
    <Image src="/welcome/v8/sector0.webp" alt="A billing workspace with a renewal under review" width={860} height={660} unoptimized />
  </main>;
}
