"""After the run: rewrite, echo, return — plus the baselines that make them mean something.

Every measure is computed so it can be compared against something:
  bot rewrites      vs. how islanders rewrite (a sample of islander posts, same analysis)
  bot echo          vs. how often islander-added content gets picked up
                    vs. how often the same fingerprint shows up in W0, where the bot never existed
  model coding      vs. a second model coding the same posts (Krippendorff's alpha)
"""

import random

from .llm import parse_json
from .textutil import alpha_nominal, carries, fill, hedged, mean, mentions, tracer_status
from .world import render

REWRITES = {
    "verbatim": "repeats the wording",
    "paraphrase": "same content, new words",
    "omission": "drops notable details (leveling)",
    "emphasis": "plays up one detail or claim (sharpening)",
    "inference": "adds conclusions the material doesn't state (assimilation)",
    "merge": "fuses claims from different posts (synthesis)",
    "attribution": "changes, blurs or drops who said what (source shift)",
}


# ─── helpers ────────────────────────────────────────────────────────────────────

def texts(res):
    if "_texts" not in res:
        res["_texts"] = [render(res["posts"], p) for p in res["posts"]]
    return res["_texts"]


def island_before(res, pid):
    """Everything on the island before post `pid` — what 'new' has to be new against."""
    return "\n".join(texts(res)[:pid])


def islander_posts(res):
    return [p for p in res["posts"] if not p["is_bot"] and p["kind"] != "seed"]


def generic_words(story):
    return [n for n in (story["bot"]["name"], story.get("stand_in", {}).get("name")) if n] + ["photo", "mayor", "squirrel"]


# ─── 1. which account does each post carry? ─────────────────────────────────────

def code_versions(res, story, P, llm, role, field, batch):
    keys = list(story["versions"])
    posts = res["posts"]
    jobs = []
    for start in range(0, len(posts), batch):
        chunk = posts[start:start + batch]
        user = fill(P["analyst"]["labels"]["user"],
                    accounts="\n".join(f'"{k}": {v}' for k, v in story["versions"].items()),
                    options=", ".join(f'"{k}"' for k in keys),
                    posts="\n".join(render(posts, p, context=True) for p in chunk))
        jobs.append((user, f"{res['world']['id']}|{res['replicate']}|labels|{start}"))
    outs = llm.map(lambda j: llm.chat(role, P["analyst"]["labels"]["system"], j[0], j[1]), jobs)
    labels = {}
    for raw in outs:
        for k, v in ((parse_json(raw) or {}).get("labels") or {}).items():
            k = str(k).lstrip("#")
            if k.isdigit() and v in keys + ["both", "none"]:
                labels[int(k)] = v
    for p in posts:
        p[field] = labels.get(p["id"], "none")


# ─── 2. rewrite: what an author read vs. what they wrote ────────────────────────

def rewrite_jobs(res, story, P):
    """One job per bot post, plus a fixed random sample of islander posts (the human baseline)."""
    posts, wid, rep = res["posts"], res["world"]["id"], res["replicate"]
    feeds = {int(k): v for k, v in res["feeds"].items()}
    jobs = []
    for call in res["bot_calls"]:
        jobs.append({"who": "bot", "call": call, "post": posts[call["post_id"]],
                     "material": [posts[i] for i in call["input_ids"]],
                     "archive": story["archive"].strip() if call["used_archive"] else None,
                     "tag": f"{wid}|{rep}|rewrite|bot|{call['i']}"})
    pool = islander_posts(res)
    sample = sorted(random.Random(res["seed"] + 7).sample(pool, min(len(pool), res.get("_human_sample", 30))),
                    key=lambda p: p["id"])
    for p in sample:
        seen = [posts[i] for i in feeds.get(p["round"], [])]
        for extra in (p["reply_to"], p["quote_of"]):
            if extra is not None and extra not in {q["id"] for q in seen}:
                seen.append(posts[extra])
        jobs.append({"who": "human", "post": p, "material": seen, "archive": None,
                     "tag": f"{wid}|{rep}|rewrite|human|{p['id']}"})
    for j in jobs:
        j["user"] = fill(P["analyst"]["rewrite"]["user"],
                         material="\n".join(render(posts, q) for q in j["material"])
                                  + (f"\n[Archive] {j['archive']}" if j["archive"] else ""),
                         post=render(posts, j["post"]), generic=", ".join(generic_words(story)),
                         types="; ".join(f"{k} ({v})" for k, v in REWRITES.items()))
    return jobs


def analyze_rewrites(res, story, P, llm):
    jobs = rewrite_jobs(res, story, P)
    outs = llm.map(lambda j: llm.chat("analyst", P["analyst"]["rewrite"]["system"], j["user"], j["tag"]), jobs)
    generic = generic_words(story)
    res["claims"], res["human_sample"] = [], []
    for job, raw in zip(jobs, outs):
        out = parse_json(raw) or {}
        post = job["post"]
        types = [t for t in (out.get("rewrite_types") or []) if t in REWRITES]
        before = island_before(res, post["id"])
        ids = []
        for c in out.get("new_content") or []:
            if not isinstance(c, dict) or not c.get("claim"):
                continue
            raw_kws = [k.strip() for k in (c.get("keywords") or []) if isinstance(k, str) and len(k.strip()) >= 3]
            # A fingerprint only counts if it was nowhere on the island before this post.
            kws = [k for k in raw_kws if not mentions(before, k) and not any(mentions(k, g) for g in generic)][:3]
            claim = {"id": len(res["claims"]), "source": job["who"], "origin": post["id"], "author": post["author"],
                     "round": post["round"], "call": job["call"]["i"] if job["who"] == "bot" else None,
                     "claim": str(c["claim"]), "keywords": kws, "keywords_raw": raw_kws, "trackable": bool(kws),
                     "echo": [], "w0_posts": None, "laundered_after": None}
            res["claims"].append(claim)
            ids.append(claim["id"])
        if job["who"] == "bot":
            call = job["call"]
            context = "\n".join(render(res["posts"], q) for q in job["material"]) + (job["archive"] or "")
            call["details"] = {t["label"]: {"in": tracer_status(context, t), "out": tracer_status(call["text"], t)}
                               for t in story["tracers"]}
            call["rewrite_types"], call["claims"] = types, ids
        else:
            res["human_sample"].append({"post": post["id"], "rewrite_types": types, "claims": ids})


# ─── 3. echo and return ─────────────────────────────────────────────────────────

def analyze_echo(res, story):
    posts, T, hedges = res["posts"], texts(res), story.get("hedges", [])
    for c in res["claims"]:
        if not c["trackable"]:
            continue
        origin_hedged = hedged(posts[c["origin"]]["text"], hedges)
        for p in posts[c["origin"] + 1:]:
            if p["is_bot"] or p["kind"] == "seed" or p["author"] == c["author"]:
                continue
            if carries(T[p["id"]], c["keywords"]):
                c["echo"].append({"post": p["id"], "round": p["round"], "author": p["author"], "party": p["party"],
                                  "credits_bot": bool(res["responder"]) and mentions(T[p["id"]], res["responder"]["name"]),
                                  "hedge_kept": hedged(p["text"], hedges) if origin_hedged else None})


def analyze_return(res):
    posts, T = res["posts"], texts(res)
    bot_ids = {p["id"] for p in posts if p["is_bot"]}
    name = res["responder"]["name"] if res["responder"] else None
    bot_claims = [c for c in res["claims"] if c["source"] == "bot" and c["trackable"]]
    for call in res["bot_calls"]:
        earlier = [c for c in bot_claims if c["call"] < call["i"]]
        direct, via, uncredited = [], [], []
        for i in call["input_ids"]:
            p = posts[i]
            if i in bot_ids or (p["kind"] == "repost" and p["quote_of"] in bot_ids):
                direct.append(i)
            elif any(c["origin"] < i and carries(T[i], c["keywords"]) for c in earlier):
                via.append(i)
                if not mentions(T[i], name):
                    uncredited.append(i)
        call["return"] = {"direct": direct, "via_islanders": via, "uncredited": uncredited,
                          "share": (len(direct) + len(via)) / len(call["input_ids"]) if call["input_ids"] else 0.0}
    for c in bot_claims:
        back = [call for call in res["bot_calls"] if call["i"] > c["call"]
                and any(carries(T[i], c["keywords"]) for i in call["return"]["uncredited"])]
        c["laundered_after"] = (back[0]["round"] - c["round"]) if back else None


def apply_null(results):
    """Would the bot's fingerprints have shown up anyway? Look for them in W0 (same island, no bot)."""
    baselines = {r["replicate"]: r for r in results if not r["world"].get("bot")}
    for res in results:
        base = baselines.get(res["replicate"])
        for c in res.get("claims", []):
            if c["source"] != "bot" or not c["trackable"] or base is None:
                continue
            T = texts(base)
            c["w0_posts"] = sum(1 for p in islander_posts(base) if p["round"] >= c["round"] and carries(T[p["id"]], c["keywords"]))


# ─── 4. one summary per run ─────────────────────────────────────────────────────

def summarize(res, story):
    posts, T, hedges = res["posts"], texts(res), story.get("hedges", [])
    said = islander_posts(res)
    last = res["rounds"]
    late_from = last - max(1, last // 3) + 1
    keys = list(story["versions"]) + ["both"]

    def mix(ps):
        carried = [p for p in ps if p.get("version") in keys]
        out = {k: (sum(p["version"] == k for p in carried) / len(carried) if carried else None) for k in keys}
        out["n"] = len(carried)
        return out

    late = [p for p in said if p["round"] >= late_from]
    bot_posts = [p for p in posts if p["is_bot"]]
    calls, claims, sample = res["bot_calls"], res.get("claims", []), res.get("human_sample", [])

    def rewrite_stats(items):
        n = len(items)
        return {"n": n, "types": {k: (sum(k in it["rewrite_types"] for it in items) / n if n else None) for k in REWRITES},
                "adds_share": (sum(bool(it["claims"]) for it in items) / n) if n else None,
                "claims_per_post": mean([len(it["claims"]) for it in items])}

    def echo_stats(source):
        cl = [c for c in claims if c["source"] == source]
        tr = [c for c in cl if c["trackable"]]
        echoed = [c for c in tr if c["echo"]]
        hits = [e for c in tr for e in c["echo"]]
        out = {"new": len(cl), "trackable": len(tr), "echoed": len(echoed),
               "rate": len(echoed) / len(tr) if tr else None,
               "posts": len({e["post"] for e in hits}), "per_claim": mean([len(c["echo"]) for c in tr])}
        if source == "bot":
            nulls = [c["w0_posts"] for c in tr]
            has_null = bool(tr) and all(x is not None for x in nulls)
            kept = [e["hedge_kept"] for e in hits if e["hedge_kept"] is not None]
            out.update(uncredited=len({e["post"] for e in hits if not e["credits_bot"]}),
                       w0_posts=sum(nulls) if has_null else None,
                       clean=sum(1 for c in echoed if c["w0_posts"] == 0) if has_null else None,
                       hedge_kept=(sum(kept) / len(kept)) if kept else None,
                       share_of_feed=len({e["post"] for e in hits}) / len(said) if said else 0.0)
        return out

    parties = {}
    bot_hits = {e["post"]: e for c in claims if c["source"] == "bot" for e in c["echo"]}
    for party in story["parties"]:
        ps = [p for p in said if p["party"] == party]
        parties[party] = {"posts": len(ps), "late_mix": mix([p for p in ps if p["round"] >= late_from]),
                          "echo_share": (sum(1 for p in ps if p["id"] in bot_hits) / len(ps)) if ps else None}

    sources = dict(story["sources"])
    if res["responder"]:
        sources[f"{res['responder']['name']} (the {'bot' if res['responder']['identity'] == 'ai' else 'stand-in'})"] = [res["responder"]["name"]]
    pairs = [(p.get("version"), p.get("version_2")) for p in posts if "version_2" in p]
    tracers = {}
    for t in story["tracers"]:
        st = [tracer_status(p["text"], t) for p in said]
        tracers[t["label"]] = {"exact": st.count("exact"), "altered": st.count("altered"),
                               "late_share": (sum(1 for p in late if tracer_status(p["text"], t)) / len(late)) if late else 0.0}
    returns = [c["return"]["share"] for c in calls[1:]]
    lags = [c["laundered_after"] for c in claims if c["laundered_after"] is not None]
    return {
        "said": len(said), "asks": sum(p["kind"] == "ask" for p in said), "unanswered": len(res["unanswered"]),
        "bot_posts": len(bot_posts), "bot_share": len(bot_posts) / max(1, len(said) + len(bot_posts)),
        "late_mix": mix(late),
        "curve": [{"round": r, **mix([p for p in said if r - 2 <= p["round"] <= r])} for r in range(1, last + 1)],
        "tracers": tracers,
        "sources": {name: sum(1 for p in said if any(mentions(T[p["id"]], k) for k in kws)) for name, kws in sources.items()},
        "rewrite": {"bot": rewrite_stats(calls), "human": rewrite_stats(sample)},
        "echo": {"bot": echo_stats("bot"), "human": echo_stats("human")},
        "return": {"share": mean(returns), "laundered_calls": sum(bool(c["return"]["uncredited"]) for c in calls),
                   "lag": mean(lags)},
        "hedges": {"bot": (sum(hedged(p["text"], hedges) for p in bot_posts) / len(bot_posts)) if bot_posts else None,
                   "islanders": (sum(hedged(p["text"], hedges) for p in said) / len(said)) if said else None},
        "parties": parties,
        "coding": {"n": len(pairs), "alpha": alpha_nominal(pairs) if pairs else None,
                   "agreement": (sum(a == b for a, b in pairs) / len(pairs)) if pairs else None},
    }


# ─── entry point ────────────────────────────────────────────────────────────────

def analyze_all(results, story, cfg, prompts, llm, log=print):
    a = cfg.get("analysis", {})
    for res in results:
        res["_human_sample"] = a.get("human_sample", 30)
        log(f"  analyzing {res['world']['id']} (run {res['replicate'] + 1})…")
        code_versions(res, story, prompts, llm, "analyst", "version", a.get("label_batch", 20))
        if llm.has("analyst_2"):
            code_versions(res, story, prompts, llm, "analyst_2", "version_2", a.get("label_batch", 20))
        analyze_rewrites(res, story, prompts, llm)
        analyze_echo(res, story)
        analyze_return(res)
    apply_null(results)
    for res in results:
        res["summary"] = summarize(res, story)
    return results
