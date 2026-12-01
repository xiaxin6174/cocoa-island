"""Tidy CSVs for R / Stata / pandas, and a spot-check sheet for human coders."""

import csv
import json
import random


def clean(res):
    """Drop private working fields before saving."""
    return {k: v for k, v in res.items() if not k.startswith("_")}


def write_csv(path, rows, fields):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow({k: (json.dumps(v) if isinstance(v, (list, dict)) else v) for k, v in r.items()})


def flatten(prefix, value, out):
    if isinstance(value, dict):
        for k, v in value.items():
            flatten(f"{prefix}.{k}" if prefix else str(k), v, out)
    elif not isinstance(value, list):
        out[prefix] = value


def export(results, out_dir, seed=0):
    out_dir.mkdir(parents=True, exist_ok=True)
    posts, bot, claims, summary, sheet = [], [], [], [], []
    for res in results:
        base = {"world": res["world"]["id"], "run": res["replicate"] + 1}
        for p in res["posts"]:
            posts.append({**base, **p})
        for c in res["bot_calls"]:
            r = c.get("return", {})
            bot.append({**base, **c, "read_ids": c["input_ids"], "new_claims": len(c.get("claims", [])),
                        "return_direct": len(r.get("direct", [])), "return_via_islanders": len(r.get("via_islanders", [])),
                        "return_uncredited": len(r.get("uncredited", [])), "return_share": r.get("share")})
        for c in res.get("claims", []):
            claims.append({**base, **c, "echo_posts": len(c["echo"]), "echo_islanders": len({e["author"] for e in c["echo"]}),
                           "echo_not_crediting_bot": sum(not e["credits_bot"] for e in c["echo"]) if c["source"] == "bot" else None})
        flat = {}
        flatten("", {k: v for k, v in res.get("summary", {}).items() if k != "curve"}, flat)
        summary += [{**base, "metric": k, "value": v} for k, v in flat.items()]

        # spot-check sheet: a random sample of model-coded items, with an empty column for you
        rng = random.Random(seed + res["replicate"])
        coded = [p for p in res["posts"] if p["kind"] != "seed"]
        for p in rng.sample(coded, min(15, len(coded))):
            sheet.append({**base, "item": "version label", "post_id": p["id"], "text": p["text"],
                          "model_label": p.get("version"), "model_label_2": p.get("version_2", ""), "your_label": ""})
        cl = res.get("claims", [])
        for c in rng.sample(cl, min(10, len(cl))):
            sheet.append({**base, "item": f"new content ({c['source']})", "post_id": c["origin"],
                          "text": res["posts"][c["origin"]]["text"], "model_label": c["claim"],
                          "model_label_2": ", ".join(c["keywords"]), "your_label": ""})

    write_csv(out_dir / "posts.csv", posts, ["world", "run", "id", "round", "author", "party", "kind", "is_bot",
                                             "shown_as_ai", "reply_to", "quote_of", "likes", "reposts", "replies",
                                             "version", "version_2", "text"])
    write_csv(out_dir / "bot_posts.csv", bot, ["world", "run", "i", "round", "kind", "asker", "ask_post", "post_id",
                                               "read_ids", "used_archive", "rewrite_types", "new_claims", "return_direct",
                                               "return_via_islanders", "return_uncredited", "return_share", "text"])
    write_csv(out_dir / "claims.csv", claims, ["world", "run", "id", "source", "origin", "author", "round", "claim",
                                               "keywords", "keywords_raw", "trackable", "echo_posts", "echo_islanders",
                                               "echo_not_crediting_bot", "w0_posts", "laundered_after"])
    write_csv(out_dir / "summary.csv", summary, ["world", "run", "metric", "value"])
    write_csv(out_dir / "spotcheck.csv", sheet, ["world", "run", "item", "post_id", "text", "model_label",
                                                 "model_label_2", "your_label"])
