#!/usr/bin/env python3
"""Construit stories.json, la page de l'artifact et le fichier autonome hors ligne."""
import json, re, unicodedata, html, pathlib, sys

ROOT = pathlib.Path(__file__).parent
SRC = ROOT / "src"
OUT = ROOT / "dist"
OUT.mkdir(exist_ok=True)

def slug(s):
    s = unicodedata.normalize("NFD", s.lower())
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return s[:60].rstrip("-")

cats, stories, ids = [], [], set()
for f in sorted(SRC.glob("*.txt")):
    lines = f.read_text(encoding="utf-8").splitlines()
    name = lines[0].lstrip("# ").strip()
    cid = slug(re.sub(r"^\d+-", "", f.stem))
    cats.append({"id": cid, "name": name})
    cur = None
    para = []
    def flush():
        if para and cur is not None:
            cur["body"].append(" ".join(para).strip())
        para.clear()
    for ln in lines[1:]:
        if ln.startswith("@ "):
            flush()
            t = ln[2:].strip()
            i = slug(t)
            if i in ids:
                sys.exit(f"id en double : {i}")
            ids.add(i)
            cur = {"id": i, "cat": cid, "title": t, "hook": "", "body": [], "tell": []}
            stories.append(cur)
        elif cur is None:
            continue
        elif ln.startswith("> "):
            cur["hook"] = ln[2:].strip()
        elif ln.startswith("! "):
            flush(); cur["tell"].append(ln[2:].strip())
        elif not ln.strip():
            flush()
        else:
            para.append(ln.strip())
    flush()

for s in stories:
    s["words"] = len(" ".join(s["body"]).split())
data = {"categories": cats, "stories": stories}
(OUT / "stories.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")

tpl = (ROOT / "template.html").read_text(encoding="utf-8")
# 1) page de l'artifact : les données sont chargées depuis stories.json
(OUT / "index.html").write_text(tpl.replace("<!--DATA-->", "").replace("<!--STATIC-->", ""), encoding="utf-8")

# 2) fichier autonome : données intégrées + version lisible même sans JavaScript
e = html.escape
static = ['<div id="static"><h2>Sommaire</h2>']
for c in cats:
    static.append(f'<h2 id="cat-{c["id"]}">{e(c["name"])}</h2>')
    for s in [s for s in stories if s["cat"] == c["id"]]:
        tell = "".join(f"<li>{e(t)}</li>" for t in s["tell"])
        static.append(f'<details><summary>{e(s["title"])}</summary><p><em>{e(s["hook"])}</em></p>'
                      + "".join(f"<p>{e(p)}</p>" for p in s["body"])
                      + f'<div class="tell"><h4>Pour le raconter</h4><ul>{tell}</ul></div></details>')
static.append("</div>")
js = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
solo = tpl.replace("<!--STATIC-->", "\n".join(static)).replace("<!--DATA-->", f"<script>window.__DATA={js};</script>")
(OUT / "histoires-du-japon.html").write_text(solo, encoding="utf-8")

# 3) appli installable (PWA) pour GitHub Pages
import hashlib
P = ROOT / "pwa"; P.mkdir(exist_ok=True)
head = ('<link rel="manifest" href="manifest.webmanifest">\n<link rel="apple-touch-icon" href="icon-180.png">\n'
        '<meta name="apple-mobile-web-app-capable" content="yes">\n<meta name="mobile-web-app-capable" content="yes">\n'
        '<meta name="apple-mobile-web-app-title" content="Japon">\n<meta name="apple-mobile-web-app-status-bar-style" content="default">')
ver = hashlib.sha1(solo.encode()).hexdigest()[:10]
reg = ("<script>window.__VER='%s';</script>\n<script>{"
 "if('serviceWorker' in navigator)addEventListener('load',()=>navigator.serviceWorker.register('sw.js').catch(()=>{}));"
 "let busy=false;const chk=()=>{if(busy||!navigator.onLine)return;busy=true;"
 "fetch('version.json?t='+Date.now(),{cache:'no-store'}).then(r=>r.json()).then(v=>{"
 "if(v.v&&v.v!==window.__VER){const n=document.createElement('div');n.textContent='Nouvelles histoires : mise \u00e0 jour\u2026';"
 "n.style.cssText='position:fixed;left:50%%;bottom:20px;transform:translateX(-50%%);background:#c8341f;color:#fff;padding:12px 18px;border-radius:12px;z-index:99;font:600 15px system-ui';"
 "document.body.appendChild(n);"
 "(navigator.serviceWorker&&navigator.serviceWorker.getRegistration?navigator.serviceWorker.getRegistration():Promise.resolve()).then(g=>g&&g.update()).catch(()=>{}).then(()=>setTimeout(()=>location.reload(),800))}"
 "}).catch(()=>{}).finally(()=>{busy=false})};"
 "addEventListener('load',chk);document.addEventListener('visibilitychange',()=>{if(document.visibilityState==='visible')chk()});"
 "addEventListener('online',chk);setInterval(chk,30*60*1000);"
 "}</script>\n</body>") % ver
pw = solo.replace("<!--PWA-->", head).replace("</body>", reg)
(P / "index.html").write_text(pw, encoding="utf-8")
(P / "version.json").write_text(json.dumps({"v": ver, "n": len(stories)}), encoding="utf-8")
(P / "manifest.webmanifest").write_text(json.dumps({"name":"Histoires du Japon","short_name":"Japon","lang":"fr","start_url":"./","scope":"./","display":"standalone","background_color":"#ffffff","theme_color":"#c8341f","icons":[{"src":"icon-192.png","sizes":"192x192","type":"image/png"},{"src":"icon-512.png","sizes":"512x512","type":"image/png","purpose":"any maskable"}]}, ensure_ascii=False), encoding="utf-8")
(P / "sw.js").write_text("""const V='jp-%s';
const FILES=['./','index.html','manifest.webmanifest','icon-180.png','icon-192.png','icon-512.png'];
self.addEventListener('install',e=>{e.waitUntil(caches.open(V).then(c=>c.addAll(FILES)).then(()=>self.skipWaiting()))});
self.addEventListener('activate',e=>{e.waitUntil(caches.keys().then(k=>Promise.all(k.filter(x=>x!==V).map(x=>caches.delete(x)))).then(()=>self.clients.claim()))});
self.addEventListener('fetch',e=>{const r=e.request;if(r.method!=='GET')return;
 if(r.url.includes('version.json')||r.url.includes('supabase.co'))return;
 if(r.mode==='navigate'){e.respondWith(fetch(r.url,{cache:'no-cache'}).then(res=>{const c=res.clone();caches.open(V).then(x=>x.put('index.html',c));return res}).catch(()=>caches.match('index.html')));return}
 e.respondWith(caches.match(r).then(m=>m||fetch(r).then(res=>{if(res.ok||res.type==='opaque'){const c=res.clone();caches.open(V).then(x=>x.put(r,c))}return res})))});
""" % ver, encoding="utf-8")
(P / ".nojekyll").write_text("")

print(len(cats), "catégories,", len(stories), "histoires,", sum(s["words"] for s in stories), "mots")
for c in cats:
    print(" ", c["name"], sum(1 for s in stories if s["cat"] == c["id"]))
