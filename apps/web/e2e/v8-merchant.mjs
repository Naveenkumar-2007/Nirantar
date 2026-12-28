import {chromium,expect} from '@playwright/test'
import {readFile} from 'node:fs/promises'
const dir='build/v9/',host='http://localhost:3010',b=await chromium.launch()
try{
 const p=await b.newPage()
 expect((await (await p.request.get("http://127.0.0.1:18086/version")).json()).demo).toBe(true)
 const cfg=Object.fromEntries((await readFile("../../.env","utf8")).split(/\r?\n/).filter(s=>/^NIRANTAR_E2E_USER(_PASSWORD)?=/.test(s)).map(l=>l.split(/=(.*)/)))
 await p.goto(host+'/auth/login')
 expect(new URL(p.url()).origin).toBe('http://localhost:18180')
 await p.fill('#username',cfg.NIRANTAR_E2E_USER)
 await p.fill('#password',cfg.NIRANTAR_E2E_USER_PASSWORD)
 await p.click('#kc-login')
 await p.waitForURL(host+'/**')
 await expect(p.getByText(/Demo · synthetic data/)).toBeVisible({timeout:20000})
 const viewport={width:1366,height:910}
 const c=await b.newContext({viewport,recordVideo:{dir,size:viewport},storageState:await p.context().storageState()})
 await c.addInitScript(()=>{new MutationObserver(()=>{for(const el of document.querySelectorAll('[data-sidebar="footer"]'))el.style.visibility="hidden"}).observe(document,{childList:true,subtree:true})})
 const page=await c.newPage()
 try{
  for(const route of ['','services','recovery','approvals','receivables','settlements','audit','setup','platform']){
   const res=await page.goto(host+'/'+route,{waitUntil:'networkidle'})
   expect(res.status()).toBe(route==='platform'?404:200)
   console.log(route,res.status())
   await page.waitForTimeout(1100)
   if(route==="recovery"){
    await page.getByRole("button",{name:"Select stalled"}).click()
    await page.getByRole("button",{name:"Preview batch"}).click()
    await expect(page.getByRole("dialog")).toBeVisible()
    await page.waitForTimeout(1600);await page.keyboard.press("Escape")
   }
   if(route==="receivables"||route==="settlements"){await page.mouse.wheel(0,460);await page.waitForTimeout(900)}
  }
 }finally{await c.close();await page.video().saveAs(dir+'merchant.webm');await page.video().delete()}
}finally{await b.close()}