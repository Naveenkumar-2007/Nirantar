"""Generate an offline inventory. No credential or database access."""
import ast
import re
from pathlib import Path

root = Path(__file__).resolve().parents[1]
web = root / "apps/web/src/app"
api = root / "src/nirantar/api/app.py"
tree = ast.parse(api.read_text(encoding="utf8"))
screens = {}
for file in web.rglob("page.tsx"):
    route = "/" + "/".join(x for x in file.parent.relative_to(web).parts if not x.startswith("("))
    sources = "\n".join(p.read_text(encoding="utf8") for p in file.parent.glob("*.ts*"))
    screens[route] = set(re.findall(r'["`\'](/(?:v1|platform)/[a-zA-Z0-9_./-]+)', sources))
models = {n.name: ", ".join(ast.unparse(a.target) for a in n.body if isinstance(a, ast.AnnAssign))
          for n in ast.walk(tree) if isinstance(n, ast.ClassDef)}
rows = ["# V9 FastAPI contract index", "",
        "Direct path references in page directories only. Shared clients and dynamic paths require tracing. "
        "A prefix marks a potential match. A declared handler does not establish live readiness. "
        "See the V9 review for browser coverage, data sources, errors and gaps.", "",
        "|Screen candidates|Method and path|Input fields or arguments|Dependencies|Source line|",
        "|---|---|---|---|---|"]
for n in ast.walk(tree):
    if not isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
        continue
    for d in n.decorator_list:
        if not isinstance(d, ast.Call) or not ast.unparse(d.func).startswith("app.") or not d.args:
            continue
        method = ast.unparse(d.func)[4:].upper()
        if method not in ("GET", "POST", "PUT", "PATCH", "DELETE"):
            continue
        path = d.args[0].value
        matches = [s for s, refs in screens.items() if any(
            r == path or (r.endswith("/") and path.startswith(r+"{")) for r in refs)]
        args = []
        dependencies = [ast.unparse(k.value) for k in d.keywords if k.arg == "dependencies"]
        for a, default in zip(n.args.args, [None]*(len(n.args.args)-len(n.args.defaults))+n.args.defaults, strict=True):
            if default and ast.unparse(default).startswith("Depends("):
                dependencies.append(ast.unparse(default)[8:-1])
            else:
                annotation = ast.unparse(a.annotation) if a.annotation else ""
                args.append(ast.unparse(a) + (" ("+models[annotation]+")" if models.get(annotation) else ""))
        fields = [", ".join(sorted(matches)) or "Trace client", method+" "+path,
                  ", ".join(args) or "—", ", ".join(dependencies) or "Inspect handler",
                  f"[{n.name}](../../src/nirantar/api/app.py#L{n.lineno})"]
        rows.append("|"+"|".join(f.replace("|","&#124;") for f in fields)+"|")
(root/"docs/plan/v9-contracts.md").write_text("\n".join(rows)+"\n", encoding="utf8")
print(len(rows)-6, "route declarations")
