import "./workforce.css";
import { Header, Footer } from "@/components/workforce/shell";

export default function PublicLayout({ children }: { children: React.ReactNode }) {
  return (
    <div className="wf">
      <Header />
      {children}
      <Footer />
    </div>
  );
}
