"""Self-contained, printable evidence report. No script, remote assets or clickable input URLs."""
from html import escape

CSS = """
:root{--ink:#163e36;--light:#fcfbf5;--muted:#50605c;--line:#c8d2c8;--good:#c9ed8c;--warn:#8b361c}
*{box-sizing:border-box}
body{color:var(--ink);background:var(--light);margin:0;font:16px/1.52 system-ui,sans-serif}
main{width:min(1120px,91%);margin:28px auto 64px}header,footer,.row{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap}
header{border-bottom:1px solid var(--ink);padding-bottom:16px;font-weight:750;font-size:20px}
.tag,small,th{font:600 12px/1.45 ui-monospace,Consolas,monospace;letter-spacing:.06em;text-transform:uppercase}
.tag{display:inline-block;border:1px solid;padding:5px 9px;border-radius:28px}
.hero{margin:34px 0;background:var(--ink);color:var(--light);padding:clamp(20px,4vw,48px);border-radius:18px}
.hero small{color:var(--good)}
h1,h2,h3,p{margin:0}h1,h2{font-family:Georgia,serif;font-weight:400;letter-spacing:-.035em;line-height:1.13}
h1{font-size:clamp(32px,5.1vw,64px);margin:14px 0}h2{font-size:clamp(27px,3.8vw,42px);margin:34px 0 14px}
h3{font-size:18px;line-height:1.35}.hero p{color:#e0eee2;max-width:62ch}
.stats{display:grid;grid-template-columns:repeat(4,1fr);gap:20px;margin-top:34px}
.stats div{border-top:1px solid #6e9784;padding-top:9px}.stats b{display:block;font-size:clamp(32px,4vw,49px);font-variant-numeric:tabular-nums;font-weight:500}
.stats span{color:var(--good);font-size:15px}
p,.muted,footer{color:var(--muted)}p{max-width:76ch}
details{border-bottom:1px solid var(--line)}
summary{cursor:pointer;font-weight:650;min-height:48px;padding:15px 2px}
summary:focus-visible{outline:3px solid #40706b;outline-offset:3px}
code,td,summary,h1,h3{overflow-wrap:anywhere}code{font:15px/1.4 ui-monospace,Consolas,monospace}
section{margin:24px 0}.group{padding:17px 0;border-top:1px solid var(--line);display:grid;gap:16px;grid-template-columns:120px 1fr 1.25fr;align-items:start}
.group p{font-size:15px;margin-top:5px}.group small{justify-self:start;padding:6px 10px;border-radius:6px;background:#e0e7e3}
.blocker small{color:var(--warn);background:#ffe3d3}.review small{background:#f7e8b8;color:#68410b}
.group>div,.group>p{min-width:0}.group>p{color:var(--ink)}
.diff{padding:20px;background:#ebf3dd;border-radius:14px}.diff h3{margin-bottom:7px}
ul{padding-left:20px;margin-top:0}li{margin:6px 0}
table{width:100%;border-collapse:collapse;text-align:left}td,th{border-bottom:1px solid var(--line);padding:11px 6px;vertical-align:top}
footer{margin-top:36px;padding-top:16px;border-top:1px solid;font-size:14px}
@media(max-width:680px){.stats{grid-template-columns:1fr 1fr;gap:15px}.group{grid-template-columns:1fr;gap:8px}.group p{margin:0}
td,th{padding:10px 3px;font-size:13px}td code{font-size:13px}.row{align-items:start;flex-direction:column}main{margin-top:16px}}
@media print{main{width:100%;margin:0}.hero,.hero p,.hero small,.stats span{background:white;color:#18322a}.hero{padding:10px;margin:10px 0}
.group, tr,.hero{break-inside:avoid}h2,summary{break-after:avoid}summary{list-style:none}details::details-content{display:block;content-visibility:visible}}
"""


def e(text):
    return escape(str(text), quote=True)


def render(report):
    pages = report["pages"]
    counts = report["counts"]
    total = len(pages)
    metrics = [(total, "Pages sampled"), (counts["blocker"], "Blockers"),
               (counts["review"], "Review items"), (counts["unknown"], "Evidence gaps")]
    stats = "".join(f'<div><b>{v}</b><span>{k}</span></div>' for v, k in metrics)
    parts = [f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex,nofollow">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>IndexWeft · {e(report['origin'])}</title><style>{CSS}</style></head>
<body><main><header><span>IndexWeft</span><small>Technical SEO &nbsp; / &nbsp; 01</small></header>
<div class="hero"><small>Search visibility review</small><h1>{e(report['origin'])}</h1>
<p>Check the intended routes before release. Observed signals alone cannot establish search inclusion or ranking.</p>
<div class="stats">{stats}</div></div>"""]
    if "comparison" in report:
        d = report["comparison"]
        parts.append('<section class="diff"><h3>Since the previous sample</h3>')
        for key in ("introduced", "persisting", "cleared", "unverified", "missing_pages", "added_pages",
                    "scope_changes", "reduced_evidence"):
            values = d[key]
            if values:
                items = "".join("<li><code>" + e(v if isinstance(v, str) else " · ".join(v)) +
                                "</code></li>" for v in values)
                parts.append(f'<details open><summary>{len(values)} {key.replace("_"," ")}</summary><ul>{items}</ul></details>')
        parts.append('<p>Cleared means the finding was absent in comparable evidence. Confirm live behavior separately.</p></section>')
    parts.append('<section><h2>What to check next</h2>')
    if not report["findings"]:
        parts.append("<p>No conflicts found by the sampled checks. Inspect the remaining evidence before sign-off.</p>")
    for f in report["findings"]:
        parts.append(f"""<article class="group {e(f['severity'])}"><small>{e(f['severity'])}</small>
<div><code>{e(f['path'])}</code><h3>{e(f['code'].replace('_',' ').capitalize())}</h3>
<p>{e(f['evidence'])}</p></div><p>{e(f['action'])}</p></article>""")
    parts.append("""</section><section><h2>Evidence by route</h2><table aria-label="Route observations">
<thead><tr><th>Path</th><th>Intent</th><th>HTTP</th><th>Links in</th></tr></thead><tbody>""")
    for path, info in pages.items():
        parts.append(f"""<tr><td><code>{e(path)}</code></td><td>{e(info['intent'])}</td>
<td>{e(info['status'] or '—')}</td><td>{info['inbound']}</td></tr>""")
    parts.append("""</tbody></table><details open><summary>Observation coverage</summary><ul>""")
    for field in ("status", "html", "rendered", "x_robots", "robots", "sitemap", "google_canonical"):
        n = sum(field in info["observed"] for info in pages.values())
        parts.append(f'<li>{e(field.replace("_"," ").capitalize())} · {n} of {total}</li>')
    parts.append("""</ul></details><p>Links in counts distinct sampled sources. A dash or missing observation means unknown.
A redirect or an excluded route may not need a rendered document.</p></section>
<footer><span>IndexWeft &nbsp; / &nbsp; Local report</span><span>Review paths before sharing</span></footer></main></body></html>""")
    return "".join(parts)
