# or-review

OpenRouter 모델로 코드를 교차 리뷰하는 Claude Code 스킬과 그 실행 스크립트.
보내기 전에 모델 정보(단가·컨텍스트·출력 상한·지원 파라미터)로 예산을 설계하고,
받은 지적은 그대로 전하지 않고 실제 코드와 대조해 맞음/틀림/미확인으로 가려 보고한다.

## 구성

```
.claude/skills/or-review/SKILL.md   # 스킬 — 질문(범위·모델·깊이) → 사전 점검 → 실행 → 검증 → 보고
scripts/or_review.py                # 실행 스크립트 — 표준 라이브러리만 사용(Python 3.9+)
```

## 설치 (프로젝트에)

```bash
cd <프로젝트 루트>
git clone https://github.com/ksthink/or-review /tmp/or-review
mkdir -p .claude/skills scripts
cp -r /tmp/or-review/.claude/skills/or-review .claude/skills/
cp /tmp/or-review/scripts/or_review.py scripts/
echo 'OPENROUTER_API_KEY=sk-or-...' >> .env      # .env 는 반드시 gitignore
```

프로젝트 저장소에 올리지 않으려면 `.git/info/exclude` 에 두 경로를 넣는다:

```
scripts/or_review.py
.claude/skills/or-review/
```

## 사용

Claude Code 에서 `/or-review` 또는 "오픈라우터 리뷰해줘". 직접 실행:

```bash
python3 scripts/or_review.py --dry-run                 # 예산·최대 비용·경고만(요청 안 함)
python3 scripts/or_review.py                           # 작업 중 변경(HEAD 대비 + 새 파일)
python3 scripts/or_review.py --commit HEAD             # 커밋 하나 (--staged / --range A..B)
python3 scripts/or_review.py --full src api            # 경로 아래 코드 전체
python3 scripts/or_review.py --model <id> --effort medium --max-tokens 96000
```

- 기본 모델 `google/gemini-4-neon` — `.env` 의 `OPENROUTER_MODEL` 또는 `--model` 로 변경.
- 안전장치: `.env` 값(8자 이상)이 보낼 내용에 섞이면 요청하지 않는다. 데이터·이미지·잠금 파일은 제외.
- 결과는 `cache/or_review_last.md`(`--full` 은 `cache/or_review_full_<경로>.md` 도).

## 다른 프로젝트에 쓸 때 고칠 곳

`scripts/or_review.py` 의 `SYSTEM`(프로젝트 설명·규칙)과 `EXCLUDE`(보내지 않을 파일),
`SKILL.md` 의 영역·크기 예시는 하이하잇(HiHeight) 프로젝트 기준이다. 자기 프로젝트에 맞게 바꾼다.
