import {chromium,expect} from '@playwright/test'
import AxeBuilder from '@axe-core/playwright'
import {readFileSync} from 'node:fs'
const b=await chromium.launch(),ctx=await b.newContext({colorScheme:"dark"}),p=await ctx.newPage(),base='http://localhost:3010',out='build/v10/',before=process.argv.includes('--before')
const cfg=Object.fromEntries(readFileSync('../../.env','utf8').split(/\r?\n/).filter(x=>/^NIRANTAR_E2E_USER(_PASSWORD)?=/.test(x)).map(x=>x.split(/=(.*)/)))
try{
await p.goto(base+'/auth/login')
expect(new URL(p.url()).origin).toBe("http://localhost:18180")
await p.fill('#username',cfg.NIRANTAR_E2E_USER)
await p.fill('#password',cfg.NIRANTAR_E2E_USER_PASSWORD)
await p.click('#kc-login')
await p.waitForURL(base+'/**')
await p.goto(base+'/onboarding?new=1',{waitUntil:"networkidle"})
console.log(new URL(p.url()).pathname,await p.locator('h1,label,input,select').evaluateAll(es=>es.map(e=>[e.tagName,getComputedStyle(e).color,getComputedStyle(e).backgroundColor,getComputedStyle(e).borderColor])))
for(const w of before?[1440]:[390,768,1440,1920]){
 await p.setViewportSize({width:w,height:900})
 for(const [name,url] of Object.entries(before?{before:"/onboarding?new=1"}:{onboarding:'/onboarding?new=1',login:'/login',home:'/welcome',lab:'/welcome/demo',admin:'/platform'})){
 const res=await p.goto((name==='home'||name==='lab'?'http://127.0.0.1:3459':base)+url,{waitUntil:'networkidle'})
 if(name==='admin')expect(res.status()).toBe(404)
 const problems=await new AxeBuilder({page:p}).withRules(['color-contrast','label','button-name']).analyze()
 console.log(name,w,await p.evaluate(()=>document.documentElement.scrollWidth-innerWidth),problems.violations.map(v=>v.nodes.map(n=>n.target.join(' ')).slice(0,6)))
 await p.screenshot({fullPage:true,path:out+name+w+'.jpg',mask:[p.locator('p').filter({hasText:"Work email"})]})
 }
}
}finally{await b.close()}
