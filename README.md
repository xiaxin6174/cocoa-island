<div align="center">

# 🍫 Cocoa Island

**Fifty animals pass a story around. Then an AI bot joins in.**<br>
Same story, same crowd — once without the bot, once with it. Compare what the story turns into.

[![tests](https://github.com/xiaxin6174/cocoa-island/actions/workflows/ci.yml/badge.svg)](https://github.com/xiaxin6174/cocoa-island/actions/workflows/ci.yml)
![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-3776ab)
![License: MIT](https://img.shields.io/badge/license-MIT-green)
![Models: any OpenAI-compatible API](https://img.shields.io/badge/models-any%20OpenAI--compatible%20API-orange)

[What it's for](#what-its-for) · [Quickstart](#quickstart) · [How it works](#how-it-works) · [What you get](#what-you-get) · [Your own experiment](#run-your-own-experiment) · [Methods](docs/METHODS.md)

![Cocoa Island: a map of the island, its two party quarters, the Square, the newspaper and Rabbot the AI bot](docs/images/cocoa-island.svg)

</div>

## What is this?

Cocoa Island is a tiny social network where every account is run by a language model.

- 🦔 **The islanders.** Fifty animals: a hedgehog with a camera, a badger who never backs down, a squirrel who shares after reading only the headline. Each has a party, a personality and a feed to scroll.
- 🐰 **Rabbot.** An AI bot that lives on the platform. Tag it under a post and it reads the feed and answers in public, the way AI bots now do on real social media.
- 🔌 **The models.** Wire everyone up to whatever you like: DeepSeek, Zhipu GLM, a local model through Ollama, anything that speaks the OpenAI API.

Drop one story into the feed and let the island talk. Then the fun part: the island runs as **five parallel worlds**, with the same animals, the same personalities and the same moment each one logs on.

- 🚫 **One world has no bot at all.**
- 🐰 **Three have Rabbot, built a little differently each time.** It reads different things, writes differently, or shows up more often.
- 🙋 **In the last, Rabbot's job goes to an ordinary islander,** so you can tell whether it's the AI that matters or just the attention.

When the run is over, an analyst model reads every log and lines the worlds up side by side:

- ✏️ What did Rabbot change when it retold the story?
- 📣 Did the island pick up its words?
- 🔁 Did those words find their way back to Rabbot, with nobody remembering where they came from?

All of it is built around one question:

> **When an AI bot joins a social platform, what happens to a piece of information as people pass it around — and how is that different from when only people pass it on?**

The bot might distort the story, steady it, or make no difference at all. The island runs every version and shows you the difference, whatever it turns out to be.

## The story

On the eve of the Cocoa Festival, Mayor Owl (Dark Chocolate Party) has a crew of squirrel volunteers haul cocoa beans all night. Pip, a photographer for *The Pinecone Daily*, posts a photo of them asleep on the sacks: **"3 a.m., Warehouse 7."**

Clover the lamb (White Chocolate) reposts it to roast the mayor. Bramble the badger (Dark Chocolate) offers a different account: **"That's an old photo from the Great Snowstorm three years ago."**

One photo, two accounts of it, a few specific details to track, and two rival camps. Then it's over to the island.

## Meet the islanders

| Who | How many | Leaning |
|---|---|---|
| Pip, Clover, Bramble | 3 | the photographer, the critic, the badger with the other account |
| Dark Chocolate Party | 16 | back Mayor Owl; think the other side spins everything |
| White Chocolate Party | 16 | think the mayor takes everyone for granted |
| No party | 15 | go with whoever makes more sense — or is more fun |

Everyone besides the named three is generated: a name, a species (sixteen kinds), a party, and one personality trait (*fact-checks everything*, *shares after reading the headline*, *fluent in sarcasm*, *never misses a pile-on*…).

The island grows from a random seed. Same seed, same island: every world gets the identical cast and log-on schedule, so the bot is the only thing that differs.

## Try it in 30 seconds

```bash
git clone https://github.com/xiaxin6174/cocoa-island.git && cd cocoa-island
pip install -r requirements.txt
python -m cocoa_island --mock
```

Open `runs/<timestamp>/report.html`. The dry run needs no API key and costs nothing; its posts are random filler, so it shows you the machinery, not results. For the real thing, see [Quickstart](#quickstart).

## Why it's worth simulating

Information has always changed as it moves from person to person. Details drop out, some get louder, sources blur. Psychologists have watched this happen in retelling chains for a century.

Now there's a new link in the chain. Someone tags an AI bot under a post; the bot reads the feed and replies in public; its reply becomes part of the feed, retold by people and read again by the bot the next time someone asks. The bot isn't a pipe. It writes.

On a real platform you can't study that cleanly. You never see the same conversation without the bot, you can't see exactly what the bot read before it wrote, and you can't change how it works. On the island you can do all three.

## What it's for

Think of the island as a **wind tunnel for AI bots on social platforms**: a controlled space to see what a bot design does to the information around it, before anyone meets that bot in the wild.

The two halves of the island aren't equally real, and that decides what it's good for.

- **The bot is real.** It's an actual language model doing the actual job: reading a crowded, contradictory feed and answering in public. What it does to that feed is a finding about the model.
- **The crowd is an approximation.** These are language models playing people. What the crowd does with the bot's words is a hypothesis about people.

So the island is built for:

- **Auditing bot designs.** Swap the model, what it reads, how it writes, how often it posts. Measure how each version retells the feed and how quickly it starts reading itself, side by side on the same island.
- **Generating hypotheses for studies with people.** Mechanisms that surface here become concrete, testable predictions — for example, hedges dropping out in retelling, or credit drifting from the original source to the bot. The posts themselves make ready-made stimuli.
- **Teaching.** Transmission chains, source evaporation, circular reporting: change one knob, predict, run, compare. It's a classic lab exercise, updated for feeds with bots in them.
- **Borrowing the scaffolding.** The validation design carries over to other LLM simulations: a no-bot world, a human baseline, a non-AI control and two independent coders.

It isn't built to forecast real-world effect sizes, or to study persuasion and belief.

## What we watch

| | The question | How the island answers it |
|---|---|---|
| ✏️ **Rewrite** | What does the bot do to what it reads? | Every bot post is logged next to the exact posts it read. Line them up: what was kept, changed, dropped, added? |
| 📣 **Echo** | Does what the bot adds get picked up? | Anything the bot adds that existed nowhere on the island becomes a fingerprint. Follow it through later posts. |
| 🔁 **Return** | Does the bot end up reading itself? | How much of what the bot reads came from the bot — directly, or laundered through islanders who no longer say where they heard it? |

A number only means something next to another number, so each measure comes with a baseline:

- The bot's rewriting is compared with **how islanders rewrite**. A sample of their posts gets the same analysis.
- The bot's echo is compared with **how far islander-added content travels**. It is also checked against **W0, the same island with no bot**, where the bot's fingerprints have no business appearing.
- A **control world** gives the bot's exact job to an ordinary islander. That separates *"it's an AI"* from *"it's a busy account everyone tags"*.

And for every world, with or without the bot: which account of the story is circulating, what happened to its key details, whether hedges like *"some say"* survive retelling, and who gets cited.

## How it works

```mermaid
flowchart LR
    S["📸 Seed posts<br/>one photo, two accounts"] --> F
    subgraph island ["Cocoa Island"]
        F[("🗞️ The Square<br/>one public feed")]
        I["🦔 🦡 🐑 50 islanders<br/>post · repost · reply · like · tag"]
        B["🐰 Rabbot<br/>the AI bot"]
        F -- "4 hottest + 6 newest" --> I
        I -- "posts" --> F
        I -- "@Rabbot …" --> B
        F -- "what it reads" --> B
        B -- "public replies" --> F
    end
    F -. "after the run" .-> A["🔍 Analyst model<br/>rewrite · echo · return"]
```

Each round:

1. About a third of the islanders log on — the same ones in every world.
2. They all see the same snapshot of the feed: the **4 hottest** and **6 newest** posts. Heat = likes + 2 × reposts + replies.
3. Each makes one move: **post**, **repost with a comment**, **reply**, **tag @Rabbot** with a question of their own, or **scroll past**. Each can also like up to two posts.
4. Rabbot answers up to six tags in public. In some worlds it also posts its own roundup every few rounds. Whatever it writes enters the feed like any other post.

Twenty rounds by default. Afterwards an analyst model reads the logs, and a second model checks its work.

## The knobs

The story stays fixed. What changes is how the bot takes part — the same calls a platform makes when it ships one.

| Knob | Options | The question behind it |
|---|---|---|
| `evidence_scope` · what it reads | `popular` · `search` · `archive` | Does a bot that reads only the hottest posts retell the story differently from one that digs up the originals? |
| `answer_style` · how it writes | `brief` · `sourced` | Does citing sources and flagging what's unclear change how the bot's words travel and come back? |
| `presence` · how often it posts | `on_tag` · `on_tag_and_roundup` | When more of the feed is written by the bot, does the story end up somewhere else? |
| `identity` · who it is | `ai` · `islander` | Is it the AI, or just a busy account everyone tags? |

Five worlds ship by default:

| World | Who answers tags |
|---|---|
| **W0** | nobody — the baseline |
| **W1** | Rabbot reads the hot posts and answers briefly |
| **W2** | Rabbot searches every post plus the newspaper archive, and cites its sources |
| **W3** | like W1, and Rabbot also posts a roundup every 3 rounds |
| **W4** | like W1, but the answerer is Nutmeg the mole, introduced as an islander — the control |

## Quickstart

**1. Install.** Python 3.9+ and one dependency.

```bash
git clone https://github.com/xiaxin6174/cocoa-island.git && cd cocoa-island
pip install -r requirements.txt
```

**2. Dry run.** Checks that everything works. No keys, no cost.

```bash
python -m cocoa_island --mock
```

**3. Add your keys.** Copy `.env.example` to `.env` and paste in your API keys — by default one from Zhipu and one from DeepSeek. `.env` is gitignored. Keep it that way.

**4. Pilot.** Two worlds, five rounds. Open the report and check that W0 looks like a real conversation before you spend more.

```bash
python -m cocoa_island --worlds W0 W1 --rounds 5
```

**5. The full run.**

```bash
python -m cocoa_island                  # every world, 20 rounds
python -m cocoa_island --replicates 5   # five islands per world: do this before you believe anything
```

### Models

Any OpenAI-compatible endpoint works; set it per role in [`config.yaml`](config.yaml). The defaults deliberately mix model families, so no model ends up talking to itself or grading its own homework:

| Role | Default | Why |
|---|---|---|
| `islanders` | Zhipu GLM-4.7-Flash (free) | most of the calls |
| `bot` | DeepSeek | a different family from the islanders |
| `analyst` | Zhipu GLM-4.7-Flash | not the bot's family, so the bot isn't graded by itself |
| `analyst_2` | DeepSeek | an independent second coder, for agreement scores |

A full default run is roughly 2,500 model calls, mostly on the free model. Want it free and offline? Point every role at a local [Ollama](https://ollama.com) server. Calls run in parallel, and every answer is cached, so an interrupted run picks up where it stopped.

## What you get

```
runs/20261201-142503/
├── report.html          ← start here
├── data/
│   ├── posts.csv        every post, with its coded account
│   ├── bot_posts.csv    every bot post, what it read, what it added, how much was itself
│   ├── claims.csv       every added claim, its fingerprint, and where it went
│   ├── summary.csv      every measure, long format (R / Stata / pandas friendly)
│   └── spotcheck.csv    a random sample of model-coded items, with a blank column for you
├── sim/                 the raw simulation, one file per run
├── analysis.json
└── run_info.json        models, code version, and hashes of the config, story and prompts
```

The report is a single self-contained HTML file:

- **At a glance** — every world side by side
- **Accounts and details** — which version of the story is circulating, round by round, and what happened to each tracked detail
- **Rewrite, echo, return** — how the bot retells next to how islanders retell, where each bot addition went, how much of the bot's reading was itself
- **By party, by source** — who carried what, and who got the credit
- **Coding quality and logs** — agreement scores, every bot post next to what it read, and the full feed with the bot's fingerprints highlighted

<p align="center"><img src="docs/images/report-preview.png" width="760" alt="The top of a report: a dry-run banner and the at-a-glance table comparing five worlds"></p>
<p align="center"><sub>The top of a report from a dry run. The layout is real; the numbers are random filler.</sub></p>

Changed the analysis? Re-run it without re-simulating. Cached answers make this free:

```bash
python -m cocoa_island --analyze-only runs/20261201-142503
```

## Run your own experiment

Copy a world in [`config.yaml`](config.yaml) and change one thing:

```yaml
- id: W5
  name: Like W2, but also posts roundups
  bot: true
  evidence_scope: archive
  answer_style: sourced
  presence: on_tag_and_roundup
  roundup_every: 3
```

```bash
python -m cocoa_island --worlds W0 W5
```

Every prompt the models see lives in [`prompts.yaml`](prompts.yaml), and every run saves a copy. Edit the prompts if you like, but say so when you report results: prompts are part of the design.

Want a different story — a health scare, a disaster update, a product recall? Fork [`story.yaml`](story.yaml) and pass it with `--story`. Keep the shape: competing accounts, seed posts, tracked details, parties. You can rename the bot there too.

## Keeping it honest

LLM simulations are easy to over-read. The island is built to make that harder:

- **Baselines everywhere.** No bot (W0), a non-AI stand-in (W4), and islanders' own rewriting and echo as the yardstick for the bot's.
- **A null for every fingerprint.** Bot additions are searched for in W0. If they show up there too, they weren't the bot's doing.
- **Two coders and a human check.** A second model codes the same posts, and the report gives Krippendorff's α. `spotcheck.csv` is ready for a human to fill in.
- **Ranges, not just averages.** Run replicates and the report shows the spread across islands.
- **Everything in the open.** Prompts, seeds, raw logs and provenance are saved with every run.

What each measure means, exactly, and how it can mislead you: [docs/METHODS.md](docs/METHODS.md).

## Why an island?

Because a costume can do real work.

- **Nobody can answer from memory.** A real, widely reported story is in every model's training data. A photo of sleepy squirrels on Cocoa Island isn't, so everyone has to work from the feed.
- **No real politics.** Chocolate parties carry no partisan baggage, and no real person is involved.
- **It's still a social network.** The cozy surface sits on the mechanics of a real platform: a ranked feed, reposts, replies, likes, rival camps, and a bot anyone can summon.

## Project layout

```
cocoa_island/
├── world.py       the island: islanders, the feed, the bot
├── analysis.py    rewrite, echo, return, and their baselines
├── report.py      the HTML report
├── export.py      CSVs and the spot-check sheet
├── llm.py         one client for any OpenAI-compatible API, with a crash-safe cache
└── __main__.py    the command line
config.yaml        models, worlds, knobs
story.yaml         the standard scenario
prompts.yaml       every prompt, in one place
docs/METHODS.md    mechanics, measures, validity checks, limitations
tests/             unit tests and an end-to-end dry run
```

## FAQ

**Is this a misinformation simulator?**
No. Nobody is told what's true, and the bot isn't asked to rule on it. The island tracks what happens to content: details, versions, sources, hedges.

**Does it assume AI makes things worse?**
No. Every measure is computed with and without the bot, and "no difference" is a perfectly good result.

**Can it tell me how real people behave?**
Not directly: the crowd is made of language models. Its patterns are hypotheses worth testing with people. See [What it's for](#what-its-for).

**Do I need to code?**
To run it, no: three commands and a text editor for the YAML files. To change the mechanics, the code is small and commented.

**Other languages?**
Write `story.yaml` and `prompts.yaml` in your language. The tracked details and hedge words in `story.yaml` should match it.

## Related work

- Bartlett, *Remembering* (1932); Allport & Postman, *The Psychology of Rumor* (1947) — retelling chains, and the leveling / sharpening / assimilation vocabulary the rewrite codes borrow
- Hancock, Naaman & Levy, *AI-Mediated Communication: Definition, Research Agenda, and Ethical Considerations*, Journal of Computer-Mediated Communication (2020)
- Perez et al., [When LLMs Play the Telephone Game](https://arxiv.org/abs/2407.04503) (ICLR 2025) — how text drifts through chains of LLMs
- NYU CSMaP, [AI summaries in social media improve dialogue but reduce engagement](https://csmapnyu.org/research/academic-research/ai-summaries-in-social-media-improve-dialogue-but-reduce-engagement) (2026) — AI summaries as anchors for real users
- [OASIS](https://github.com/camel-ai/oasis) and [MOSAIC](https://arxiv.org/abs/2504.07830) — larger social-media simulators
- Larooij & Törnberg, [Validation is the central challenge for generative social simulation](https://pure.uva.nl/ws/files/305306574/Validation_is_the_central_challenge_for_generative_social_simulation.pdf) (2026)

## Roadmap

- [x] **v0.1** — the Warehouse 7 photo, Rabbot and its stand-in, four knobs, rewrite / echo / return with baselines
- [ ] **v0.2** — a hosted example report; Island Replay, an interactive page that replays a run on the map; a bot that can't recognize its own posts; a mirrored run with the parties swapped
- [ ] **v0.3** — a bot that filters out AI-written posts; follow graphs and personalized feeds
- [ ] More stories, more languages, more models

## Contributing

Ideas, bug reports and new stories are welcome in [Issues](../../issues). Before opening a pull request, run `python -m pytest -q`. It needs no API key.

Claude (Anthropic) contributed to the development of Cocoa Island.

## Cite

If Cocoa Island helps your research, please cite it — see [`CITATION.cff`](CITATION.cff).

## License

[MIT](LICENSE)
