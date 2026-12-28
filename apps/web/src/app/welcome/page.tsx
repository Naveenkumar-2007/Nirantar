import { Home } from "@/components/public/home";
export const metadata = {
  title: { absolute: "Nirantar — AI revenue recovery" },
  openGraph: {
    title: "Nirantar | Revenue recovery infrastructure",
    description: "Find revenue that’s slipping away. Win it back.",
  },
  description:
    "Follow a failed subscription through diagnosis, respectful outreach and payment verification with Nirantar.",
};
export default function Welcome() {
  return (
    <>
      <script
        type="application/ld+json"
        dangerouslySetInnerHTML={{
          __html: JSON.stringify({
            "@context": "https://schema.org",
            "@type": "SoftwareApplication",
            name: "Nirantar",
            applicationCategory: "FinanceApplication",
            operatingSystem: "Web",
            description: "Payment recovery and settlement review for merchants.",
          }),
        }}
      />
      <Home />
    </>
  );
}
