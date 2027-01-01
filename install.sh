#!/usr/bin/env bash
# or-review 설치·업데이트 — 리뷰할 프로젝트 안에서 실행한다.
#   curl -fsSL https://raw.githubusercontent.com/ksthink/or-review/main/install.sh | bash
#   … | bash -s -- --hidden     저장소에 드러내지 않고 설치(.gitignore 대신 .git/info/exclude 사용)
# 기존 .env 의 값과 project.md·exclude.txt 는 바꾸지 않는다.
set -euo pipefail

main() {
  local base="${OR_REVIEW_BASE:-https://raw.githubusercontent.com/ksthink/or-review/main}"
  local hidden=0 root tmp ignore f p
  case "${1:-}" in
    "") ;;
    --hidden) hidden=1 ;;
    *) echo "⛔ 알 수 없는 옵션: $1 (쓸 수 있는 것: --hidden)" >&2; exit 1 ;;
  esac
  for f in git curl python3; do
    command -v "$f" >/dev/null || { echo "⛔ $f 가 필요합니다." >&2; exit 1; }
  done
  python3 -c 'import sys; sys.exit(sys.version_info < (3, 9))' || { echo "⛔ Python 3.9 이상이 필요합니다." >&2; exit 1; }
  root=$(git rev-parse --show-toplevel 2>/dev/null) || {
    echo "⛔ git 저장소가 아닙니다. 리뷰할 프로젝트 폴더에서 실행하세요(새 프로젝트면 먼저 git init)." >&2; exit 1; }
  cd "$root"

  # 저장소에 든 심볼릭 링크를 따라 바깥 파일을 덮어쓰지 않게 한다
  for p in .claude .claude/skills .claude/skills/or-review .claude/skills/or-review/SKILL.md \
           scripts scripts/or_review.py cache cache/or_review_backup; do
    [ ! -L "$p" ] || { echo "⛔ $p 가 심볼릭 링크라 설치를 멈췄습니다 — 아무것도 바꾸지 않았습니다." >&2; exit 1; }
  done
  if [ -L .env ] && git ls-files --error-unmatch .env >/dev/null 2>&1; then
    echo "⛔ 저장소에 커밋된 .env 가 심볼릭 링크라 설치를 멈췄습니다 — 아무것도 바꾸지 않았습니다." >&2; exit 1
  fi

  # 전부 받은 뒤에만 설치한다 — 중간에 끊겨도 반쯤 설치되지 않게
  tmp=$(mktemp -d)
  trap "rm -rf '$tmp'" EXIT
  local files=(.claude/skills/or-review/SKILL.md scripts/or_review.py)
  for f in "${files[@]}" .env.example; do
    mkdir -p "$tmp/$(dirname "$f")"
    curl -fsSL "$base/$f" -o "$tmp/$f" || { echo "⛔ 내려받기 실패: $f — 아무것도 바꾸지 않았습니다." >&2; exit 1; }
  done

  # 키와 리뷰 결과가 커밋되지 않게 먼저 막는다
  ignore=.gitignore
  if [ "$hidden" = 1 ]; then
    ignore=$(git rev-parse --git-path info/exclude); mkdir -p "$(dirname "$ignore")"
  fi
  add_ignore() {   # $1 확인할 경로, $2 적을 패턴
    git check-ignore -q "$1" && return
    [ -s "$ignore" ] && [ -n "$(tail -c1 "$ignore")" ] && echo >> "$ignore"
    echo "$2" >> "$ignore"
  }
  add_ignore .env .env
  add_ignore cache/or_review cache/
  if [ "$hidden" = 1 ]; then
    add_ignore scripts/or_review.py scripts/or_review.py
    add_ignore .claude/skills/or-review/SKILL.md .claude/skills/or-review/
  fi

  for f in "${files[@]}"; do
    if [ -f "$f" ] && ! cmp -s "$f" "$tmp/$f"; then   # 직접 고친 내용이 있을 수 있으니 남겨 둔다
      p="cache/or_review_backup/$(date +%Y%m%d-%H%M%S)/$f"
      mkdir -p "$(dirname "$p")"; cp "$f" "$p"
      echo "  이전 파일 보관: $p"
    fi
    mkdir -p "$(dirname "$f")"; cp "$tmp/$f" "$f"
  done

  if ! grep -qE '^(export )?OPENROUTER_API_KEY=' .env 2>/dev/null; then
    [ -e .env ] || (umask 077; : > .env)
    [ -s .env ] && { [ -n "$(tail -c1 .env)" ] && echo >> .env; echo >> .env; }
    grep -v '\.env\.example\|여기에는 넣지' "$tmp/.env.example" | sed '/./,$!d' >> .env
  fi

  echo "✅ or-review 설치 완료: $root"
  if git ls-files --error-unmatch .env >/dev/null 2>&1; then
    echo "⚠️ .env 가 이미 git 에 커밋돼 있습니다. 키를 넣기 전에 git rm --cached .env 로 추적을 끊으세요."
  fi
  if grep -qE '^(export )?OPENROUTER_API_KEY=.' .env; then
    echo "   Claude Code 에서 /or-review 를 실행하세요."
  else
    echo "   1) .env 를 열어 OPENROUTER_API_KEY= 뒤에 키를 넣으세요 (발급: https://openrouter.ai/keys)"
    echo "   2) Claude Code 에서 /or-review 를 실행하세요."
  fi
}

main "$@"
