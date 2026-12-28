import "@fontsource-variable/fraunces";
import "./public.css";
import "./revenue.css";
import "./cinema.css";
import "./focus.css";
import "./case-story.css";
import { Header, Footer } from "@/components/public/navigation";

export default function PublicLayout({ children }: { children: React.ReactNode }) {
  return (
    <div className="market">
      <Header />
      {children}
      <Footer />
    </div>
  );
}
