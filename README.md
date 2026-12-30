# or-review

어느 프로젝트에서나 OpenRouter 모델로 코드를 교차 리뷰하는 Claude Code 스킬과 그 실행 스크립트.
보내기 전에 모델 정보(단가·컨텍스트·출력 상한·지원 파라미터)로 예산을 설계하고,
받은 지적은 그대로 전하지 않고 실제 코드와 대조해 맞음/틀림/미확인으로 가려 보고한다.

## 구성

```
.claude/skills/or-review/SKILL.md   # 스킬 — 질문(범위·모델·깊이) → 사전 점검 → 실행 → 검증 → 보고
scripts/or_review.py                # 실행 스크립트 — 표준 라이브러리만 사용(Python 3.9+)
.env.example                        # 키 설정 예시 — .env 로 복사해 쓴다
examples/                           # 프로젝트별 설정 예시(project.md · exclude.txt)
```

## 설치 (프로젝트에)

```bash
cd <프로젝트 루트>
git clone https://github.com/ksthink/or-review /tmp/or-review
mkdir -p .claude/skills scripts
cp -r /tmp/or-review/.claude/skills/or-review .claude/skills/
cp /tmp/or-review/scripts/or_review.py scripts/
printf '.env\ncache/\n' >> .gitignore                # 키와 리뷰 결과가 커밋되지 않게 먼저
[ -e .env ] && cat /tmp/or-review/.env.example >> .env || cp /tmp/or-review/.env.example .env
# 그다음 .env 를 편집기로 열어 OPENROUTER_API_KEY= 뒤에 키를 넣는다
```

프로젝트 저장소에 올리지 않으려면 `.git/info/exclude` 에 두 경로를 넣는다:

```
scripts/or_review.py
.claude/skills/or-review/
```

## 사용

Claude Code 에서 `/or-review` 또는 "오픈라우터 리뷰해줘". 직접 실행:

```bash
python3 scripts/or_review.py --dry-run                 # 예상·최대 비용과 경고만(요청 안 함)
python3 scripts/or_review.py                           # 작업 중 변경(HEAD 대비 + 새 파일)
python3 scripts/or_review.py --commit HEAD             # 커밋 하나 (--staged / --range A..B)
python3 scripts/or_review.py --full src api            # 경로 아래 코드 전체
python3 scripts/or_review.py --model <id> --effort medium --max-tokens 96000
```

- 스킬로 실행하면 범위·모델·깊이를 물은 뒤 **예상 비용을 먼저 알려 주고**, 확인을 받아야 보낸다.
- 보낸 뒤에는 **백그라운드 서브에이전트**가 응답 대기와 검증을 맡는다. 그동안 메인 대화에서 다른 작업을 해도 된다.
- 진행 상황: `python3 scripts/or_review.py --status`(단계·경과·지적 수), `tail -f cache/or_review/<이름>/review.partial.md`(받는 중인 답).
- 리뷰 중에 코드를 고쳐도 보낸 시점의 코드를 기준으로 검증한다. `--changed` 로 그사이 바뀐 파일을 본다.
- 기본 모델 `google/gemini-4-neon` — `.env` 의 `OPENROUTER_MODEL` 또는 `--model` 로 변경.
- 안전장치: `.env*` 값(8자 이상)이나 API 키 형태의 문자열이 보낼 내용에 섞이면 요청하지 않는다. 비밀 파일(`.env`·`*.pem` 등)·데이터·이미지·잠금 파일은 제외.
  형태로 찾는 것이라 모든 비밀을 잡지는 못한다.
- 코드는 OpenRouter 를 거쳐 모델 제공자에게 전송된다. `--no-data-collection` 을 붙이면 입력을 수집하지 않는 제공자로만 보낸다.
- 종료 코드: `0` 정상 / `1` 요청 안 함·오류 / `2` 응답이 비었거나 중간에 잘리거나 끊김.
- 결과는 `cache/or_review/<이름>/`(원문 `review.md` · 검증 보고 `report.md`). 최근 원문은 `cache/or_review_last.md` 에도.

## 프로젝트에 맞추기

스크립트를 고치지 않고 `.claude/skills/or-review/` 에 파일을 둔다(둘 다 선택).

- `project.md` — 프로젝트 설명과 지켜야 할 규칙. 리뷰 모델에 그대로 전송되므로 비밀은 쓰지 않는다.
- `exclude.txt` — 추가로 보내지 않을 파일(git glob, 한 줄에 하나).

`examples/` 의 예시를 복사해 고쳐 쓴다:

```bash
cp /tmp/or-review/examples/{project.md,exclude.txt} .claude/skills/or-review/
```
