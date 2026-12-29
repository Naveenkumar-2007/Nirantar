import "./entry.css";
import Link from "next/link";
import { returnPath } from "@/lib/return-path";

const ERRORS: Record<string, string> = {
  expired: "That sign-in took too long. Please try again.",
  signin_failed: "We couldn't complete your sign-in. Please try again.",
  session: "Your session ended. Please sign in again.",
};

export default async function LoginPage({
  searchParams,
}: {
  searchParams: Promise<{ returnTo?: string; error?: string }>;
}) {
  const { returnTo, error } = await searchParams;
  const rt = returnPath(returnTo);
  const q = `returnTo=${encodeURIComponent(rt)}`;
  return (
    <main className="entry">
      <div>
        <section>
          <Link href="/welcome" className="entryBrand">
            nirantar.
          </Link>
          <h1>Run your recovery operations with confidence.</h1>
          <p>Sign in to your Nirantar business workspace.</p>
          {process.env.NIRANTAR_LOCAL_REVIEW === "1" && <p className="entryNotice">{process.env.NIRANTAR_AWS_PILOT === "1" ? "AWS private pilot" : "Local workspace"} · Use test data only. No payments or outreach.</p>}
          {process.env.NIRANTAR_DEMO === "1" && (
            <p className="entryNotice">Local sandbox · Test identities only</p>
          )}
          {error && Object.hasOwn(ERRORS, error) && <p role="alert">{ERRORS[error]}</p>}
          <a href={`/auth/login?${q}`}>Sign in</a>
          <a href={`/auth/login?${q}&signup=1`}>Create an account</a>
          <Link href="/welcome/demo">Explore demo workspace →</Link>
          <p>Forgot your password? Choose Sign in, then Forgot password. Delivery requires email setup. <Link href="/welcome/contact" className="entryBrand" style={{display:"inline",font:"inherit",textDecoration:"underline"}}>Get support</Link></p>
        </section>
        <div aria-hidden="true" />
      </div>
    </main>
  );
}
