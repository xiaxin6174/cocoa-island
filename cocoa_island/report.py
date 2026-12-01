"""One self-contained HTML report. No JavaScript, no external files."""

import html
import re

from .analysis import REWRITES
from .textutil import carries, mean, tracer_status

CSS = """
.viz-root{color-scheme:light;--surface-1:#fffdf8;--surface-2:#f5efe4;--text-primary:#2b1d14;--text-secondary:#6f5a49;
 --grid:#e8dfd0;--axis:#c2b29c;--series-1:#257de0;--series-2:#f47230;--series-3:#00b894;--hl-true:#dbeafb;--hl-alt:#fde3d4;--hl-bot:#efe2ff}
@media (prefers-color-scheme:dark){:root:where(:not([data-theme="light"])) .viz-root{color-scheme:dark;--surface-1:#1b1612;
 --surface-2:#26201a;--text-primary:#f2ebe2;--text-secondary:#a8998a;--grid:#3a3129;--axis:#5c5045;
 --series-1:#338ced;--series-2:#e76624;--series-3:#00a888;--hl-true:#173452;--hl-alt:#4a2716;--hl-bot:#35274d}}
:root[data-theme="dark"] .viz-root{color-scheme:dark;--surface-1:#1b1612;--surface-2:#26201a;--text-primary:#f2ebe2;
 --text-secondary:#a8998a;--grid:#3a3129;--axis:#5c5045;--series-1:#338ced;--series-2:#e76624;--series-3:#00a888;
 --hl-true:#173452;--hl-alt:#4a2716;--hl-bot:#35274d}
body{margin:0;background:var(--surface-1)}
.viz-root{background:var(--surface-1);color:var(--text-primary);font:15px/1.55 -apple-system,"Segoe UI",Inter,
 "Helvetica Neue",Arial,sans-serif;padding:36px 24px 72px;max-width:1080px;margin:0 auto}
h1{font:700 34px/1.2 Georgia,serif;margin:0}h2{font:700 21px/1.3 Georgia,serif;margin:48px 0 6px}
h3{font-size:16px;margin:26px 0 6px}
.muted{color:var(--text-secondary)}.small{font-size:13px}.lead{font-size:17px;margin:6px 0 4px}
.banner{background:var(--hl-alt);padding:10px 14px;border-radius:8px;margin:18px 0}
.toc{font-size:13px;color:var(--text-secondary);margin:14px 0 0}.toc a{color:inherit}
table{border-collapse:collapse;width:100%;margin:10px 0 4px;font-size:14px}
th,td{border-bottom:1px solid var(--grid);padding:7px 8px;text-align:left;vertical-align:top}
th{color:var(--text-secondary);font-weight:600}
td.num{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
.range{color:var(--text-secondary);font-size:12px;margin-left:4px}
tr.group td{font-weight:700;padding-top:18px;border-bottom:none}
.charts{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:16px}
.chart{background:var(--surface-2);border-radius:10px;padding:12px 12px 6px}
.legend{display:flex;gap:18px;flex-wrap:wrap;font-size:13px;color:var(--text-secondary);margin:6px 0 10px}
.sw{display:inline-block;width:14px;height:3px;border-radius:2px;margin-right:6px;vertical-align:middle}
mark.t-true{background:var(--hl-true);color:inherit;border-radius:3px;padding:0 2px}
mark.t-alt{background:none;color:inherit;border-bottom:2px dashed var(--series-2)}
mark.t-other{background:var(--hl-alt);color:inherit;border-radius:3px;padding:0 2px}
mark.t-bot{background:var(--hl-bot);color:inherit;border-radius:3px;padding:0 2px}
.post{padding:5px 6px;border-bottom:1px solid var(--grid);font-size:14px}.post.ai{background:var(--surface-2)}
.tag{display:inline-block;font-size:12px;padding:0 6px;border-radius:9px;background:var(--surface-2);margin:1px 2px;color:var(--text-secondary)}
code{white-space:nowrap}details{margin:10px 0}summary{cursor:pointer;color:var(--text-secondary)}
.nowrap{white-space:nowrap}
table.glance td:first-child{width:30%}
"""

FORMATS = {"int": lambda v: f"{v:.0f}", "dec": lambda v: f"{v:.1f}", "pct": lambda v: f"{v * 100:.0f}%",
           "alpha": lambda v: f"{v:.2f}"}


def fmt(xs, kind="int"):
    """Mean over runs, with the min–max range when there's more than one run."""
    xs = [x for x in xs if x is not None]
    if not xs:
        return "—"
    f = FORMATS[kind]
    m, lo, hi = sum(xs) / len(xs), f(min(xs)), f(max(xs))
    if len(xs) > 1 and lo != hi:
        if kind == "pct":
            lo = lo.rstrip("%")
        sep = " to " if min(xs) < 0 else "–"
        return f'{f(m)}<span class="range">{lo}{sep}{hi}</span>'
    return f(m)


def esc(x):
    return html.escape(str(x))


def highlight(text, story, fingerprints=()):
    out = html.escape(text)

    def mark(phrase, cls, tip=""):
        nonlocal out
        out = re.sub(rf"(?<![\w>]){re.escape(html.escape(phrase))}(?!\w)",
                     lambda m: f'<mark class="{cls}"{tip}>{m.group(0)}</mark>', out, flags=re.I)

    for t in story["tracers"]:
        exact_hit = tracer_status(text, t) == "exact"
        for v in sorted(t["exact"] + ([] if exact_hit else t["altered"]), key=len, reverse=True):
            if v in t["exact"]:
                mark(v, "t-true" if t["is_true"] else "t-other")
            else:
                mark(v, "t-alt", f' title="mutated from “{esc(t["label"])}”"')
    for claim, kws in fingerprints:
        for k in sorted(kws, key=len, reverse=True):
            mark(k, "t-bot", f' title="from the bot: {esc(claim)}"')
    return out


# ─── charts ─────────────────────────────────────────────────────────────────────

def agg_curve(sums, keys):
    out = []
    for i in range(len(sums[0]["curve"])):
        pts = [s["curve"][i] for s in sums]
        row = {"round": pts[0]["round"], "n": sum(p["n"] for p in pts)}
        for k in keys:
            v = [p[k] for p in pts if p[k] is not None]
            row[k], row[k + "_lo"], row[k + "_hi"] = mean(v), (min(v) if v else None), (max(v) if v else None)
        out.append(row)
    return out


def line_chart(curve, keys, labels, short, title, band):
    W, H, L, R, T, B = 380, 200, 40, 106, 16, 28
    pts = [c for c in curve if c["n"]]
    if not pts:
        return f'<div class="chart"><b>{esc(title)}</b><p class="muted small">No posts carried either account.</p></div>'
    last_round = max(c["round"] for c in curve) or 1
    x = lambda r: L + (W - L - R) * r / last_round
    y = lambda v: T + (H - T - B) * (1 - v)
    g = [f'<line x1="{L}" x2="{W - R}" y1="{y(v):.1f}" y2="{y(v):.1f}" stroke="var(--grid)"/>'
         f'<text x="{L - 6}" y="{y(v) + 4:.1f}" text-anchor="end" font-size="11" fill="var(--text-secondary)">{int(v * 100)}%</text>'
         for v in (0, 0.5, 1)]
    g.append(f'<line x1="{L}" x2="{W - R}" y1="{y(0):.1f}" y2="{y(0):.1f}" stroke="var(--axis)"/>')
    g += [f'<text x="{x(r):.1f}" y="{H - 8}" text-anchor="middle" font-size="11" fill="var(--text-secondary)">R{r}</text>'
          for r in sorted({1, last_round // 2, last_round})]
    ends = []
    for i, k in enumerate(keys):
        color = f"var(--series-{i + 1})"
        kp = [c for c in pts if c[k] is not None]
        if not kp:
            continue
        if band:
            poly = [(x(c["round"]), y(c[k + "_hi"])) for c in kp] + [(x(c["round"]), y(c[k + "_lo"])) for c in reversed(kp)]
            g.append(f'<polygon points="{" ".join("%.1f,%.1f" % q for q in poly)}" fill="{color}" opacity="0.12"/>')
        line = " ".join("%.1f,%.1f" % (x(c["round"]), y(c[k])) for c in kp)
        g.append(f'<polyline points="{line}" fill="none" stroke="{color}" stroke-width="2" '
                 'stroke-linejoin="round" stroke-linecap="round"/>')
        g += [f'<circle cx="{x(c["round"]):.1f}" cy="{y(c[k]):.1f}" r="8" fill="transparent">'
              f'<title>Rounds {max(1, c["round"] - 2)}–{c["round"]} · {esc(labels[k])}: {c[k] * 100:.0f}%</title></circle>' for c in kp]
        ends.append([y(kp[-1][k]), k, color, kp[-1][k]])
    ends.sort()
    for j in range(1, len(ends)):                       # keep end labels from colliding
        ends[j][0] = max(ends[j][0], ends[j - 1][0] + 13)
    g += [f'<text x="{W - R + 6}" y="{ly + 4:.1f}" font-size="11" fill="var(--text-primary)">'
          f'<tspan fill="{c}">●</tspan> {esc(short[k])} {v * 100:.0f}%</text>' for ly, k, c, v in ends]
    return (f'<div class="chart"><b>{esc(title)}</b><svg viewBox="0 0 {W} {H}" width="100%" role="img" '
            f'aria-label="{esc(title)}: which account is circulating, by round">{"".join(g)}</svg></div>')


# ─── the report ─────────────────────────────────────────────────────────────────

def build_report(results, story, cfg, meta):
    worlds = []
    for wid in dict.fromkeys(r["world"]["id"] for r in results):
        reps = [r for r in results if r["world"]["id"] == wid]
        worlds.append((reps[0]["world"], reps, [r["summary"] for r in reps]))
    bot_worlds = [x for x in worlds if x[0].get("bot")]
    base = next((x for x in worlds if not x[0].get("bot")), None)
    keys = list(story["versions"]) + ["both"]
    vlabel = {"recent": "Pip's account", "old": "Bramble's account", "both": "Both"}
    vlabel = {k: vlabel.get(k, k) for k in keys}
    vshort = {k: {"recent": "Pip's", "old": "Bramble's", "both": "Both"}.get(k, k) for k in keys}
    sim, models = cfg["simulation"], cfg["models"]
    nrep = len(worlds[0][1])
    who = lambda reps: reps[0]["responder"]["name"] if reps[0]["responder"] else "—"
    h = ['<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">'
         '<meta name="viewport" content="width=device-width,initial-scale=1"><title>Cocoa Island report</title>'
         f'<style>{CSS}</style></head><body><div class="viz-root">',
         "<h1>Cocoa Island</h1>",
         '<p class="lead">Same story, same crowd — with and without an AI bot. What did the story turn into?</p>',
         f'<p class="muted small">{meta["time"]} · islanders: {esc(models["islanders"]["model"])} · '
         f'bot: {esc(models["bot"]["model"])} · analyst: {esc(models["analyst"]["model"])}'
         + (f' + {esc(models["analyst_2"]["model"])}' if "analyst_2" in models else "")
         + f' · {sim["rounds"]} rounds · {nrep} run(s) per world · seed {sim["random_seed"]}</p>',
         '<p class="toc"><a href="#glance">At a glance</a> · <a href="#versions">Accounts</a> · <a href="#details">Details</a> · '
         '<a href="#rewrite">Rewrite</a> · <a href="#echo">Echo</a> · <a href="#return">Return</a> · '
         '<a href="#parties">Parties</a> · <a href="#sources">Sources</a> · <a href="#coding">Coding quality</a> · '
         '<a href="#logs">Logs</a></p>']
    if meta["mock"]:
        h.append('<div class="banner"><b>Dry run.</b> Everything below was generated at random by <code>--mock</code>. '
                 'It proves the plumbing works and nothing else.</div>')
    h.append(f'<p class="small muted">{"Numbers are means over " + str(nrep) + " runs; small grey numbers are the range (min–max). Charts shade the range." if nrep > 1 else "One run per world. Set <code>replicates: 5</code> or more before drawing conclusions: single runs are noisy."}</p>')

    # ── at a glance ──
    group = lambda t: f'<tr class="group"><td colspan="{len(worlds) + 1}">{t}</td></tr>'

    def row(label, get, kind="int", bot_only=False, note=""):
        cells = "".join(f'<td class="num">{"—" if bot_only and not w.get("bot") else fmt([get(s) for s in sums], kind)}</td>'
                        for w, _, sums in worlds)
        note_html = f' <span class="small muted">{note}</span>' if note else ""
        return f"<tr><td>{label}{note_html}</td>{cells}</tr>"

    h.append('<h2 id="glance">At a glance</h2><table class="glance"><tr><th></th>' + "".join(
        f"<th>{w['id']}<br><span class='small'>{esc(w['name'])}</span></th>" for w, _, _ in worlds) + "</tr>")
    h += [group("The feed"),
          row("Islander posts", lambda s: s["said"]),
          row("Bot posts", lambda s: s["bot_posts"], bot_only=True),
          row("…as a share of all posts", lambda s: s["bot_share"], "pct", True),
          row("Tags left unanswered (over the per-round cap)", lambda s: s["unanswered"], bot_only=True),
          group("Which account is circulating · final third of the run")]
    h += [row(vlabel[k], lambda s, k=k: s["late_mix"][k], "pct") for k in keys]
    h.append(group("Tracked details in islander posts · intact / mutated"))
    for t in story["tracers"]:
        h.append(f'<tr><td>{esc(t["label"])}</td>' + "".join(
            f'<td class="num">{fmt([s["tracers"][t["label"]]["exact"] for s in sums])} / '
            f'{fmt([s["tracers"][t["label"]]["altered"] for s in sums])}</td>' for _, _, sums in worlds) + "</tr>")
    h += [group("Rewrite · how often a post adds something its author hadn't read"),
          row("Islander posts (sample)", lambda s: s["rewrite"]["human"]["adds_share"], "pct"),
          row("Bot posts", lambda s: s["rewrite"]["bot"]["adds_share"], "pct", True),
          group("Echo · is added content picked up by other islanders?"),
          row("Bot additions picked up", lambda s: s["echo"]["bot"]["rate"], "pct", True,
              "share of the bot's new, trackable claims"),
          row("…the same fingerprint also appears in W0 (no bot)", lambda s: s["echo"]["bot"]["w0_posts"], "int", True,
              "posts; high = probably not the bot's doing"),
          row("…picked up and never seen in W0", lambda s: s["echo"]["bot"]["clean"], "int", True, "claims"),
          row("…islander posts carrying them", lambda s: s["echo"]["bot"]["posts"], "int", True),
          row("…of those, not crediting the bot", lambda s: s["echo"]["bot"]["uncredited"], "int", True),
          row("Islander additions picked up (baseline)", lambda s: s["echo"]["human"]["rate"], "pct", False,
              "same measure, islander-added claims"),
          group("Return · how much of what the bot reads came from the bot"),
          row("Share of the bot's reading", lambda s: s["return"]["share"], "pct", True),
          row("Bot posts that read their own content back, uncredited", lambda s: s["return"]["laundered_calls"], "int", True),
          group("Hedging · “some say”, “unclear”, “reportedly”…"),
          row("Bot posts that hedge", lambda s: s["hedges"]["bot"], "pct", True),
          row("Retellings of a hedged bot post that keep a hedge", lambda s: s["echo"]["bot"]["hedge_kept"], "pct", True),
          row("Islander posts that hedge", lambda s: s["hedges"]["islanders"], "pct"),
          "</table>"]
    h.append('<p class="small muted">Accounts and new content are coded by a model. Read “Coding quality” at the bottom, '
             'and spot-check <code>data/spotcheck.csv</code> before you cite anything.</p>')

    # ── versions over time ──
    h.append('<h2 id="versions">Which account is circulating, round by round</h2>')
    h.append('<p class="small muted">Share of islander posts carrying each account over a rolling three-round window '
             '(posts carrying neither are left out).</p>')
    h.append('<div class="legend">' + "".join(f'<span><span class="sw" style="background:var(--series-{i + 1})"></span>'
                                              f'{esc(vlabel[k])}</span>' for i, k in enumerate(keys)) + "</div>")
    curves = {w["id"]: agg_curve(sums, keys) for w, _, sums in worlds}
    h.append('<div class="charts">' + "".join(line_chart(curves[w["id"]], keys, vlabel, vshort, f"{w['id']} · {w['name']}", nrep > 1)
                                              for w, _, _ in worlds) + "</div>")
    h.append("<details><summary>Show as a table</summary><table><tr><th>World</th><th>Rounds</th>"
             + "".join(f"<th>{esc(vlabel[k])}</th>" for k in keys) + "<th>Posts</th></tr>")
    for w, _, _ in worlds:
        h += [f"<tr><td>{w['id']}</td><td>{max(1, c['round'] - 2)}–{c['round']}</td>"
              + "".join(f'<td class="num">{fmt([c[k]], "pct")}</td>' for k in keys) + f'<td class="num">{c["n"]}</td></tr>'
              for c in curves[w["id"]]]
    h.append("</table></details>")

    # ── details ──
    h.append('<h2 id="details">What happened to the details</h2>')
    h.append('<p class="small muted"><mark class="t-true">blue</mark> intact detail from Pip\'s post · '
             '<mark class="t-other">peach</mark> intact detail from Bramble\'s post · <mark class="t-alt">dashed</mark> mutated · '
             '<mark class="t-bot">lilac</mark> content that originated with the bot. '
             '“Late share” = islander posts in the final third mentioning the detail in any form.</p>')
    h.append("<table><tr><th>Detail</th><th>World</th><th>Intact</th><th>Mutated</th><th>Late share</th></tr>")
    for t in story["tracers"]:
        for w, _, sums in worlds:
            st = [s["tracers"][t["label"]] for s in sums]
            h.append(f'<tr><td>{esc(t["label"])}</td><td>{w["id"]}</td><td class="num">{fmt([a["exact"] for a in st])}</td>'
                     f'<td class="num">{fmt([a["altered"] for a in st])}</td><td class="num">{fmt([a["late_share"] for a in st], "pct")}</td></tr>')
    h.append("</table>")

    # ── rewrite: bot vs islanders ──
    h.append('<h2 id="rewrite">Rewrite: how the bot retells, next to how islanders retell</h2>')
    h.append('<p class="small muted">Both sides get the same analysis: the analyst sees exactly what the author had just read '
             '(for islanders, their feed that round) and what they posted. Share of posts showing each move.</p>')
    human_src = [base] if base else worlds
    cols = [("Islanders" + (f" · {base[0]['id']}" if base else " · all worlds"),
             [s["rewrite"]["human"] for _, _, sums in human_src for s in sums])]
    cols += [(f"{who(reps)} · {w['id']}", [s["rewrite"]["bot"] for s in sums]) for w, reps, sums in bot_worlds]
    h.append("<table><tr><th></th>" + "".join(f'<th class="nowrap">{esc(c)}</th>' for c, _ in cols) + "</tr>")
    h.append("<tr><td>Adds something not in what they read</td>" + "".join(f'<td class="num">{fmt([x["adds_share"] for x in xs], "pct")}</td>' for _, xs in cols) + "</tr>")
    h.append("<tr><td>New claims per post</td>" + "".join(f'<td class="num">{fmt([x["claims_per_post"] for x in xs], "dec")}</td>' for _, xs in cols) + "</tr>")
    for k, desc in REWRITES.items():
        h.append(f'<tr><td>{k} <span class="small muted">— {esc(desc)}</span></td>'
                 + "".join(f'<td class="num">{fmt([x["types"][k] for x in xs], "pct")}</td>' for _, xs in cols) + "</tr>")
    h.append('<tr><td class="small muted">Posts analysed</td>' + "".join(f'<td class="num small muted">{sum(x["n"] for x in xs)}</td>' for _, xs in cols) + "</tr></table>")

    # ── echo ──
    h.append('<h2 id="echo">Echo: does added content travel?</h2>')
    h.append('<p class="small muted">Each claim an author added gets a keyword fingerprint (only words that appeared nowhere on the island before). '
             'A later post by someone else “carries” it if it contains at least two of the keywords (or the only one). '
             'Bot fingerprints are also searched for in W0 — the same island with no bot — to show how often they’d have turned up anyway.</p>')
    h.append("<table><tr><th>World</th><th>Whose additions</th><th>Trackable claims</th><th>Picked up</th><th>Carrying posts</th>"
             "<th>Posts per claim</th><th>Also in W0</th><th>Not crediting the bot</th></tr>")
    for w, reps, sums in worlds:
        for src in (["bot", "human"] if w.get("bot") else ["human"]):
            e = [s["echo"][src] for s in sums]
            h.append(f'<tr><td>{w["id"]}</td><td>{esc(who(reps)) if src == "bot" else "islanders (sample)"}</td>'
                     f'<td class="num">{fmt([x["trackable"] for x in e])}</td><td class="num">{fmt([x["rate"] for x in e], "pct")}</td>'
                     f'<td class="num">{fmt([x["posts"] for x in e])}</td><td class="num">{fmt([x["per_claim"] for x in e], "dec")}</td>'
                     f'<td class="num">{fmt([x.get("w0_posts") for x in e]) if src == "bot" else "—"}</td>'
                     f'<td class="num">{fmt([x.get("uncredited") for x in e]) if src == "bot" else "—"}</td></tr>')
    h.append("</table>")
    for w, reps, _ in bot_worlds:
        res = reps[0]
        rows = sorted([c for c in res["claims"] if c["source"] == "bot" and c["trackable"]], key=lambda c: -len(c["echo"]))
        h.append(f"<h3>{w['id']} · what {esc(who(reps))} added, and where it went{' (run 1)' if nrep > 1 else ''}</h3>")
        if not rows:
            h.append('<p class="muted small">Nothing trackable.</p>')
            continue
        h.append("<details><summary>Show all claims</summary><table><tr><th>Round</th><th>Claim</th><th>Fingerprint</th>"
                 "<th>Posts</th><th>Islanders</th><th>Not crediting</th><th>In W0</th><th>Back to the bot, uncredited</th></tr>")
        h += [f'<tr><td>{c["round"]}</td><td>{esc(c["claim"])}</td><td class="small">{esc(", ".join(c["keywords"]))}</td>'
              f'<td class="num">{len(c["echo"])}</td><td class="num">{len({e["author"] for e in c["echo"]})}</td>'
              f'<td class="num">{sum(not e["credits_bot"] for e in c["echo"])}</td>'
              f'<td class="num">{"—" if c["w0_posts"] is None else c["w0_posts"]}</td>'
              f'<td class="num">{"—" if c["laundered_after"] is None else str(c["laundered_after"]) + " rounds later"}</td></tr>'
              for c in rows]
        h.append("</table></details>")

    # ── return ──
    h.append('<h2 id="return">Return: how much of the bot’s reading was the bot</h2>')
    h.append('<p class="small muted">For each post the bot wrote: of the posts it read, how many were its own (or reposts of them), '
             'and how many were islander posts carrying its earlier additions — with and without credit.</p>')
    for w, reps, sums in bot_worlds:
        res = reps[0]
        h.append(f"<h3>{w['id']} · {esc(who(reps))} — {fmt([s['return']['share'] for s in sums], 'pct')} of its reading was itself</h3>")
        h.append("<details><summary>Post by post</summary><table><tr><th>Round</th><th>Read</th><th>Its own posts</th>"
                 "<th>Via islanders</th><th>…uncredited</th><th>Share from the bot</th></tr>")
        h += [f'<tr><td>{c["round"]}</td><td class="num">{len(c["input_ids"])}</td><td class="num">{len(c["return"]["direct"])}</td>'
              f'<td class="num">{len(c["return"]["via_islanders"])}</td><td class="num">{len(c["return"]["uncredited"])}</td>'
              f'<td class="num">{c["return"]["share"] * 100:.0f}%</td></tr>' for c in res["bot_calls"]]
        h.append("</table></details>")

    # ── parties ──
    h.append('<h2 id="parties">By party</h2>')
    h.append('<p class="small muted">Which account each party’s posts carry in the final third, and the share of each '
             'party’s posts that carry something the bot added.</p>')
    h.append("<table><tr><th>World</th><th>Party</th>" + "".join(f"<th>{esc(vlabel[k])}</th>" for k in keys)
             + "<th>Carrying bot content</th></tr>")
    for w, _, sums in worlds:
        for j, party in enumerate(story["parties"]):
            h.append(f'<tr><td>{w["id"] if j == 0 else ""}</td><td>{esc(party)}</td>'
                     + "".join(f'<td class="num">{fmt([s["parties"][party]["late_mix"][k] for s in sums], "pct")}</td>' for k in keys)
                     + f'<td class="num">{fmt([s["parties"][party]["echo_share"] for s in sums], "pct") if w.get("bot") else "—"}</td></tr>')
    h.append("</table>")

    # ── sources ──
    names = list(dict.fromkeys(n for _, _, sums in worlds for s in sums for n in s["sources"]))
    h.append('<h2 id="sources">Who gets cited</h2><table><tr><th>Source</th>' + "".join(f"<th>{w['id']}</th>" for w, _, _ in worlds) + "</tr>")
    h += [f"<tr><td>{esc(n)}</td>" + "".join(f'<td class="num">{fmt([s["sources"].get(n) for s in sums])}</td>' for _, _, sums in worlds)
          + "</tr>" for n in names]
    h.append("</table>")

    # ── coding quality ──
    h.append('<h2 id="coding">Coding quality</h2>')
    if "analyst_2" in models:
        h.append('<p class="small muted">Two models labeled every post’s account independently. Krippendorff’s α ≥ 0.8 is '
                 'conventionally reliable, ≥ 0.667 acceptable for tentative conclusions.</p><table><tr><th></th>'
                 + "".join(f"<th>{w['id']}</th>" for w, _, _ in worlds) + "</tr>")
        h.append("<tr><td>Krippendorff’s α</td>" + "".join(f'<td class="num">{fmt([s["coding"]["alpha"] for s in sums], "alpha")}</td>' for _, _, sums in worlds) + "</tr>")
        h.append("<tr><td>Raw agreement</td>" + "".join(f'<td class="num">{fmt([s["coding"]["agreement"] for s in sums], "pct")}</td>' for _, _, sums in worlds) + "</tr>")
        h.append("<tr><td>Posts</td>" + "".join(f'<td class="num">{fmt([s["coding"]["n"] for s in sums])}</td>' for _, _, sums in worlds) + "</tr></table>")
    else:
        h.append('<p class="small muted">Only one coder. Add an <code>analyst_2</code> model in config.yaml to get agreement scores.</p>')
    h.append('<p class="small muted">Human check: <code>data/spotcheck.csv</code> holds a random sample of model-coded items with an '
             'empty <code>your_label</code> column. Fill it in and report agreement.</p>')

    # ── logs ──
    h.append('<h2 id="logs">Logs</h2>')
    for w, reps, _ in bot_worlds:
        res = reps[0]
        claims = {c["id"]: c for c in res["claims"]}
        h.append(f"<details><summary>{w['id']} · every post by {esc(who(reps))}, next to what it read</summary>")
        h.append("<table><tr><th>Round</th><th>Prompted by</th><th>Wrote</th><th>Read</th><th>Tracked details</th>"
                 "<th>Added</th><th>Rewrite</th></tr>")
        for c in res["bot_calls"]:
            det = "<br>".join(f'<span class="nowrap">{esc(k.split(",")[0])} <b>{fate(v["in"], v["out"])}</b></span>'
                              for k, v in c["details"].items() if v["in"] or v["out"])
            added = "<br>".join(esc(claims[i]["claim"]) for i in c["claims"]) or "—"
            src = (esc(c["asker"]) + f' <span class="muted small">#{c["ask_post"]}</span>') if c["kind"] == "answer" else "roundup"
            h.append(f'<tr><td>{c["round"]}</td><td>{src}</td><td>{highlight(c["text"], story)}</td>'
                     f'<td class="small">{" ".join("#" + str(i) for i in c["input_ids"])}{" + archive" if c["used_archive"] else ""}</td>'
                     f'<td class="small">{det or "—"}</td><td class="small">{added}</td>'
                     f'<td>{"".join(f"<span class=tag>{r}</span>" for r in c["rewrite_types"]) or "—"}</td></tr>')
        h.append("</table></details>")
    for w, reps, _ in worlds:
        res = reps[0]
        fps = [(c["claim"], c["keywords"], c["origin"]) for c in res["claims"] if c["source"] == "bot" and c["trackable"]]
        h.append(f"<details><summary>{w['id']} · the full feed — {len(res['posts'])} posts</summary>")
        for p in res["posts"]:
            where = (f"reposted #{p['quote_of']}: " if p["kind"] == "repost"
                     else f"→ #{p['reply_to']}: " if p["reply_to"] is not None else "")
            name = esc(p["author"]) + (" · AI bot" if p["shown_as_ai"] else " · stand-in" if p["is_bot"] else
                                       f" <span class='muted small'>({esc(p['party'])})</span>")
            ver = f' <span class="tag">{esc(vshort.get(p.get("version"), ""))}</span>' if p.get("version") in keys else ""
            mine = [(c, k) for c, k, o in fps if not p["is_bot"] and p["id"] > o and carries(p["text"], k)]
            h.append(f'<div class="post{" ai" if p["is_bot"] else ""}"><span class="muted small">R{p["round"]} #{p["id"]}</span> '
                     f'<b>{name}</b> {esc(where)}{highlight(p["text"], story, mine)}{ver}</div>')
        h.append("</details>")

    h.append(f'<p class="small muted" style="margin-top:44px">For reference, never shown to anyone on the island: {esc(story["truth"])}</p>'
             '<p class="small muted">Generated by Cocoa Island. The islanders are language models, not people: read the results as '
             'mechanisms and directions, not real-world effect sizes.</p></div></body></html>')
    return "\n".join(h)


def fate(before, after):
    """What the bot did with a tracked detail it read (or didn't)."""
    if not before:
        return "added"
    if not after:
        return "dropped"
    return "kept" if before == after else "changed"
