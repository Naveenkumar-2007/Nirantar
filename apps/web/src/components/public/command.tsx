import Link from "next/link";
import {
  ChevronRight,
  House,
  RefreshCw,
  Layers,
  ChartNoAxesColumn,
  Settings,
  Wallet,
  ShoppingCart,
  ReceiptText,
} from "lucide-react";
export function CommandCentre({ captured = false }: { captured?: boolean }) {
  return (
    <div className="command">
      <div className="rail" aria-hidden="true">
        <b>nirantar.</b>
        {[House, RefreshCw, Wallet, Layers, ChartNoAxesColumn, Settings].map((Icon, i) => (
          <span key={i}>
            <Icon /> {["Overview", "Recovery", "Payments", "Workflows", "Reports", "Settings"][i]}
          </span>
        ))}
      </div>
      <div className="display">
        <h2>Recovery Command Centre</h2>
        <span>Sample workspace</span>
        {[RefreshCw, ShoppingCart, ReceiptText].map((Icon, i) => (
          <Link className="caseRow" href={"/welcome/demo?scenario=" + (captured && i === 0 ? 7 : i)} key={i}>
            <Icon />
            <span>
              {["Subscription renewal", "Checkout", "Invoice"][i]}
              <b>{["₹2,499", "₹4,999", "₹50,000"][i]}</b>
            </span>
            <strong>{[captured ? "Captured" : "Retry scheduled", "Review", "Partially paid"][i]}</strong>
            <ChevronRight />
          </Link>
        ))}
        <i>{captured ? "Sample · Bank match pending" : "Sample data"}</i>
      </div>
    </div>
  );
}
