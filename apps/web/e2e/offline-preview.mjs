// Package only the public components. No server, environment files or API client.
import { build } from "esbuild";
import { readFileSync, writeFileSync, mkdirSync, copyFileSync, existsSync } from "node:fs";
import { basename } from "node:path";

const out = "../../.local/workforce-preview";
mkdirSync(out, { recursive: true });
copyFileSync("public/workforce/renewal.webp",out+"/renewal.webp");
const page = readFileSync(".next/server/app/welcome.html", "utf8");
const sheets = [...page.matchAll(/href="\/_next\/(static\/[^"]+?\.css)"/g)];
if (!sheets.length) throw Error("Build /welcome first");
const css = sheets
  .map(([, path]) => readFileSync(".next/" + path, "utf8"))
  .join("\n")
  .replaceAll("/workforce/", "./")
  .replace(/(?:\/_next\/static\/media\/|\.\.\/media\/)([\w.~-]+\.woff2)/g, (_, name) => {
    const src = ".next/static/media/" + basename(name);
    if (existsSync(src)) copyFileSync(src, out + "/" + name);
    return "./" + name;
  });
writeFileSync(out + "/public.css", css);
const result = await build({
  stdin: {
    resolveDir: process.cwd(),
    loader: "tsx",
    contents: `
 import {createRoot} from "react-dom/client";
 import {Header,Footer} from "./src/components/workforce/shell";
 import Welcome from "./src/app/welcome/page";
 import Overview,{generateStaticParams} from "./src/app/welcome/[section]/page";
 import Simulator from "./src/app/welcome/demo/page";
 async function render(){
  const section=new URLSearchParams(location.search).get("page");
  const content=section==="demo"?<Simulator/>:section==="login"?<main className="wf-inner"><h1>Offline preview</h1><p>Sign in requires the running Nirantar service.</p><a href="?page=demo" className="wf-primary">Try the simulator</a></main>:generateStaticParams().some(p=>p.section===section)?await Overview({params:Promise.resolve({section})}):<Welcome/>;
  createRoot(document.getElementById("root")).render(<div className="wf"><Header/>{content}<Footer/></div>);
  if(location.hash)requestAnimationFrame(()=>requestAnimationFrame(()=>document.getElementById(location.hash.slice(1))?.scrollIntoView()));
 }
 render();
 `,
  },
  bundle: true,
  write: false,
  jsx: "automatic",
  minify: true,
  loader: { ".css": "empty" },
  define: { "process.env.NODE_ENV": '"production"' },
  plugins: [
    {
      name: "local-public-pages",
      setup(b) {
        b.onResolve({ filter: /^next\/(link|navigation)$/ }, (args) => ({
          path: args.path,
          namespace: "preview",
        }));
        b.onLoad({ filter: /.*/, namespace: "preview" }, () => ({
          loader: "tsx",
          resolveDir: process.cwd(),
          contents: `
 export function notFound(){throw Error("Missing preview page")}
 export default function Link({href,prefetch,...props}){
 const [path,hash]=href.split("#");
 const page=path==="/welcome"?"home":path.startsWith("/welcome/")?path.slice(9):"login";
 return <a {...props} href={"?page="+encodeURIComponent(page)+(hash?"#"+hash:"")}/>;
 }`,
        }));
      },
    },
  ],
  metafile: true,
});
if (Object.keys(result.metafile.inputs).some((x) => /src\/(lib\/(api|auth)|app\/\(console\))/.test(x)))
  throw Error("Private module in preview");
writeFileSync(out + "/film.js", result.outputFiles[0].text.replaceAll("/workforce/", "./"));
writeFileSync(
  out + "/index.html",
  `<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta http-equiv="Content-Security-Policy" content="default-src 'self' file:; connect-src 'none'; img-src file: data:; style-src file: 'unsafe-inline'; font-src file: data:"><title>Nirantar · Offline demo</title><link rel="stylesheet" href="public.css"><style>body{--font-geist-sans:Arial}</style></head><body><div id="root"></div><script src="film.js"></script></body></html>`,
);
console.log("Offline public preview created");
