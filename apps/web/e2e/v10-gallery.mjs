import fs from "node:fs"
process.chdir("build/v10")
const {report}=JSON.parse(fs.readFileSync("routes/merchant.json"))
const cards=(pairs)=>pairs.map(([path,label])=>{
 if(!fs.existsSync(path+".jpg"))throw Error(path)
 return '<a href="'+path+'.jpg"><img loading="lazy" alt="" src="'+path+'.jpg">'+label+'</a>'
}).join("")
const sections=[["Setup and access",["before1440","onboarding1440","onboarding390","login1440","sign-in","register","reset","connected","denied"]],["Recovery Lab",["blocked","settled","lab390","lab1440"]],["Landing page",["home390","home768","home1440","home1920"]]]
fs.writeFileSync("index.html",`<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Nirantar V10 review</title><style>body{margin:5%;background:#f7f4ed;color:#17231c;font:16px/1.6 system-ui}h1,h2{font:normal 38px Georgia}section{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(300px,100%),1fr));gap:20px}a{color:#153b2d}img{width:100%;height:210px;object-fit:contain;display:block;background:white}video{width:min(100%,1000px)}</style><h1>nirantar. &nbsp; Local review</h1><p>Fictional data. Identity details are masked. The narrative walkthrough replaces the rejected film. Images open at full size.</p><video src="walkthrough.mp4" controls preload="metadata"></video>
${sections.map(([title,files])=>"<h2>"+title+"</h2><section>"+cards(files.map(f=>[f,f]))+"</section>").join("")}
${[390,768,1440,1920].map(w=>"<h2>"+w+" px</h2><section>"+cards(report.filter(r=>r.width===w).map(r=>["routes/"+r.name+"-"+w,r.route]))+"</section>").join("")}</html>`)
