![or-review — Cross-review your code with multiple AI models](assets/or-review-banner.svg)

[한국어](README.md) | [English](README.en.md) | 中文

# or-review

[![Claude Code Skill](https://img.shields.io/badge/Claude_Code-Skill-d97757)](https://code.claude.com/docs/en/skills)
[![OpenRouter](https://img.shields.io/badge/OpenRouter-API-6467f2)](https://openrouter.ai)
[![Python 3.9+](https://img.shields.io/badge/python-3.9+-3776ab?logo=python&logoColor=white)](https://www.python.org)
![Dependencies](https://img.shields.io/badge/dependencies-0-brightgreen)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)
[![Stars](https://img.shields.io/github/stars/ksthink/or-review?style=flat&color=dfb317)](https://github.com/ksthink/or-review)
[![Last commit](https://img.shields.io/github/last-commit/ksthink/or-review)](https://github.com/ksthink/or-review/commits/main)

> **代码会被发送到外部。** 被审查的代码会经由 OpenRouter 传给模型提供方。如果是私有代码，请先阅读[安全措施](#安全措施)。

> **需要付费。** 每次审查都会消耗 OpenRouter 额度，验证过程还会消耗 Claude token。OpenRouter 的预估费用会在发送前告知并征得确认。

**一个 Claude Code 技能：让另一个模型审查 Claude 写的代码，并核实每条指出的问题是否属实。**

*不要直接相信审查结果，只采纳经过验证的问题。*

[快速开始](#快速开始) • [工作原理](#工作原理) • [命令](#命令) • [按项目定制](#按项目定制) • [安全措施](#安全措施)

---

## 快速开始

**准备工作**

- [Claude Code](https://code.claude.com/docs)
- 一个 [OpenRouter API 密钥](https://openrouter.ai/keys) 和余额
- Python 3.9 或更高版本、Git（无需安装额外依赖包）

**第 1 步：安装** — 在要审查的项目目录中运行下面这一行。

```bash
curl -fsSL https://raw.githubusercontent.com/ksthink/or-review/main/install.sh | bash
```

再次运行同一命令即可更新到最新版本。已有的 `.env` 值和项目设置会保持不变。执行前可以先查看 [install.sh](install.sh) 的内容。

**第 2 步：填写密钥** — 用编辑器打开 `.env`，在 `OPENROUTER_API_KEY=` 后面填入密钥。

**第 3 步：运行** — 在 Claude Code 中输入。

```
/or-review
```

直接说“오픈라우터 리뷰해줘（用 OpenRouter 审查一下）”也可以。

---

## 为什么选择 or-review？

- **不同的视角** — 由与编写代码的模型不同系列的模型来审查。模型每次都可以选择。
- **经过验证的结果** — 把指出的问题与实际代码对照，分为**正确 / 错误 / 无法确认**。
- **费用可预期** — 先给出预估费用和最高费用，必须得到确认后才会发送。
- **不打断手头工作** — 发送和验证交给后台子代理完成。在此期间即使修改了代码，也会按照发送时的代码来验证。
- **中途断开也有结果** — 响应会实时保存，即使中途断开，也能保留已收到的部分。

### 实际运行示例

这是用本技能审查本仓库 `scripts/or_review.py` 的记录（2026-12-30，GPT-6.2 Astra，`high`）。

| 预估费用 | 实际费用 | 响应时间 | 问题数 | 验证结果 |
|---|---|---|---|---|
| $1.05~2.50 | $0.5159 | 172 秒 | 25 条 | 正确 24 · 错误 0 · 无法确认 1 |

审查模型评为“高”的 6 条在验证中被调整为“中”3 条、“低”3 条。把正确的 24 条重新定级后，“中”4 条、“低”20 条，其中“中”的 4 条都已修复。这只是单次结果，会因模型和代码而异。

---

## 工作原理

```mermaid
flowchart TB
    subgraph S1["1. 主对话"]
        direction LR
        A["选择范围、<br/>模型、深度"] --> B["预估费用"] --> C{"确认"}
        C -- 更改条件 --> B
    end
    subgraph S2["2. 后台子代理"]
        direction LR
        D["发送到<br/>OpenRouter"] --> E["实时接收"] --> F["与代码对照"]
    end
    S1 -- 进行 --> S2
    S2 --> G["3. 报告<br/>正确·错误<br/>无法确认"]
```

它不会自动修复问题。看完报告后，由你决定要修改哪些。

---

## 命令

也可以只使用脚本而不走技能。此时**不会询问确认，会立即发送**，也不会进行验证，所以请先用 `--dry-run` 查看费用。

| 命令 | 作用 |
|---|---|
| `python3 scripts/or_review.py --dry-run` | 只查看费用和警告（不发送） |
| `python3 scripts/or_review.py` | 审查正在进行的更改（包含新文件） |
| `… --staged` | 只审查已暂存的更改 |
| `… --commit HEAD` / `--range A..B` | 单个提交 / 提交范围 |
| `… --full src api` | 指定路径下的全部代码（git 跟踪的文件） |
| `… --model <id> --effort medium` | 指定模型和推理深度 |
| `… --status` | 查看进度 |
| `… --changed` | 查看发送后有哪些文件发生了变化 |

默认模型是 `google/gemini-4-neon`。可以通过 `.env` 中的 `OPENROUTER_MODEL` 修改。

<details>
<summary><b>结果文件和退出码</b></summary>

结果保存在 `cache/or_review/<名称>/` 下。

| 文件 | 内容 |
|---|---|
| `report.md` | 完成验证后的报告（通过技能运行时） |
| `review.md` | 审查模型的原文 |
| `review.partial.md` | 正在接收的回答（可用 `tail -f` 查看） |
| `sent.txt` | 发送的代码 |
| `status.json` | 进度 |

退出码：`0` 正常，`1` 未发送或出错，`2` 已发送但没有响应、响应为空或被截断（可能已计费）。

</details>

---

## 按项目定制

把文件放在 `.claude/skills/or-review/` 下即可，全部可选。

| 文件 | 用途 |
|---|---|
| `project.md` | 项目说明和必须遵守的规则。违反规则也会被指出。**会原样发送给审查模型。** |
| `exclude.txt` | 额外不发送的文件（git glob，每行一个） |
| `allow-env.txt` | 不是秘密、可以出现在代码中的 `.env` 变量名（每行一个） |

复制示例并按需修改：

```bash
cd .claude/skills/or-review
curl -fsSLO https://raw.githubusercontent.com/ksthink/or-review/main/examples/project.md
curl -fsSLO https://raw.githubusercontent.com/ksthink/or-review/main/examples/exclude.txt
```

<details>
<summary><b>不想把技能提交到仓库时</b></summary>

用下面的命令安装，会注册到 `.git/info/exclude` 而不是 `.gitignore`，因此不会出现在仓库中。

```bash
curl -fsSL https://raw.githubusercontent.com/ksthink/or-review/main/install.sh | bash -s -- --hidden
```

</details>

---

## 安全措施

- **密钥值检查** — 如果要发送的内容中混有仓库内任何 `.env*` 的值（8 个字符以上）或类似 API 密钥的字符串，就不会发送。这是按模式匹配的方式，**无法捕获所有秘密**。
- **自动排除** — `.env`、`*.pem`、`*.key` 等密钥文件以及图片、数据、锁文件不会被发送。`--full` 不会跟随符号链接。
- **拒绝数据收集** — 加上 `--no-data-collection` 后，只会发送给不收集输入的提供方。如果没有符合条件的提供方，请求会失败。
- **取消与计费** — 包括 Google 在内的一些提供方即使中途取消也会全额计费。

---

## 许可证

[MIT](LICENSE)
