// Browser component checks with intercepted server actions. No backend or provider traffic.
import { build } from "esbuild";
import { chromium } from "@playwright/test";
import assert from "node:assert/strict";

const bundle = await build({
  stdin: {
    resolveDir: process.cwd(),
    loader: "tsx",
    contents: `
    import {createRoot} from "react-dom/client";
    import {DecideButtons} from "./src/app/(console)/approvals/decide-buttons";
    import {Workbench} from "./src/app/(console)/recovery/workbench";
    const items=["Alpha","Bravo"].map((name,i)=>({
      item_id:"failed_debit:"+i,kind:"failed_debit",customer_id:"test"+i,subject_id:"ref"+i,
      amount_minor:101,display_name:name,state:"failed",action:"payment_link_whatsapp",
      probability:null,expected_minor:null,why:"Test workflow"
    }));
    createRoot(document.getElementById("root")).render(<>
    <DecideButtons approvalId="fixture"/>
    <Workbench items={items}/>
    </>);
  `,
  },
  bundle: true,
  jsx: "automatic",
  write: false,
  loader: { ".css": "empty" },
  plugins: [
    {
      name: "review",
      setup(b) {
        b.onResolve({ filter: /^(next\/(link|navigation)|\.\/actions)$/ }, (a) => ({
          path: a.path,
          namespace: "fixture",
        }));
        b.onLoad({ filter: /.*/, namespace: "fixture" }, () => ({
          contents: `
      export default "a";
      export const useRouter=()=>({});
      export async function decideApproval(prev,data){window.decisions.push(data.get("grant"));return {ok:true,message:"Submitted"}}
      export function planBatch(){throw Error("unrequested preview")}
      export function launchBatch(){throw Error("unrequested batch")}
    `,
        }));
      },
    },
  ],
});
const browser = await chromium.launch({ channel: "chrome" });
try {
  for (const grant of [true, false]) {
    const page = await browser.newPage();
    const errors = [];
    page.setDefaultTimeout(3500);
    page.on("pageerror", (e) => errors.push(e.message));
    page.on("request", (r) => errors.push(r.url()));
    await page.setContent('<div id="root"></div>');
    await page.evaluate(() => {
      window.decisions = [];
    });
    await page.addScriptTag({ content: bundle.outputFiles[0].text });
    const button = (name) => page.getByRole("button", { name, exact: true });
    await button("Approve").click();
    await button("Cancel").click();
    assert.deepEqual(await page.evaluate(() => window.decisions), []);
    await button(grant ? "Approve" : "Deny").click();
    await button(grant ? "Confirm approval" : "Confirm denial").click();
    await page.getByText("Submitted").waitFor();
    assert.deepEqual(await page.evaluate(() => window.decisions), [String(grant)]);
    await page.getByLabel("select Alpha").check();
    await page.getByRole("searchbox").fill("Bravo");
    assert.equal(await page.getByLabel("select Alpha").count(), 0);
    await page.getByRole("searchbox").fill("");
    assert.equal(await page.getByLabel("select Alpha").isChecked(), false);
    assert.deepEqual(errors, []);
    await page.close();
  }
  console.log("Approval, cancellation, denial and recovery filtering passed with fixture actions.");
} finally {
  await browser.close();
}
