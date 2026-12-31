![or-review — Cross-review your code with multiple AI models](assets/or-review-banner.svg)

[한국어](README.md) | English | [中文](README.zh.md)

# or-review

[![Claude Code Skill](https://img.shields.io/badge/Claude_Code-Skill-d97757)](https://code.claude.com/docs/en/skills)
[![OpenRouter](https://img.shields.io/badge/OpenRouter-API-6467f2)](https://openrouter.ai)
[![Python 3.9+](https://img.shields.io/badge/python-3.9+-3776ab?logo=python&logoColor=white)](https://www.python.org)
![Dependencies](https://img.shields.io/badge/dependencies-0-brightgreen)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)
[![Stars](https://img.shields.io/github/stars/ksthink/or-review?style=flat&color=dfb317)](https://github.com/ksthink/or-review)
[![Last commit](https://img.shields.io/github/last-commit/ksthink/or-review)](https://github.com/ksthink/or-review/commits/main)

> **Korean output:** The skill, its prompts and the review results are currently in Korean.

> **Your code leaves your machine.** Reviewed code goes through OpenRouter to the model provider. For private code, read [Safety](#safety) first.

> **It costs money.** Each review uses OpenRouter credits, and verification uses Claude tokens. The skill shows the estimated OpenRouter cost and asks before sending.

**A Claude Code skill that gets your code reviewed by a different model, then checks whether each finding is actually true.**

*Don't trust a review as is. Get findings that were checked.*

[Quick Start](#quick-start) • [How It Works](#how-it-works) • [Commands](#commands) • [Customize](#customize) • [Safety](#safety)

---

## Quick Start

**Requirements**

- [Claude Code](https://code.claude.com/docs)
- An [OpenRouter API key](https://openrouter.ai/keys) with credits
- Python 3.9 or later and Git (no packages to install)

**Step 1: Install.** Run one line inside the project you want reviewed.

```bash
curl -fsSL https://raw.githubusercontent.com/ksthink/or-review/main/install.sh | bash
```

Run it again to update. Existing `.env` values and project settings are left alone. You can read [install.sh](install.sh) before running it.

**Step 2: Add your key.** Open `.env` in an editor and put the key after `OPENROUTER_API_KEY=`.

**Step 3: Run it** in Claude Code.

```
/or-review
```

---

## Why or-review?

- **A second opinion** from a model family other than the one that wrote the code. You choose the model each time.
- **Checked findings.** Each one is compared with the real code and marked **correct, wrong or unconfirmed**.
- **No surprise bills.** You see the estimated and maximum cost, and nothing is sent until you confirm.
- **Keep working.** A background subagent sends and verifies. If you edit code meanwhile, findings are still checked against the version that was sent.
- **Partial results survive.** The response is saved as it streams, so a dropped connection keeps what arrived.

### A real run

This repository's own `scripts/or_review.py`, reviewed on 2026-12-30 with GPT-6.2 Astra at `high`:

| Estimated cost | Actual cost | Response time | Findings | After verification |
|---|---|---|---|---|
| $1.05–2.50 | $0.5159 | 172 s | 25 | 24 correct, 0 wrong, 1 unconfirmed |

Verification downgraded the six findings the review model rated "high": three to "medium", three to "low". After re-rating, the 24 correct findings were 4 "medium" and 20 "low", and all four "medium" ones have been fixed. This is a single run; results vary by model and code.

---

## How It Works

```mermaid
flowchart TB
    subgraph S1["1. Main conversation"]
        direction LR
        A["Choose scope,<br/>model, depth"] --> B["Estimate cost"] --> C{"Confirm"}
        C -- change --> B
    end
    subgraph S2["2. Background subagent"]
        direction LR
        D["Send to<br/>OpenRouter"] --> E["Stream response"] --> F["Check against<br/>code"]
    end
    S1 -- go --> S2
    S2 --> G["3. Report<br/>correct, wrong,<br/>unconfirmed"]
```

It never fixes code on its own. You read the report and decide what to change.

---

## Commands

You can also use the script without the skill. It then **sends right away without asking** and does not verify findings, so check the cost with `--dry-run` first.

| Command | What it does |
|---|---|
| `python3 scripts/or_review.py --dry-run` | Show cost and warnings only (sends nothing) |
| `python3 scripts/or_review.py` | Review uncommitted changes, including new files |
| `… --staged` | Staged changes only |
| `… --commit HEAD` / `--range A..B` | One commit / a range of commits |
| `… --full src api` | All code under the paths (files tracked by git) |
| `… --model <id> --effort medium` | Choose the model and reasoning depth |
| `… --status` | Show progress |
| `… --changed` | Show files changed since sending |

The default model is `google/gemini-4-neon`. Change it with `OPENROUTER_MODEL` in `.env`.

<details>
<summary><b>Result files and exit codes</b></summary>

Results are kept in `cache/or_review/<name>/`.

| File | Contents |
|---|---|
| `report.md` | Verified report (when run through the skill) |
| `review.md` | The model's original review |
| `review.partial.md` | The response so far (works with `tail -f`) |
| `sent.txt` | The code that was sent |
| `status.json` | Progress |

Exit codes: `0` success, `1` not sent or failed, `2` sent, but the response was missing, empty or cut off (you may have been billed).

</details>

---

## Customize

Put these files in `.claude/skills/or-review/`. All are optional.

| File | Purpose |
|---|---|
| `project.md` | Project description and rules, so rule violations are reported too. **Sent to the review model as is.** |
| `exclude.txt` | More files to leave out (git globs, one per line) |
| `allow-env.txt` | Names of `.env` variables that are not secret and may appear in code (one per line) |

Copy the examples and edit them:

```bash
cd .claude/skills/or-review
curl -fsSLO https://raw.githubusercontent.com/ksthink/or-review/main/examples/project.md
curl -fsSLO https://raw.githubusercontent.com/ksthink/or-review/main/examples/exclude.txt
```

<details>
<summary><b>Keeping the skill out of your repository</b></summary>

Install with this command. It registers the files in `.git/info/exclude` instead of `.gitignore`, so nothing shows up in the repository.

```bash
curl -fsSL https://raw.githubusercontent.com/ksthink/or-review/main/install.sh | bash -s -- --hidden
```

</details>

---

## Safety

- **Secret check.** Nothing is sent if the content contains a value from any `.env*` file in the repository (8 or more characters) or something shaped like an API key. It works by pattern, so it **cannot catch every secret**.
- **Automatic exclusions.** Secret files such as `.env`, `*.pem` and `*.key`, plus images, data and lock files, are never sent. `--full` does not follow symbolic links.
- **No data collection.** `--no-data-collection` uses only providers that do not collect inputs. The request fails if none is available.
- **Cancelling.** Some providers, including Google, bill the full response even if you cancel midway.

---

## License

[MIT](LICENSE)
