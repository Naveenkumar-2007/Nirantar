"""Assemble a fresh export tree and allowlisted public runtime, outside the source checkout."""
from pathlib import Path
from shutil import copy2, copytree
import sys, subprocess, re

here=Path(__file__).resolve().parent
root=here.parents[1]
web=root/'apps/web'
dest=Path(sys.argv[1]).resolve()
app=dest/'export'
public=dest/'bundle'

def put(path,text):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(text,encoding='utf8')

def copy(src,out):
    out.parent.mkdir(parents=True,exist_ok=True)
    copy2(src,out)

if '--finish' in sys.argv:
    copytree(app/'out',public/'site',ignore=lambda d,n:[x for x in n if x.endswith('.map')])
    # Windows export writes nested Flight segments. Next's browser requests dotted paths.
    for page in list((public/'site').rglob('__PAGE__.txt')):
        base=next(d for d in page.parents if d.name.startswith('__next.')).parent
        page.rename(base/'.'.join(page.relative_to(base).parts))
    forbidden=['.env','.pem','.key','.blend','.pdf','.sqlite','.db','.ts','.tsx','.log']
    for p in public.rglob('*'):
        if p.is_file() and (p.suffix in forbidden or p.name.startswith('.env') or p.is_symlink()):
            raise ValueError(p)
    sys.exit(0)

public.mkdir(parents=True,exist_ok=False)
for f in ['Dockerfile','server.py','requirements.txt','README.md']:
    copy(here/f,public/f)
put(public/'revision',subprocess.check_output(['git','rev-parse','HEAD'],cwd=root,text=True).strip())
for f in ['src/nirantar/policy/engine.py','src/nirantar/core/money.py','src/nirantar/core/canonical.py',
          'src/nirantar/core/errors.py','docs/compliance/policies.yaml','docs/compliance/internal-policies.yaml']:
    copy(root/f,public/f)
for f in ['package.json','package-lock.json','tsconfig.json','postcss.config.mjs','src/app/globals.css','src/lib/catalog.ts','src/lib/sample-case.ts']:
    copy(web/f,app/f)
for f in ['desk']+['sector'+str(i) for i in range(6)]:
    copy(web/f'public/welcome/v8/{f}.webp',app/f'public/welcome/v8/{f}.webp')
copytree(web/'public/welcome/v9',app/'public/welcome/v9')
for f in ['stage','services']:
    copy(web/f'public/welcome/{f}.webp',app/f'public/welcome/{f}.webp')
put(app/'next.config.mjs','export default {env:{NEXT_PUBLIC_SHOWCASE:"1"},output:"export",trailingSlash:true,images:{unoptimized:true},devIndicators:false,experimental:{cpus:2}}')
put(app/'src/app/layout.tsx','''import "./globals.css";
export default function Root({children}:{children:React.ReactNode}){
return <html lang="en" style={{"--font-geist-sans":"Arial"} as React.CSSProperties}><body>
<div style={{background:"#153b2d",color:"#fcfaf5",padding:"9px 16px",textAlign:"center",font:"14px/1.4 Arial"}}>Nirantar · Synthetic sandbox · Business accounts and live actions disabled</div>
{children}</body></html>}''')
copytree(web/'src/app/welcome',app/'src/app/welcome')
copy(here/'access.tsx',app/'src/app/welcome/access/page.tsx')
put(app/'src/app/welcome/demo/page.tsx','''"use client";
import {Suspense} from "react";
import {useSearchParams} from "next/navigation";
import {Sandbox} from "@/components/public/sandbox";
function Lab(){const i=Number(useSearchParams().get("scenario"));return <Sandbox key={i} initial={Number.isInteger(i)&&i>=0&&i<8?i:0}/>}
export default function Page(){return <Suspense fallback={<p>Loading the lab…</p>}><Lab/></Suspense>}''')
for name in ['focus','parts','sandbox','home','navigation','examples','code','journey','story','engine']:
    f=f'src/components/public/{name}.tsx'
    copy(web/f,app/f)
copy(web/'src/components/public/machine.ts',app/'src/components/public/machine.ts')
for f in (app/'src').rglob('*.tsx'):
    s=f.read_text(encoding='utf8')
    s=s.replace('href="/login"','href="/welcome/access"')
    s=s.replace('/auth/login?signup=1','/welcome/demo').replace('Sign up','Choose case')
    s=s.replace('href={"/services/" + s.slug}', 'href={"/welcome/demo?scenario="+s.scenario}').replace('Manage in workspace','Explore simulated case')
    s=s.replace('"/reports"', '"/welcome/demo?scenario=7"').replace('Open recovery audit','Review sample evidence').replace('Open the report','View example')
    s=re.sub(r'href="/(?:setup(?:/events)?|connect/mcp)"','href="/welcome/security"',s)
    s=s.replace('Connect payment history','Review prerequisites').replace('Sign in to run a read-only report for your business.', 'Live audits require a private workspace.').replace('Sign in to verify individual connections.', 'Live connections are disabled here.')
    if f.name=="home.tsx": s=s.replace('Choose case','Business access').replace('href="/welcome/demo"','href="/welcome/access"')
    s=s.replace('Request recovery audit','Audit guide').replace('Request a recovery audit','Recovery audit guide')
    put(f,s)

if '--aws-static' in sys.argv:
    # Amplify serves only public content. Keep the simulation entirely in this browser.
    config=app/'next.config.mjs'
    put(config, config.read_text(encoding='utf8').replace('NEXT_PUBLIC_SHOWCASE:"1"', 'NEXT_PUBLIC_SHOWCASE:"0"'))
    put(app/'src/app/page.tsx', 'export {default,metadata} from "./welcome/page";\n')
    access=app/'src/app/welcome/access/page.tsx'
    put(access, access.read_text(encoding='utf8').replace(
        'Business registration and sign-in are unavailable on this public sandbox. A private deployment with verified identity and persistent storage is required. Never enter business credentials here.',
        'Business accounts are available in the private AWS pilot. Use your private workspace link after connecting through Session Manager. This public site never asks for business credentials.'))
    nav=app/'src/components/public/navigation.tsx'
    put(nav, re.sub(r'>\s*Sign in\s*</Link>', '>Pilot access</Link>', nav.read_text(encoding='utf8')))
