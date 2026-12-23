import { Demo } from "@/components/workforce/demo";
export const metadata = { title: "Interactive demo" };
export default function Simulator() {
  return (
    <main className="wf-inner wf-lab">
      <div className="wf-kicker">
        <i />
        Recovery simulator
      </div>
      <h1>
        Take a case from <em>start to finish.</em>
      </h1>
      <p>
        Choose a problem and a customer outcome. All events are fictional. No merchant account or card required.
      </p>
      <Demo />
    </main>
  );
}
