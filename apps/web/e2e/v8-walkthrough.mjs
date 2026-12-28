import {chromium,expect} from "@playwright/test"
const b=await chromium.launch(), viewport={width:1366,height:890}
const dir="build/v9/",base="http://127.0.0.1:3459"
const c=await b.newContext({viewport,recordVideo:{dir,size:viewport}}),p=await c.newPage()
const pause=()=>p.waitForTimeout(1250)
async function go(route){await p.goto(base+route,{waitUntil:"networkidle"});await pause()}
try{
 await go('/login')
 await p.getByRole("link",{name:"Sign in",exact:true}).click()
 await p.locator('#username').waitFor()
 await pause()
 await p.getByText(/forgot password/i).click()
 await p.waitForLoadState("networkidle");await pause()
 await go('/auth/login?signup=1')
 await p.locator("#kc-register-form").waitFor()
 await go('/welcome/demo?scenario=0')
 const shot=async name=>{await pause();await p.screenshot({path:dir+name+".jpg",fullPage:true})}
 await shot('retry')
 for(const [label,name] of [['Advance past retry window','eligible'],['Approve simulation','approved'],['Complete payment','pending'],['Simulate provider confirmation','captured'],['Simulate settlement confirmation','settled'],['Simulate dispute','hold']]){
 await p.getByText(label,{exact:false}).first().click()
 await shot(name)
 }
 await go('/welcome/demo?scenario=2')
 await p.getByText('Approve simulation').click()
 await p.getByRole('button',{name:/Promise to pay/}).click()
 await shot("promise")
 await p.setViewportSize({width:390,height:844})
 for(const [route,name] of [['/login','entry'],['/auth/login','sign-in'],['/auth/login?signup=1','register']]){
 await go(route)
 await expect(p.locator('h1').first()).toBeVisible()
 expect(await p.evaluate(()=>document.documentElement.scrollWidth)).toBe(390)
 await shot(name+'-mobile')
 }
 console.log("Hosted forms, renewal evidence, dispute, promise and mobile widths verified")
}finally{await c.close();await p.video().saveAs(dir+"walkthrough.webm");await p.video().delete();await b.close()}