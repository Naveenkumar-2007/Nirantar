import {chromium, expect} from "@playwright/test";
import {mkdir} from "node:fs/promises";
const host = "http://localhost:13010";
const out = "build/aws-pilot";
await mkdir(out, {recursive:true});
const browser=await chromium.launch();
try {
  for (const width of [1440,390]) {
    const p=await browser.newPage({viewport:{width,height:920},reducedMotion:width===390?"reduce":"no-preference"});
    const errors=[];
    p.on("pageerror",e=>errors.push(e.name));
    p.on("response",r=>{if(r.status()>=400) errors.push(r.status());});
    await p.goto(host+"/welcome",{waitUntil:"networkidle"});
    await expect(p.locator(".services a")).toHaveCount(8);
    expect(await p.evaluate(()=>document.documentElement.scrollWidth)).toBe(width);
    await p.screenshot({path:out+"/welcome-"+width+".jpg",fullPage:true});
    const lab=p.locator("#lab");
    for(let i=0;i<8;i++) {
      await p.goto(host+"/welcome/demo/?scenario="+i,{waitUntil:"networkidle"});
      await expect(lab.getByLabel("Customer and payment checks")).toBeVisible();
      console.log(width,i,await lab.locator("h2").first().innerText());
      const approve=lab.getByText("Approve simulation",{exact:true});
      if(i===0) {
        await expect(approve).toHaveCount(0);
        await lab.getByText("Advance past retry window").click();
        for (const check of ["opted-out","duplicate","eligible"]) {
          await lab.getByLabel("Customer and payment checks").selectOption(check);
          await expect(approve).toHaveCount(check==="eligible"?1:0);
        }
        for (const action of ["Approve simulation","Complete payment","Simulate provider confirmation","Simulate settlement confirmation"])
          await lab.getByRole("button",{name:new RegExp(action)}).click();
        await expect(lab).toContainText("Bank credit not yet matched");
        await p.screenshot({path:out+"/settlement-"+width+".jpg",fullPage:true});
      } else if (i===2) await expect(lab).toContainText("₹30,000");
      else if (i!==1) await expect(approve).toHaveCount(0);
    }
    expect(errors).toEqual([]);
    await p.close();
  }
} finally {await browser.close();}
