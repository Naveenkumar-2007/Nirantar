/** Explicitly creates a fictional test account and tenant on the forwarded private pilot. */
import { chromium, expect } from "@playwright/test";
import { randomBytes } from "node:crypto";
import { mkdir } from "node:fs/promises";

const host = "http://localhost:13010", auth = "http://localhost:18081";
const out = "build/aws-pilot";
await mkdir(out, { recursive: true });
const browser = await chromium.launch();
const ctx = await browser.newContext({ viewport: { width: 1440, height: 940 } });
await ctx.route("**/*", r => [host, auth].includes(new URL(r.request().url()).origin) ? r.continue() : r.abort());
const p = await ctx.newPage();
p.on("framenavigated", f => { if (f === p.mainFrame()) console.log("Page",new URL(f.url()).pathname); });
p.setDefaultTimeout(30000);
p.on("pageerror", e => console.log("Browser exception", e.name));
const snap = async name => {
  await p.waitForLoadState("networkidle");
  await p.screenshot({ path: out + "/" + name + ".jpg", maskColor:"#dde9da", mask: [p.locator("input[type=password]"),p.locator('[data-sidebar="footer"]'),p.locator("p").filter({hasText:"@"})] });
  console.log(name, new URL(p.url()).pathname);
};
try {
  await p.goto(host + "/welcome");
  await expect(p.locator("h1").first()).toContainText("Find revenue");
  await snap("welcome");
  await p.goto(host + "/login");
  await expect(p.getByText(/AWS private pilot/)).toBeVisible();
  await snap("login");
  await p.getByText("Create an account", {exact:true}).click();
  await p.locator("#kc-register-form").waitFor();
  expect(new URL(p.url()).origin).toBe(auth);
  await snap("registration");
  const email = "pilot-" + randomBytes(8).toString("hex") + "@example.invalid";
  const password = randomBytes(24).toString("base64") + "1aB!";
  for (const [k,v] of Object.entries({email,password,"password-confirm":password,firstName:"Pilot",lastName:"Review"}))
    await p.fill("[name="+k+"]",v);
  await p.click("#kc-register-form input[type=submit]");
  await p.waitForURL(host + "/onboarding");
  await snap("new-business");
  await expect(p.getByText("Copperleaf Software", {exact:true})).toHaveCount(0);
  const business = "Pilot Software " + randomBytes(3).toString("hex");
  await p.fill("[name=name]", business);
  await p.selectOption("[name=segment]", "saas");
  await p.fill("[name=website]", "https://riverstone.example");
  await p.fill("[name=monthly_transactions]", "510");
  await p.selectOption("[name=use_case]", "renewals");
  await p.getByText("Create business",{exact:true}).click();
  await p.waitForURL("**/services?start=1");
  await snap("services");
  await p.goto(host + "/");
  await expect(p.getByText(/Connect your payment stack to start/)).toBeVisible();
  await snap("workspace");
  const res = await p.goto(host + "/platform");
  expect(res.status()).toBe(404);
  await snap("admin-denied");
  await p.goto(host + "/");
  await p.evaluate(() => {
    const form = document.createElement("form");
    form.method = "post";
    form.action = "/auth/logout";
    document.body.append(form);
    form.submit();
  });
  await Promise.race([p.waitForURL(host+"/login"),p.locator("#kc-logout").waitFor()]);
  if(await p.locator("#kc-logout").isVisible()) await p.locator("#kc-logout").click();
  await p.waitForURL(host+"/login");
  await p.goto(host + "/auth/login");
  await p.locator("#username").waitFor();
  await snap("sign-in");
  await p.fill("#username",email);
  await p.fill("#password",password);
  await p.click("#kc-login");
  await p.waitForURL(host+"/**");
  await p.goto(host+"/setup");
  await expect(p.locator("main")).toContainText("riverstone.example");
  await expect(p.locator("main")).not.toContainText("copperleaf.example");
  await snap("saved-setup");
  const paths = ["/","/recovery","/services","/customers","/conversations","/debits","/receivables","/settlements","/reports","/automations","/approvals","/audit","/compliance","/setup","/settings/team","/settings","/assistant"];
  for (const path of paths) {
    const response = await ctx.request.get(host+path,{maxRedirects:0});
    const html = await response.text();
    console.log("Merchant",path,response.status());
    expect(response.status()).toBe(200);
    expect(html).toContain(business);
    expect(html).not.toContain("Copperleaf Software");
    expect(html).not.toContain("NEXT_REDIRECT");
  }
} catch (e) {
  console.error("Pilot failed",e.name,new URL(p.url()).pathname,await p.locator("h1").allTextContents());
  process.exitCode = 1;
} finally { await browser.close(); }
