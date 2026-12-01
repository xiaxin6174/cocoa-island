"""The island: fifty islanders, one public feed, and (in some worlds) a bot."""

import random

from .llm import parse_json
from .textutil import fill, mentions


# ─── Islanders ──────────────────────────────────────────────────────────────────

def make_islanders(story, seed, reserved=()):
    """Same seed, same island: every world gets the exact same population."""
    rng = random.Random(seed)
    people = [dict(n) for n in story["named_islanders"]]
    taken = {p["name"] for p in people} | set(reserved)
    names = [n for n in story["names"] if n not in taken]
    need = sum(spec["count"] for spec in story["parties"].values())
    if need > len(names):
        raise SystemExit(f"story.yaml has {len(names)} free names but the parties need {need}. Add names.")
    rng.shuffle(names)
    for party, spec in story["parties"].items():
        for _ in range(spec["count"]):
            people.append({"name": names.pop(), "species": rng.choice(story["species"]),
                           "party": party, "persona": rng.choice(story["traits"])})
    for p in people:
        p.update(stance=story["parties"][p["party"]]["stance"], memory=[])
    return people


def responder_for(story, world):
    """Who answers tags in this world: the AI bot, its non-AI stand-in, or nobody."""
    if not world.get("bot"):
        return None
    identity = world.get("identity", "ai")
    src = story["bot"] if identity == "ai" else story["stand_in"]
    return {"name": src["name"], "about": src["about"], "identity": identity}


def reserved_names(story):
    return [x["name"] for x in (story.get("bot"), story.get("stand_in")) if x]


# ─── Rendering posts as text ────────────────────────────────────────────────────

def author_label(p):
    return p["author"] + (" (AI bot)" if p.get("shown_as_ai") else "")


def short(text, n=80):
    return text if len(text) <= n else text[: n - 1].rstrip() + "…"


def render(posts, p, quote=True, context=False):
    """How a post looks to a model. context=True adds the parent of a reply (for coding)."""
    who = f"[#{p['id']}] {author_label(p)}"
    if p["kind"] == "repost" and quote and p["quote_of"] is not None:
        q = posts[p["quote_of"]]
        return f"{who} reposted #{q['id']}: {p['text']}  // {author_label(q)}: {q['text']}"
    if p["reply_to"] is not None:
        tail = ""
        if context:
            parent = posts[p["reply_to"]]
            tail = f" ({author_label(parent)}: {short(parent['text'])})"
        return f"{who} replying to #{p['reply_to']}{tail}: {p['text']}"
    return f"{who}: {p['text']}"


# ─── A world ────────────────────────────────────────────────────────────────────

class World:
    def __init__(self, story, sim, world, prompts, llm, replicate):
        self.story, self.sim, self.w, self.P, self.llm, self.rep = story, sim, world, prompts, llm, replicate
        self.seed = sim["random_seed"] + 1000 * replicate
        self.resp = responder_for(story, world)
        self.people = make_islanders(story, self.seed, reserved_names(story))
        self.by_name = {p["name"]: p for p in self.people}
        self.logon = random.Random(self.seed + 1)        # identical log-on schedule in every world
        self.posts, self.bot_calls, self.feeds, self.unanswered = [], [], {}, []
        for sp in story["seed_posts"]:
            self.add_post(0, sp["author"], "seed", sp["text"], reply_to=sp.get("reply_to"), likes=sp.get("likes", 0))

    # ── posts and the feed ──
    def add_post(self, rnd, author, kind, text, reply_to=None, quote_of=None, likes=0):
        is_bot = self.resp is not None and author == self.resp["name"]
        p = {"id": len(self.posts), "round": rnd, "author": author,
             "party": self.by_name[author]["party"] if author in self.by_name else ("bot" if is_bot else "—"),
             "kind": kind, "text": (text or "").strip()[:400], "reply_to": reply_to, "quote_of": quote_of,
             "likes": likes, "reposts": 0, "replies": 0,
             "is_bot": is_bot, "shown_as_ai": is_bot and self.resp["identity"] == "ai"}
        self.posts.append(p)
        if quote_of is not None:
            self.posts[quote_of]["reposts"] += 1
        if reply_to is not None:
            self.posts[reply_to]["replies"] += 1
        return p

    @staticmethod
    def heat(p):
        return p["likes"] + 2 * p["reposts"] + p["replies"]

    def feed_ids(self):
        hot = sorted(self.posts, key=lambda p: (-self.heat(p), p["id"]))[: self.sim["feed_popular"]]
        new = [p for p in reversed(self.posts) if p not in hot][: self.sim["feed_recent"]]
        return [p["id"] for p in hot + new]

    def feed_text(self, ids):
        count = lambda k, one, many: f"{k} {one if k == 1 else many}"
        return "\n".join(
            f"{render(self.posts, self.posts[i])}  ({count(self.posts[i]['likes'], 'like', 'likes')}, "
            f"{count(self.posts[i]['reposts'], 'repost', 'reposts')}, {count(self.posts[i]['replies'], 'reply', 'replies')})"
            for i in ids)

    # ── islanders ──
    def islander_prompt(self, me, rnd, feed):
        P, s, r = self.P["islander"], self.story, self.resp
        line = fill(P["responder_line"][r["identity"]], platform=s["platform"], responder=r["name"],
                    responder_about=r["about"]) if r else ""
        system = fill(P["system"], background=s["background"].strip(), name=me["name"], species=me["species"],
                      party=me["party"], persona=me["persona"], stance=me["stance"], responder_line=line)
        handle = r["name"] if r else ""
        options = "\n".join("  " + f'"{k}"'.ljust(10) + " — " + fill(v, responder=handle)
                            for k, v in P["actions"].items() if k != "ask_bot" or r)
        memory = ("Your recent posts:\n" + "\n".join(me["memory"][-2:]) + "\n\n") if me["memory"] else ""
        return system, fill(P["user"], round=rnd, feed=feed, memory=memory, options=options)

    def islander_decide(self, me, rnd, feed):
        system, user = self.islander_prompt(me, rnd, feed)
        raw = self.llm.chat("islanders", system, user, f"{self.w['id']}|{self.rep}|{rnd}|{me['name']}")
        return parse_json(raw) or {}

    def apply(self, me, rnd, out, n_visible, visible):
        """Turn one islander's decision into posts and likes. Everyone acted on the same snapshot."""
        def as_id(x):
            try:
                x = int(x)
                return x if 0 <= x < n_visible else None
            except (TypeError, ValueError):
                return None

        for i in {as_id(x) for x in (out.get("like") or [])[:2] if as_id(x) in visible}:
            self.posts[i]["likes"] += 1
        action, text, target = out.get("action", "skip"), str(out.get("text") or "").strip(), as_id(out.get("target"))
        if action not in ("post", "repost", "reply", "ask_bot") or not text:
            return None
        if action == "ask_bot" and not self.resp:
            action = "post"
        if action in ("repost", "reply", "ask_bot") and target is None:
            action = "post"
        if action == "repost":
            p = self.add_post(rnd, me["name"], "repost", text, quote_of=target)
        elif action == "reply":
            p = self.add_post(rnd, me["name"], "reply", text, reply_to=target)
        elif action == "ask_bot":
            handle = f"@{self.resp['name']}"
            p = self.add_post(rnd, me["name"], "ask", text if handle.lower() in text.lower() else f"{handle} {text}",
                              reply_to=target)
        else:
            p = self.add_post(rnd, me["name"], "post", text)
        me["memory"].append(render(self.posts, p, quote=False))
        return p

    # ── the bot ──
    def material(self, extra=()):
        """What the bot gets to read. evidence_scope is the knob."""
        scope = self.w.get("evidence_scope", "popular")
        pool = [p for p in self.posts if any(mentions(p["text"], k) for k in self.story["topic_keywords"])]
        if scope == "popular":
            picked = sorted(pool, key=lambda p: (-self.heat(p), p["id"]))[:8]
        else:  # search / archive: the oldest few (where originals live) plus the latest
            picked = pool[:3] + pool[3:][-9:]
        picked = sorted({p["id"]: p for p in picked + [p for p in extra if p]}.values(), key=lambda p: p["id"])
        return picked, (self.story["archive"].strip() if scope == "archive" else None)

    def bot_job(self, rnd, kind, ask=None):
        P, s, r = self.P["responder"], self.story, self.resp
        parent = self.posts[ask["reply_to"]] if ask and ask["reply_to"] is not None else None
        seen, archive = self.material(extra=[ask, parent] if ask else [])
        seen = [p for p in seen if not ask or p["id"] != ask["id"]]
        system = fill(P["system"], name=r["name"], about=r["about"],
                      task=fill(P["task"][kind], platform=s["platform"]),
                      style=P["style"][self.w.get("answer_style", "brief")])
        asked = ""
        if ask:
            asked = f"You were tagged in: {render(self.posts, ask)}\n"
            if parent:
                asked += f"Under this post: {render(self.posts, parent)}\n"
        material = "\n".join(render(self.posts, p) for p in seen) + (f"\n[Archive] {archive}" if archive else "")
        tag = f"{self.w['id']}|{self.rep}|{rnd}|bot|{kind}|{ask['id'] if ask else rnd}"
        return {"kind": kind, "ask": ask, "seen": [p["id"] for p in seen], "archive": bool(archive),
                "system": system, "user": fill(P["user"], asked=asked, material=material), "tag": tag}

    def bot_post(self, rnd, job, raw):
        reply = str((parse_json(raw) or {}).get("reply") or "").strip() or "I don't have enough to go on yet."
        ask = job["ask"]
        post = self.add_post(rnd, self.resp["name"], "bot_" + job["kind"], reply, reply_to=ask["id"] if ask else None)
        self.bot_calls.append({"i": len(self.bot_calls), "round": rnd, "kind": job["kind"],
                               "asker": ask["author"] if ask else None, "ask_post": ask["id"] if ask else None,
                               "input_ids": job["seen"], "used_archive": job["archive"],
                               "post_id": post["id"], "text": reply})

    def bot_turn(self, rnd, jobs):
        raws = self.llm.map(lambda j: self.llm.chat("bot", j["system"], j["user"], j["tag"]), jobs)
        for job, raw in zip(jobs, raws):
            self.bot_post(rnd, job, raw)

    # ── a round ──
    def run(self, rounds):
        cap, every = self.sim["max_bot_answers_per_round"], self.w.get("roundup_every", 3)
        for rnd in range(1, rounds + 1):
            online = [p for p in self.people if self.logon.random() < self.sim["activation_prob"]]
            # Everyone who logs on this round sees the same snapshot, then acts at once.
            ids = self.feed_ids()
            self.feeds[rnd] = ids
            feed, n_visible, visible = self.feed_text(ids), len(self.posts), set(ids)
            outs = self.llm.map(lambda me: self.islander_decide(me, rnd, feed), online)
            new = [self.apply(me, rnd, out, n_visible, visible) for me, out in zip(online, outs)]
            asks = [p for p in new if p and p["kind"] == "ask"]
            self.unanswered += [a["id"] for a in asks[cap:]]
            if self.resp:
                self.bot_turn(rnd, [self.bot_job(rnd, "answer", a) for a in asks[:cap]])
                if self.w.get("presence") == "on_tag_and_roundup" and rnd % every == 0:
                    self.bot_turn(rnd, [self.bot_job(rnd, "roundup")])
            tag_note = f" · {min(len(asks), cap)} @{self.resp['name']}" if self.resp else ""
            print(f"  {self.w['id']} · round {rnd:>2}/{rounds} · {len(online):>2} online{tag_note} · "
                  f"{self.llm.new_calls} calls so far")

    def result(self, rounds):
        keep = ("name", "species", "party", "persona")
        return {"world": self.w, "replicate": self.rep, "seed": self.seed, "rounds": rounds,
                "responder": self.resp, "posts": self.posts, "bot_calls": self.bot_calls,
                "feeds": self.feeds, "unanswered": self.unanswered,
                "islanders": [{k: p[k] for k in keep} for p in self.people]}
