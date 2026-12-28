import {readFileSync, writeFileSync,existsSync} from 'node:fs'
process.chdir("build/v9")
const {report,errors}=JSON.parse(readFileSync('../review/merchant.json','utf8'))
if(errors.length||report.some(r=>r.overflow||r.invalid))throw Error("Merchant review failed")
function card(path,caption){
 if(!existsSync(path)) throw Error(path)
 return '<a href="'+encodeURI(path)+'"><img alt="" loading="lazy" src="'+encodeURI(path)+'">'+caption.replaceAll('&','&amp;').replaceAll('<','&lt;')+'</a>'
}
function group(title,files,mobile=false){return '<h2>'+title+'</h2><section class="'+(mobile?'phone':'')+'">'+files.map(f=>card(f+'.jpg',f.replaceAll('-',' '))).join('')+'</section>'}
const scenes=["hero","services","approval","sector0","sector1","sector2","sector3","sector4","voice","evidence","blocked","wait"]
const clips=["gate","scroll","tour-1440","tour-390","walkthrough","merchant"]
for(const name of clips)if(!existsSync(name+'.mp4'))throw Error(name)
writeFileSync("index.html",`<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>Nirantar · V9 review</title>
<style>body{margin:0;background:#f7f4ed;color:#16251c;font:16px/1.5 system-ui}main,header{padding:3vw 5vw}header{background:#15271b;color:#fff6dc}h1,h2{font:normal clamp(36px,4vw,64px)/1.08 Georgia;margin:.6em 0}h2{font-size:33px;margin-top:1.3em}a{color:inherit;text-decoration-color:#b49061;text-underline-offset:4px}nav{display:flex;flex-wrap:wrap;gap:20px;margin:20px 0}section{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(310px,100%),1fr));gap:26px}img{width:100%;display:block;aspect-ratio:1.6;object-fit:contain;background:#101c14;margin-bottom:9px}p{max-width:85ch}.phone{grid-template-columns:repeat(auto-fit,minmax(165px,1fr))}.phone img{aspect-ratio:390/844}video{width:min(100%,900px);background:#111;display:block;margin:auto}</style>
<header>nirantar.　 /　 V9 local review<h1>Revenue in Focus</h1>
<p>Recorded in Chromium. Public examples use fictional data. The unseeded merchant test ran separately from the Chai Club demo. Platform access was denied to both merchants.</p>
<nav><a href="http://127.0.0.1:3459/welcome">Landing page</a><a href="http://127.0.0.1:3459/welcome/demo">Recovery lab</a><a href="http://localhost:3010">Merchant demo</a><a href="merchant-v9.blend">Blender source</a></nav></header>
<main><video src="scroll.mp4" poster="hero.jpg" playsinline controls preload="metadata"></video><nav>
${clips.map((n,i)=>'<a href="'+n+'.mp4">'+["8s character test","Scroll both ways","Industry explorer","Mobile explorer","Keycloak and recovery lab","Merchant and access denial"][i]+'</a>').join("")}</nav>
<p>The hero and sector views use original photographic plates with HTML and animated state changes. The office uses rendered geometry. The character is a procedural substitute and still needs facial, cloth and fur work.</p>
${group("Before and after",["../v8/hero-1440","hero-1440","../v8/services-1440","services-1440","../v8/shot-41","shot-50"])}
${group("Recovery journey",[0,6,12,18,22,25,30,36,41,50,56,63,70,75,82,87,93,97,100].map(n=>"shot-"+n))}
${group("Industry and controls",scenes.map(n=>n+"-1440"))}
${group("Mobile",[...scenes.map(n=>n+"-390"),"entry-mobile","sign-in-mobile","register-mobile"],true)}
${group("Hosted identity and tenant boundaries",["register","reset","new-business","new-services","empty","empty-setup","connected","sandbox-setup","denied"])}
${group("Simulated outcomes",["retry","eligible","approved","pending","captured","settled","case-3","case-5","case-6","case-7","full refund","dispute","promise"])}
<h2>Route evidence</h2><section>${report.map(r=>card("../review/"+r.name+".jpg",r.name+" · "+r.route)).join('')}</section>

${group("Mobile story",[0,2,3,6,8].map(i=>"chapter-390-"+i),true)}
${group("Public pages",JSON.parse(readFileSync("pages.json","utf8")).map(x=>x.name))}
<h2>Verification</h2>
<p>211 selected Python tests passed, one skipped and one excluded. Nine Node tests passed. See the run logs for the scope of each browser check. No live financial operations or outbound communication.</p>
<nav>${["backend","node","build","focus-session","focus-cases","public-links","v9-session","empty","v8-walkthrough","v8-tour","film","revenue-journey","recovery-surface","v8-merchant","v9-public","lint","typecheck"].map(n=>'<a href="'+n+'.log">'+n+'</a>').join('')}</nav></main></html>`)
