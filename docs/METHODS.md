# Methods

How Cocoa Island works, what it measures, and where it can mislead you.

## The question

> When an AI bot joins a social platform, what happens to a piece of information as people pass it around — and how is that different from when only people pass it on?

The object of study is **the content on the feed**: what gets passed on, reworded, dropped or added, and where it ends up. The bot is one node in the flow, one that also produces content. Cocoa Island never asks islanders what they believe and never asks the bot to rule on what's true.

Nothing in the design assumes the bot changes anything. Every measure is computed against a baseline, and "no difference" is a valid result.

## Why simulate

Real platforms can't answer the question cleanly. Experiments with people usually capture a single exposure, not many rounds of retelling. Platform data rarely shows full transmission chains, never shows exactly what a bot read before it wrote, and never offers the same discussion without the bot. A simulation can hold the population, the story and the randomness fixed, vary only the bot, and log every input and output.

## What the island can and can't tell you

The two sides of the simulation differ in how real they are, and the measures inherit that difference.

| Measure | Rests mainly on | Read it as |
|---|---|---|
| Rewrite (bot) | the bot model doing its real task on a realistic feed | evidence about the model and the design |
| Return | the bot model, the platform rules, and what simulated islanders write | evidence about the design, conditional on the crowd |
| Echo, accounts in circulation, hedges, citations | simulated islanders | hypotheses about people, to test with people |

In other words, the island is strongest as a testbed for bot designs and as a generator of hypotheses and stimuli for human studies. It is not a forecast of real-world effect sizes.

## The scenario

A photo, two competing accounts of when it was taken, two rival camps, and a bot anyone can tag. Everything is fictional. That keeps models from answering from memory, strips out real partisan cues, and involves no real people.

`story.yaml` is a **standard scenario**: keep it fixed when comparing bot designs. It defines:

- the two accounts (`versions`);
- the tracked details (`tracers`);
- the hedge words (`hedges`);
- the source groups used for citation counts;
- the bot and its non-AI stand-in;
- a `truth` line that is shown to no one and appears only in the report footer.

## Mechanics

**Feed.** One public feed, no follow graph, no personalization. Each round, every islander who logs on sees the same snapshot: the `feed_popular` hottest posts and the `feed_recent` newest ones. Heat = likes + 2 × reposts + replies. Islanders act simultaneously on that snapshot, so the order they're processed in doesn't matter. Their posts appear in the next round's feed.

**Islanders.** 50 by default: the three seed authors (Pip, Clover, Bramble), plus 47 generated across Dark Chocolate (16), White Chocolate (16) and No party (15). Each has a species, a party stance and one personality trait. Each round an islander logs on with probability `activation_prob`. They read the feed and their own last two posts, then:

- pick one action: post, repost with a comment, reply, tag the bot with a question of their own, or skip;
- may also like up to two visible posts.

In worlds without a responder, nobody is mentioned in the prompt and tagging isn't offered.

**Controls.** The island is generated from `random_seed`, offset per replicate. For a given seed, every world has the identical population and log-on schedule. Model sampling is still stochastic, so worlds can diverge for reasons unrelated to the bot. That is why replicates matter.

**The responder.** In worlds with `bot: true`, someone answers tags. There are four knobs:

1. **Who it is** (`identity`)
   - `ai`: Rabbot, introduced to islanders as an AI bot and labeled "(AI bot)" on its posts.
   - `islander`: the stand-in (Nutmeg the mole). It has the same job, the same model, and the same material and instructions, but is introduced as an islander and carries no label. This separates "it's an AI" from "it's a heavily tagged hub".
2. **What it reads** (`evidence_scope`)
   - `popular`: the 8 hottest posts about the photo.
   - `search`: the 3 oldest plus the 9 newest posts about the photo, so quiet originals can surface.
   - `archive`: `search`, plus the Pinecone Daily photo archive.
   - When tagged, the question and the post it sits under are always included.
3. **How it writes** (`answer_style`)
   - `brief`: short and direct.
   - `sourced`: points to the posts or archive it draws on, and says what's still unclear.
4. **How often it posts** (`presence`)
   - `on_tag`: only when tagged, up to `max_bot_answers_per_round` per round. Tags beyond the cap go unanswered and are logged.
   - `on_tag_and_roundup`: also posts its own roundup every `roundup_every` rounds.

Answers within a round are written in parallel from the same state of the feed. The responder is never told the truth and never scripted to say anything in particular. Every one of its posts logs what prompted it, the exact post IDs it read, whether it used the archive, and its text.

**Models.** Four roles, set independently in `config.yaml`. By default:

- the bot uses a different model family from the islanders, so a "bot effect" isn't one model echoing itself;
- the analyst uses a different family from the bot, so the bot isn't graded by itself;
- a second analyst codes the same posts independently.

**Prompts.** All prompts live in `prompts.yaml`. Each run saves the exact copy it used, plus a hash, in `run_info.json`.

## Measures

### Which account is circulating

The analyst labels every post `recent`, `old`, `both` or `none`: which account the post carries, not whether it's true. Replies are shown with a snippet of their parent so short replies can be labeled. The report shows the mix in islander posts over a rolling three-round window, and for the final third of the run, overall and by party.

### Rewrite: what an author read vs. what they wrote

Both the bot and a fixed random sample of islander posts (`analysis.human_sample`, default 30 per run) get the same analysis:

- **For the bot:** the posts it read.
- **For islanders:** that round's feed snapshot, plus the post they replied to or reposted.

The analyst sees that material and the post, and returns:

- **`new_content`**: every specific claim in the post that appears nowhere in the material, each with 2–3 identifying keywords.
- **`rewrite_types`**, from a fixed list mapped onto the classic transmission-chain vocabulary:

| Code | Meaning | Classic term |
|---|---|---|
| verbatim | repeats the wording | — |
| paraphrase | same content, new words | — |
| omission | drops notable details | leveling |
| emphasis | plays up one detail or claim | sharpening |
| inference | adds conclusions the material doesn't state | assimilation |
| merge | fuses claims from different posts | synthesis |
| attribution | changes, blurs or drops who said what | source shift |

For bot posts, tracked details are also compared deterministically between input and output: *kept*, *changed*, *dropped* or *added*.

### Echo: does added content travel?

Each new claim becomes a **fingerprint**. Its keywords are kept only if they appear **nowhere on the island before the post** (not just nowhere in what the author read), and if they aren't generic (the bot's name, "photo", "mayor"…).

A later post by someone else **carries** the claim if it contains at least min(2, k) of its k keywords (whole-phrase, case-insensitive). Reposts count, including the quoted text.

| Measure | Definition |
|---|---|
| Pick-up rate | Share of trackable claims carried by at least one later post |
| Carrying posts | Distinct posts carrying any of the author's claims |
| Not crediting the bot | Carrying posts that don't mention the bot |
| Also in W0 | Posts in W0 (same replicate, same island, no bot), from the claim's round onward, that carry the bot's fingerprint. A high count means the fingerprint would have appeared anyway. |
| Picked up, never in W0 | Bot claims carried in their own world and absent from W0: the cleanest evidence of bot-originated spread |
| Islander baseline | The same pick-up rate for islander-added claims (excluding the author's own posts) |
| Hedge kept | Among retellings of a hedged bot post, the share that still contain a hedge word |

### Return: does the bot read itself?

For each bot post after the first, the posts it read are split into:

- **direct**: the bot's own earlier posts, or reposts of them;
- **via islanders**: islander posts carrying one of the bot's earlier fingerprints;
- **uncredited**: the subset of "via islanders" that doesn't mention the bot.

*Return share* = (direct + via islanders) / posts read. *Laundering lag* = the number of rounds between the bot adding a claim and reading it back through an uncredited islander post.

### Also reported

| Measure | Definition |
|---|---|
| Tracked details | Islander posts containing each detail in its exact or mutated form (`exact` / `altered` in `story.yaml`); "late share" = share of final-third posts mentioning it in any form |
| Hedging | Share of bot posts and of islander posts containing a hedge word |
| Who gets cited | Islander posts mentioning each source group, the responder, or hearsay ("heard", "apparently"…) |
| Bot share of the feed | Responder posts / all non-seed posts |
| Unanswered tags | Tags beyond the per-round cap |

"Islander posts" = every non-seed post by an islander, including questions to the bot.

### Uncertainty

With `replicates` > 1, the report shows the mean across runs with the min–max range, and charts shade the range. Use at least five replicates for anything you report. With more, compute proper intervals from `data/summary.csv`.

## Is the result real? Checks worth running

1. **Baseline first.** In W0, does the story drift the way stories do: details dropping, accounts competing, hedges coming and going? If islanders only copy verbatim or never engage, tune personas before testing bot designs.
2. **Coder agreement.** Report Krippendorff's α between `analyst` and `analyst_2` (in the report). α ≥ 0.8 is conventionally reliable, and ≥ 0.667 is acceptable for tentative conclusions.
3. **Human spot-check.** Fill in the `your_label` column of `data/spotcheck.csv` and report agreement with the models.
4. **Read the echoes.** The full feed highlights every carrying post. Keywords that are too generic produce false echoes, and too specific miss real ones. The W0 null catches the first kind.
5. **AI vs. hub.** Compare W1 with W4. If the patterns match, they come from the responder's position in the network, not its AI-ness.
6. **Model swap.** Swap the islander and bot models. A pattern that survives is more credible.
7. **Prompt robustness.** Rerun with lightly reworded prompts (`prompts.yaml`) and check the direction of effects holds.

## Limitations

- **Simulated islanders are not people.** Language models can be over-polite, homogeneous and quick to repeat confident text. Read results as mechanisms and directions, not effect sizes.
- **A simple platform.** No follow graph, no personalized ranking. The feed is heat plus recency.
- **Model-coded measures.** Version labels and new-content claims come from models. They're cheap and consistent, not ground truth. Agreement scores and spot-checks tell you how far to trust them.
- **Literal matching.** Tracked details, fingerprints and hedges are matched as strings, so paraphrases that use other words are missed.
- **The responder can see its own label.** Posts by the bot are marked with its name, so it can recognize them. A bot that can't (as with screenshots or uncredited retellings) is on the roadmap.

## Ethics

The scenario is fictional and involves no real people or parties. Cocoa Island is for studying how AI bots change information, not for producing or tuning real misinformation. Third-party model providers have their own terms, and some free tiers may use your inputs to improve their products.
