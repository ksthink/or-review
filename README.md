![or-review — Cross-review your code with multiple AI models](assets/or-review-banner.svg)

한국어 | [English](README.en.md) | [中文](README.zh.md)

# or-review

[![Claude Code Skill](https://img.shields.io/badge/Claude_Code-Skill-d97757)](https://code.claude.com/docs/en/skills)
[![OpenRouter](https://img.shields.io/badge/OpenRouter-API-6467f2)](https://openrouter.ai)
[![Python 3.9+](https://img.shields.io/badge/python-3.9+-3776ab?logo=python&logoColor=white)](https://www.python.org)
![Dependencies](https://img.shields.io/badge/dependencies-0-brightgreen)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)
[![Stars](https://img.shields.io/github/stars/ksthink/or-review?style=flat&color=dfb317)](https://github.com/ksthink/or-review)
[![Last commit](https://img.shields.io/github/last-commit/ksthink/or-review)](https://github.com/ksthink/or-review/commits/main)

> **코드가 외부로 전송됩니다.** 리뷰할 코드는 OpenRouter를 거쳐 모델 제공자에게 전달됩니다. 비공개 코드라면 [안전장치](#안전장치)를 먼저 읽어 주세요.

> **비용이 듭니다.** 리뷰마다 OpenRouter 크레딧을 쓰고, 검증에는 Claude 토큰을 씁니다. OpenRouter 예상 비용은 보내기 전에 알려 주고 확인을 받습니다.

**Claude가 쓴 코드를 다른 모델에게 리뷰받고, 그 지적이 맞는지까지 확인하는 Claude Code 스킬.**

*리뷰를 그대로 믿지 마세요. 검증된 지적만 받으세요.*

[빠른 시작](#빠른-시작) • [작동 방식](#작동-방식) • [명령어](#명령어) • [프로젝트에 맞추기](#프로젝트에-맞추기) • [안전장치](#안전장치)

---

## 빠른 시작

**필요한 것**

- [Claude Code](https://code.claude.com/docs)
- [OpenRouter API 키](https://openrouter.ai/keys)와 크레딧
- Python 3.9 이상, Git (추가 패키지 설치 없음)

**1단계: 설치** — 리뷰할 프로젝트 폴더에서 한 줄만 실행합니다.

```bash
curl -fsSL https://raw.githubusercontent.com/ksthink/or-review/main/install.sh | bash
```

같은 명령을 다시 실행하면 최신 버전으로 업데이트됩니다. 기존 `.env` 값과 프로젝트 설정은 그대로 둡니다. 실행 전에 [install.sh](install.sh)의 내용을 볼 수 있습니다.

**2단계: 키 입력** — `.env`를 편집기로 열어 `OPENROUTER_API_KEY=` 뒤에 키를 넣습니다.

**3단계: 실행** — Claude Code에서 입력합니다.

```
/or-review
```

"오픈라우터 리뷰해줘"라고 말해도 됩니다.

---

## 왜 or-review인가

- **다른 시각** — 코드를 쓴 모델과 다른 계열의 모델이 봅니다. 모델은 매번 고를 수 있습니다.
- **검증된 결과** — 지적을 실제 코드와 대조해 **맞음 / 틀림 / 미확인**으로 나눕니다.
- **놀랄 일 없는 비용** — 예상 비용과 최대 비용을 먼저 보여 주고, 확인을 받아야 보냅니다.
- **멈추지 않는 작업** — 전송과 검증은 백그라운드 서브에이전트가 맡습니다. 그동안 코드를 고쳐도 보낸 시점의 코드로 검증합니다.
- **끊겨도 남는 결과** — 응답을 실시간으로 저장해, 중간에 끊겨도 받은 데까지 남습니다.

### 실제 결과 예시

이 저장소의 `scripts/or_review.py`를 이 스킬로 리뷰한 기록입니다(2026-12-30, GPT-6.2 Astra, `high`).

| 예상 비용 | 실제 비용 | 응답 시간 | 지적 | 검증 결과 |
|---|---|---|---|---|
| $1.05~2.50 | $0.5159 | 172초 | 25건 | 맞음 24 · 틀림 0 · 미확인 1 |

리뷰 모델이 "높음"으로 매긴 6건은 검증에서 "중간" 3건, "낮음" 3건으로 조정됐습니다. 맞는 지적 24건을 다시 매기면 "중간" 4건, "낮음" 20건이고, "중간" 4건은 모두 고쳤습니다. 한 번의 결과이며 모델과 코드에 따라 달라집니다.

---

## 작동 방식

```mermaid
flowchart TB
    subgraph S1["1. 메인 대화"]
        direction LR
        A["질문<br/>범위·모델·깊이"] --> B["비용 추산"] --> C{"확인"}
        C -- 조건 변경 --> B
    end
    subgraph S2["2. 백그라운드 서브에이전트"]
        direction LR
        D["OpenRouter<br/>전송"] --> E["실시간 수신"] --> F["코드와 대조"]
    end
    S1 -- 진행 --> S2
    S2 --> G["3. 보고<br/>맞음·틀림<br/>미확인"]
```

지적을 자동으로 고치지는 않습니다. 보고를 본 뒤 무엇을 고칠지 직접 정합니다.

---

## 명령어

스킬 없이 스크립트만 쓸 수도 있습니다. 이때는 **확인 질문 없이 바로 전송**하고 검증도 하지 않으니, 먼저 `--dry-run`으로 비용을 보세요.

| 명령 | 하는 일 |
|---|---|
| `python3 scripts/or_review.py --dry-run` | 비용과 경고만 확인 (전송 안 함) |
| `python3 scripts/or_review.py` | 작업 중인 변경 리뷰 (새 파일 포함) |
| `… --staged` | 스테이징한 변경만 |
| `… --commit HEAD` / `--range A..B` | 커밋 하나 / 커밋 범위 |
| `… --full src api` | 경로 아래 코드 전체 (git이 추적하는 파일) |
| `… --model <id> --effort medium` | 모델과 추론 깊이 지정 |
| `… --status` | 진행 상황 확인 |
| `… --changed` | 보낸 뒤 바뀐 파일 확인 |

기본 모델은 `google/gemini-4-neon`입니다. `.env`의 `OPENROUTER_MODEL`로 바꿀 수 있습니다.

<details>
<summary><b>결과 파일과 종료 코드</b></summary>

결과는 `cache/or_review/<이름>/`에 쌓입니다.

| 파일 | 내용 |
|---|---|
| `report.md` | 검증을 마친 보고서 (스킬로 실행했을 때) |
| `review.md` | 리뷰 모델의 원문 |
| `review.partial.md` | 받는 중인 답 (`tail -f`로 볼 수 있음) |
| `sent.txt` | 보낸 코드 |
| `status.json` | 진행 상황 |

종료 코드는 `0` 정상, `1` 요청 안 함 또는 오류, `2` 보냈지만 응답이 없거나 비었거나 잘림(과금됐을 수 있음)입니다.

</details>

---

## 프로젝트에 맞추기

`.claude/skills/or-review/`에 파일을 두면 됩니다. 모두 선택입니다.

| 파일 | 용도 |
|---|---|
| `project.md` | 프로젝트 설명과 지켜야 할 규칙. 규칙 위반도 지적합니다. **리뷰 모델에 그대로 전송됩니다.** |
| `exclude.txt` | 추가로 보내지 않을 파일 (git glob, 한 줄에 하나) |
| `allow-env.txt` | 비밀이 아니라서 코드에 있어도 되는 `.env` 변수 이름 (한 줄에 하나) |

예시를 복사해 고쳐 쓰세요.

```bash
cd .claude/skills/or-review
curl -fsSLO https://raw.githubusercontent.com/ksthink/or-review/main/examples/project.md
curl -fsSLO https://raw.githubusercontent.com/ksthink/or-review/main/examples/exclude.txt
```

<details>
<summary><b>스킬을 저장소에 올리고 싶지 않다면</b></summary>

아래 명령으로 설치하면 `.gitignore` 대신 `.git/info/exclude`에 등록해 저장소에 드러나지 않습니다.

```bash
curl -fsSL https://raw.githubusercontent.com/ksthink/or-review/main/install.sh | bash -s -- --hidden
```

</details>

---

## 안전장치

- **비밀 값 검사** — 저장소 안 모든 `.env*`의 값(8자 이상)이나 API 키 형태의 문자열이 섞이면 전송하지 않습니다. 형태로 찾는 방식이라 **모든 비밀을 잡지는 못합니다.**
- **자동 제외** — `.env`, `*.pem`, `*.key` 같은 비밀 파일과 이미지, 데이터, 잠금 파일은 보내지 않습니다. `--full`은 심볼릭 링크를 따라가지 않습니다.
- **데이터 수집 거부** — `--no-data-collection`을 붙이면 입력을 수집하지 않는 제공자로만 보냅니다. 맞는 제공자가 없으면 요청이 실패합니다.
- **취소와 과금** — Google 등 일부 제공자는 도중에 취소해도 전액 과금됩니다.

---

## 라이선스

[MIT](LICENSE)
