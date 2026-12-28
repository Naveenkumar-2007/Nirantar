import { chromium,expect } from "@playwright/test";
import {mkdir} from "node:fs/promises";
const base=process.argv[2], rev=process.argv[3];
if(!["http://127.0.0.1:17862","https://naveen-2007-atmosiq-weather.hf.space"].includes(base))throw Error("Unexpected Space");
const out="build/release/"+(base.startsWith("https")?"hosted":"local");
await mkdir(out,{recursive:true});
const browser=await chromium.launch();
try{
for(const width of [1440,390]){
 const ctx=await browser.newContext({viewport:{width,height:900},reducedMotion:width===390?"reduce":"no-preference"});
 const p=await ctx.newPage(),errors=[];
 p.on("pageerror",e=>errors.push(e.message));
 p.on("console",m=>{if(m.type()==="error")errors.push(m.text().slice(0,160))});
 p.on("request",r=>{if(/^https?:/.test(r.url())&&new URL(r.url()).origin!==base)errors.push("unexpected origin")});
 const get=async path=>await ctx.request.get(base+path);
 const health=await (await get("/ready")).json();
 expect(health).toMatchObject({revision:rev,demo:true,merchant:false,admin:false,outbound:false});
 for(const path of ["/login","/platform","/v1/customers","/auth/login","/openapi.json"])expect((await get(path)).status()).toBe(404);
 await p.goto(base+"/",{waitUntil:"networkidle",timeout:90000});
 await expect(p.locator("h1").first()).toContainText("Find revenue");
 expect(await p.evaluate(()=>document.documentElement.scrollWidth)).toBe(width);
 await expect(p.locator(".services a")).toHaveCount(8);
 await p.screenshot({path:out+"/home-"+width+".jpg",fullPage:true});
 await p.locator(".storyJump").click();
 const story=p.locator("#journey");
 await story.scrollIntoViewIfNeeded();
 await expect(story.locator("img")).toBeVisible();
 await story.screenshot({path:out+"/story-"+width+".jpg"});
 await story.getByRole("button",{name:"Decline"}).click();
 await story.getByRole("button",{name:"Review"}).click();
 await story.getByRole("checkbox").check();
 await expect(story).toContainText("No reminder permitted");
 await expect(story.getByText("Follow approved example")).toHaveCount(0);
 await story.getByRole("checkbox").uncheck();
 await story.getByText("Follow approved example").click();
 await expect(story).toContainText("Bank match pending");
 await p.locator(".signin").click();
 await expect(p.getByRole("heading",{name:"Business sign-in"})).toBeVisible({timeout:20000});
 await p.screenshot({path:out+"/access-"+width+".jpg",fullPage:true});
 await p.getByText("Open demo workspace",{exact:false}).click();
 await expect(p.locator(".demoCases button")).toHaveCount(8,{timeout:20000});
 await p.goto(base+"/",{waitUntil:"networkidle"});
 await p.locator("#lab").scrollIntoViewIfNeeded();
 await p.mouse.wheel(0,-500);
 if(width===390){await p.getByLabel("Navigation",{exact:true}).click();await expect(p.getByText("Products",{exact:true}).first()).toBeVisible()}
 if(width===1440){
 for(const url of await p.locator(".services a").evaluateAll(els=>els.map(e=>e.href))){
 const r=await ctx.request.get(url);expect(r.status()).toBe(200)
 }}
 for(const [i,reason] of ["NATIVE_RETRY","REVIEW","REVIEW","MANDATE_EXPIRED","UNKNOWN","INCIDENT","CANCELLED","CAPTURED"].entries()){
 await p.goto(base+"/welcome/demo/?scenario="+i,{waitUntil:"domcontentloaded"});
 const lab=p.locator("#lab"), panel=lab.locator(".panel");
 await expect(panel).toContainText("Server policy · "+reason,{timeout:20000});
 if(i===2)await expect(lab).toContainText("₹30,000");
 if(i===0){
 await expect(lab.getByText("Approve simulation")).toHaveCount(0);
 await p.getByText("Advance past retry window").click();
 for(const [value,code] of [["opted-out","OPTED-OUT"],["duplicate","DUPLICATE"],["eligible","REVIEW"]]){
 await p.getByLabel("Customer and payment checks").selectOption(value);
 await expect(panel).toContainText("Server policy · "+code);
 if(value!=="eligible")await expect(lab.getByText("Approve simulation")).toHaveCount(0);
 }
 for(const name of ["Approve simulation","Complete payment","Simulate provider confirmation","Simulate settlement confirmation"])await lab.getByRole("button",{name:new RegExp(name)}).click();
 await expect(panel).toContainText("Bank credit not yet matched");
 await expect(lab.locator(".decisionLog")).toContainText("Provider settlement confirmed");
 await p.screenshot({path:out+"/capture-"+width+".jpg",fullPage:true});
 await p.reload();await expect(panel).toContainText("Server policy · NATIVE_RETRY");
 }
 console.log(width,i,reason)
 }
 console.log(errors.slice(0,5));expect(errors).toEqual([]);await ctx.close()
}
}finally{await browser.close()}
