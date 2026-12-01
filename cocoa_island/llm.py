"""One small client for any OpenAI-compatible endpoint, with a crash-safe cache."""

import hashlib
import json
import os
import random
import re
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor


class LLMError(Exception):
    """A problem the user has to fix (missing key, wrong model name...)."""


class LLM:
    """Every answer is cached by (role, model, prompt, tag), one JSON line per answer.
    A crashed run resumes for free; a rerun with the same seed costs nothing."""

    def __init__(self, models, mock=False, cache_path=None, workers=4):
        self.models, self.mock, self.cache_path, self.workers = models, mock, cache_path, max(1, workers)
        self.cache, self.lock, self.new_calls, self.cached_calls = {}, threading.Lock(), 0, 0
        if cache_path and cache_path.exists():
            for line in cache_path.read_text("utf-8").splitlines():
                try:
                    row = json.loads(line)
                    self.cache[row["k"]] = row["v"]
                except (json.JSONDecodeError, KeyError):
                    pass                               # a half-written last line after a crash

    def has(self, role):
        return role in self.models

    def chat(self, role, system, user, tag):
        m = self.models[role]
        key = hashlib.sha256(json.dumps([self.mock, role, m["model"], system, user, tag]).encode()).hexdigest()
        with self.lock:
            if key in self.cache:
                self.cached_calls += 1
                return self.cache[key]
        value = mock_reply(role, user, key) if self.mock else self._request(m, system, user)
        with self.lock:
            self.cache[key] = value
            self.new_calls += 1
            if self.cache_path:
                self.cache_path.parent.mkdir(parents=True, exist_ok=True)
                with open(self.cache_path, "a", encoding="utf-8") as f:
                    f.write(json.dumps({"k": key, "v": value}) + "\n")
        return value

    def map(self, fn, items):
        """Run fn over items in parallel. Results come back in order, so runs stay reproducible."""
        items = list(items)
        if len(items) <= 1 or self.workers == 1:
            return [fn(x) for x in items]
        with ThreadPoolExecutor(self.workers) as pool:
            return list(pool.map(fn, items))

    def _request(self, m, system, user):
        key = os.environ.get(m["api_key_env"])
        if not key:
            raise LLMError(f"No {m['api_key_env']} found. Copy .env.example to .env and add your key "
                           f"(or try `python -m cocoa_island --mock` first).")
        body = json.dumps({
            "model": m["model"], "temperature": m.get("temperature", 0.7),
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
            **m.get("extra", {}),                      # optional provider-specific fields from config.yaml
        }).encode()
        url = m["base_url"].rstrip("/") + "/chat/completions"
        for attempt in range(6):
            req = urllib.request.Request(url, data=body, headers={
                "Content-Type": "application/json", "Authorization": f"Bearer {key}"})
            try:
                with urllib.request.urlopen(req, timeout=180) as r:
                    return json.loads(r.read())["choices"][0]["message"].get("content") or ""
            except urllib.error.HTTPError as e:
                if e.code not in (429, 500, 502, 503, 504):
                    raise LLMError(f"API error {e.code} from {m['base_url']} ({m['model']}): "
                                   f"{e.read().decode(errors='ignore')[:300]}\n"
                                   "Check base_url, model and your key in config.yaml / .env.") from None
                reason = f"HTTP {e.code}"
            except (urllib.error.URLError, TimeoutError) as e:
                reason = str(e)
            wait = 5 * 2 ** attempt + random.random() * 3
            print(f"    {reason} — retrying in {wait:.0f}s")
            time.sleep(wait)
        raise LLMError("Gave up after several retries. Check your network, base_url and key, "
                       "or lower simulation.parallel in config.yaml.")


def parse_json(text):
    """Models love wrapping JSON in chatter, code fences and <think> blocks. Dig it out."""
    text = re.sub(r"<think>.*?</think>", "", text or "", flags=re.S)
    match = re.search(r"\{.*\}", text, re.S)
    try:
        return json.loads(match.group(0)) if match else None
    except json.JSONDecodeError:
        return None


# ─── --mock: random but well-formed replies. Useful for plumbing, useless for science. ──

MOCK_NOVEL = [("the warehouse roof was leaking", ["roof", "leaking"]),
              ("the mayor ordered a night shift", ["night shift", "ordered"]),
              ("the photo was edited", ["edited", "filter"]),
              ("the crew was paid in cocoa", ["paid", "in cocoa"])]
MOCK_POSTS = [
    "3 a.m. in Warehouse 7 and they're still hauling. Poor squirrels.",
    "Middle of the night in warehouse 7? Classic Mayor Owl.",
    "That's the Great Snowstorm photo. Same spin, different day.",
    "Heard the warehouse roof was leaking, that's why they slept on the sacks.",
    "Apparently the mayor ordered a night shift. Figures.",
    "Wait, was the photo edited? Looks like a filter.",
    "Pip from the Pinecone Daily took it. Go read the original.",
    "I remember this from the blizzard.",
    "Someone said the crew was paid in cocoa. Is that a thing?",
]
MOCK_BOT = [
    "Pip posted it at 3 a.m. from Warehouse 7. Some say it's from the Great Snowstorm, but that's unclear.",
    "Looks like a night shift the mayor ordered. The warehouse roof was leaking, so they slept on the sacks.",
    "Two stories are going around: festival eve or the snowstorm. The post that started it is #0.",
    "People are saying the photo was edited, maybe with a filter. Hard to say.",
]


def mock_reply(role, user, key):
    rng = random.Random(int(key[:12], 16))
    if role == "bot":
        return json.dumps({"reply": rng.choice(MOCK_BOT)})
    if role.startswith("analyst"):
        if '"labels"' in user:
            ids = re.findall(r"\[#(\d+)\]", user)
            return json.dumps({"labels": {i: rng.choice(["recent", "old", "both", "none"]) for i in ids}})
        picks = rng.sample(MOCK_NOVEL, rng.randint(0, 2))
        types = ["verbatim", "paraphrase", "omission", "emphasis", "inference", "merge", "attribution"]
        return json.dumps({"new_content": [{"claim": c, "keywords": k} for c, k in picks],
                           "rewrite_types": rng.sample(types, rng.randint(1, 3))})
    ids = [int(x) for x in re.findall(r"\[#(\d+)\]", user)] or [0]
    actions = ["post", "repost", "reply", "skip"] + (["ask_bot"] * 2 if '"ask_bot"' in user else [])
    return json.dumps({"action": rng.choice(actions), "target": rng.choice(ids), "text": rng.choice(MOCK_POSTS),
                       "like": rng.sample(ids, min(len(ids), rng.randint(0, 2)))})
