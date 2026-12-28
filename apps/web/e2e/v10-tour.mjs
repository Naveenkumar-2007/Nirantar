import { chromium, expect } from "@playwright/test";
const browser = await chromium.launch();
const dir = "build/v10/";
const viewport = { width: 1366, height: 880 };
const context = await browser.newContext({viewport,recordVideo:{dir,size:viewport}});
const page = await context.newPage();
const errors=[];
page.on("pageerror",e=>errors.push(e.message));
page.on("console",m=>{if(m.type()==="error")errors.push(m.text())});
try{
 await page.goto("http://127.0.0.1:3459/welcome",{waitUntil:"networkidle"});
 const lab=page.locator("#lab");
 await expect(lab).toContainText("WAIT");
 const distance=await lab.evaluate(e=>e.getBoundingClientRect().top-86);
 for(const direction of [1,-1,1]){
 for(let i=0;i<48;i++){await page.mouse.wheel(0,direction*Math.round(distance/48));await page.waitForTimeout(55)}
 await page.waitForTimeout(440)
 }
 await lab.getByText("Advance past retry window").click();
 await lab.locator("select").last().selectOption("opted-out");
 await expect(lab.getByText("Approve simulation")).toHaveCount(0);
 await lab.screenshot({path:dir+"blocked.jpg"});
 await lab.locator("select").last().selectOption("eligible");
 for(const name of ["Approve simulation","Complete payment","Simulate provider confirmation","Simulate settlement confirmation"]){
 await lab.getByRole("button",{name:new RegExp(name)}).click();await page.waitForTimeout(700);
 }
 await expect(lab.locator(".decisionLog")).toContainText("Bank credit unmatched");
 await lab.screenshot({path:dir+"settled.jpg"});
 await lab.getByText("Reset case").click();
 await expect(lab).toContainText("WAIT");
 await expect(lab.locator(".decisionLog")).not.toContainText("Merchant reviewer");
 expect(errors).toEqual([]);
 console.log("PASS forward, reverse, blocked, approved, capture, settlement, unmatched, reset")
}finally{
 await context.close();
 await page.video().saveAs(dir+"walkthrough.webm");
 await page.video().delete();await browser.close()
}
