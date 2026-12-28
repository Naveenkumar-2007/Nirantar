import {chromium,expect} from "@playwright/test";
import {writeFile} from "node:fs/promises";
const b=await chromium.launch(),p=await b.newPage({viewport:{width:1440,height:900}});
const base="http://127.0.0.1:3459",links=new Set(),issues=[];
p.on("pageerror",e=>issues.push(e.message));
p.on("console",m=>{if(m.type()==="error")issues.push(m.text())});
try{
await p.goto(base+"/welcome",{waitUntil:"networkidle"});
const collect=async()=>{for(const href of await p.locator("a").evaluateAll(as=>as.map(a=>a.href)))if(href.startsWith(locationBase()))links.add(href)};
function locationBase(){return base+"/"}
await collect();
for(const name of ["Products","Solutions","Developers","Resources"]){
 const button=p.getByRole("button",{name,exact:true});
 await button.click();await collect();await button.press("Escape");
 await expect(button).toHaveAttribute("aria-expanded","false");
}
for(const link of links){
 const uri=new URL(link),res=await p.request.get(link,{maxRedirects:0});
 if(res.status()>=400)issues.push([uri.pathname,res.status()]);
 if(uri.hash&&!(await res.text()).includes('id="'+uri.hash.slice(1)+'"'))issues.push("missing "+link);
}
for(const name of ["login","welcome/demo","welcome/contact","welcome/pricing","welcome/integrations","welcome/docs","welcome/privacy","welcome/terms"]){
 await p.goto(base+"/"+name,{waitUntil:"networkidle"});
 await p.screenshot({path:"build/review/"+name.replace("/","-")+".jpg",fullPage:true});
}
await writeFile("build/review/links.json",JSON.stringify({links:[...links],issues},null,2));
console.log(links.size,"links checked",issues);
expect(issues).toEqual([]);
}finally{await b.close()}
