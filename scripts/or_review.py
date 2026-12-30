#!/usr/bin/env python3
"""OpenRouter 코드 리뷰 — 로컬 전용(.gitignore, 커밋 안 함).

git diff 를 OpenRouter 모델에 보내 한국어 리뷰를 받는다. 표준 라이브러리만 쓴다(.venv 불필요).

  python3 scripts/or_review.py                 # 작업 트리 전체(HEAD 대비 + 새 파일)
  python3 scripts/or_review.py --staged        # 스테이징된 것만
  python3 scripts/or_review.py --commit HEAD   # 커밋 하나
  python3 scripts/or_review.py --range main~3..main
  python3 scripts/or_review.py ios/HiHeight    # 경로 한정(위 옵션과 함께 가능)
  python3 scripts/or_review.py --dry-run       # 보낼 내용·크기만 확인(요청 안 함, 비용 0)
  python3 scripts/or_review.py --full ios/HiHeight   # 변경분이 아니라 코드 전체(경로 한정 권장)
  python3 scripts/or_review.py --full --dry-run .    # 전체 크기·영역별 크기만 확인

설정(.env 또는 환경변수):
  OPENROUTER_API_KEY=sk-or-...                 필수
  OPENROUTER_MODEL=google/gemini-4-neon        선택(기본값 아래 DEFAULT_MODEL)

안전장치: .env 의 값(8자 이상)이 보낼 내용에 들어 있으면 요청하지 않고 멈춘다.
데이터 파일(geojson·pmtiles·gpx·이미지·기준 파일 등)은 diff 에서 뺀다.
마지막 리뷰는 cache/or_review_last.md 에 저장(cache/ 는 gitignore). --full 은 cache/or_review_full_<경로>.md 에도.
"""
import argparse
import json
import os
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENDPOINT = "https://openrouter.ai/api/v1/chat/completions"
DEFAULT_MODEL = "google/gemini-4-neon"   # 2026-12-30 선택: 코딩용 중간 가격대, Claude 와 다른 계열(교차 리뷰)
MAX_CHARS = 400_000                      # 이보다 크면 경로를 좁히라고 멈춘다(diff)
MAX_CHARS_FULL = 600_000                 # --full 한도(약 20만 토큰). iOS 앱 전체가 들어가는 크기
MODELS_URL = "https://openrouter.ai/api/v1/models"   # 공개(키 불필요) — 단가·컨텍스트·출력 상한 조회
CHARS_PER_TOKEN = (2.2, 2.9)             # 실측 범위(한글 주석·줄번호 포함): admin 2.24 · scripts+api 2.84
ANSWER_RESERVE = {"full": 16000, "diff": 6000}   # 답(지적 목록)에 남겨야 할 최소 출력 토큰
DEFAULT_MAX_TOKENS = {"full": 64000, "diff": 24000}
# 실측된 모델별 추론 사용량 — 출력 상한을 정할 때 근거(새 실측이 생기면 추가)
OBSERVED = {
    "deepseek/deepseek-v4.1-flash-1214": "medium·--full 11.5만 입력에서 추론이 32k 를 다 써 빈 응답, 96k 로 44k 사용(2026-12-30)",
    "google/gemini-4-neon": "high·--full 7.9만 입력에서 출력 30.9k(추론+답) — 32k 상한에 거의 닿음(2026-12-30)",
}
CODE_EXT = (".py", ".js", ".mjs", ".swift", ".html", ".css", ".sql", ".sh", ".yml", ".yaml")
OUT = os.path.join(ROOT, "cache", "or_review_last.md")

EXCLUDE = [
    "*.geojson", "*.pmtiles", "*.gpx", "*.hgt", "*.bin", "*.pbf",
    "*.png", "*.jpg", "*.jpeg", "*.gif", "*.webp", "*.svg", "*.ico", "*.ttf", "*.otf",
    "*.xcarchive", "*.ipa", "*.pbxproj",
    "contracts/*/golden/**", "admin_data/**", "data/**", "api/_stations.json",
    "ios/HiHeight/Resources/**", "*.lock", "package-lock.json",
]

SYSTEM = """너는 시니어 코드 리뷰어다. 한국어로 답한다.
프로젝트: 하이하잇 — 한국 등산 앱. iOS(SwiftUI + MapLibre Native)가 본체, 웹(MapLibre GL JS)은 관리자·스펙 레퍼런스,
EC2 관리자 서버(scripts/admin_server.py)가 발행 파이프라인. Vercel api/ 는 기상청·에어코리아 키를 숨기는 프록시.

반드시 지킬 프로젝트 규칙(어기면 지적):
- 웹·iOS·관리자가 같은 데이터 계약을 공유한다(팩 4파일 routes/spots/contours/base, config JSON 3종, 트랙 포맷,
  Supabase 스키마). 명세는 contracts/v1/. 한쪽만 바꾸면 어긋난다.
- 대기질 권역 로직은 scripts/admin_server.py · api/air.js · air.js 세 곳에 같은 로직이 있다.
- 표시설정 기본값은 admin_server.py · app.js · basemap-style.js · ios/gen-style.mjs 에서 같아야 한다.
- 비밀 키(Supabase secret·R2 키·ADMIN_PASSWORD 등)는 .env 전용 — 코드·앱 번들·Vercel 에 넣으면 안 된다.

리뷰 방식:
- 실제 결함만: 정확성 버그, 크래시, 데이터 손실, 보안, 위 계약 위반, 동시성. 스타일 취향·사소한 이름은 빼라.
- 각 지적: [심각도: 높음/중간/낮음] 파일:줄 — 무엇이 문제인지, 어떤 입력/상황에서 어떻게 틀리는지, 고치는 방향.
- diff 만으로 확신할 수 없으면 "확인 필요"로 표시하고 무엇을 확인해야 하는지 적어라. 추측을 사실처럼 쓰지 마라.
- 심각한 순서로. 문제가 없으면 "지적할 결함 없음"이라고 짧게 답하라.
"""


def git(*args):
    r = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit(f"git {' '.join(args)} 실패:\n{r.stderr.strip()}")
    return r.stdout


def load_env():
    env = {}
    p = os.path.join(ROOT, ".env")
    if os.path.exists(p):
        for line in open(p, encoding="utf-8"):
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            env[k.strip()] = v.strip().strip('"').strip("'")
    return env


def model_info(model):
    """OpenRouter 공개 모델 목록에서 단가·컨텍스트·출력 상한·지원 파라미터를 가져온다."""
    try:
        with urllib.request.urlopen(MODELS_URL, timeout=30) as r:
            data = json.load(r)["data"]
    except (urllib.error.URLError, KeyError, ValueError) as e:
        sys.exit(f"⛔ 모델 목록 조회 실패({e}) — 사전 점검 없이 보내지 않습니다.")
    for m in data:
        if m["id"] == model:
            return m
    near = [m["id"] for m in data if model.split("/")[0] in m["id"]][:8]
    sys.exit(f"⛔ 모델 '{model}' 이 OpenRouter 목록에 없습니다. 비슷한 것: {', '.join(near) or '없음'}")


def pathspec(a):
    return ["--", *(a.paths or ["."]), *[f":(exclude,glob)**/{g}" if "/" not in g else f":(exclude,glob){g}" for g in EXCLUDE]]


def collect_full(a):
    """추적 중인 코드 파일 전체를 줄번호와 함께 이어 붙인다(작업 트리 내용 기준)."""
    files = [f for f in git("ls-files", *pathspec(a)).splitlines() if f.endswith(CODE_EXT)]
    parts = []
    for f in files:
        try:
            text = open(os.path.join(ROOT, f), encoding="utf-8").read()
        except (UnicodeDecodeError, FileNotFoundError):
            continue
        body = "\n".join(f"{i:>5}  {l}" for i, l in enumerate(text.splitlines(), 1))
        parts.append(f"=== {f} ===\n{body}\n")
    return "\n".join(parts), files


def collect(a):
    spec = pathspec(a)
    if a.commit:
        return git("show", "--format=commit %H%n%s%n%n%b", "-U15", a.commit, *spec), a.commit
    if a.range:
        return git("diff", "-U15", a.range, *spec), a.range
    if a.staged:
        return git("diff", "--cached", "-U15", *spec), "staged"
    diff = git("diff", "HEAD", "-U15", *spec)
    # 새 파일(미추적)도 포함 — 위 제외 패턴 그대로 적용
    for f in git("ls-files", "--others", "--exclude-standard", *spec).splitlines():
        r = subprocess.run(["git", "diff", "--no-index", "-U15", "/dev/null", f],
                           cwd=ROOT, capture_output=True, text=True)
        diff += r.stdout
    return diff, "작업 트리(HEAD 대비)"


def main():
    ap = argparse.ArgumentParser(description="OpenRouter 코드 리뷰(로컬 전용)")
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--staged", action="store_true")
    g.add_argument("--commit")
    g.add_argument("--range")
    g.add_argument("--full", action="store_true", help="변경분 대신 경로 아래 코드 전체를 리뷰")
    ap.add_argument("--model")
    ap.add_argument("--effort", default="high", help="reasoning effort: none|low|medium|high|xhigh (기본 high)")
    ap.add_argument("--max-tokens", type=int, help="출력 상한(추론+답). 기본 --full 64000 / diff 24000, 모델 상한으로 자름")
    ap.add_argument("--reasoning-tokens", type=int, help="추론 토큰 상한을 직접 지정(effort 대신). 답 몫을 보장할 때")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--max-chars", type=int, help=f"보낼 글자 수 한도(기본 diff {MAX_CHARS:,} / --full {MAX_CHARS_FULL:,})")
    ap.add_argument("paths", nargs="*")
    a = ap.parse_args()

    env = load_env()
    model = a.model or os.environ.get("OPENROUTER_MODEL") or env.get("OPENROUTER_MODEL") or DEFAULT_MODEL
    key = os.environ.get("OPENROUTER_API_KEY") or env.get("OPENROUTER_API_KEY")

    if a.full:
        diff, files = collect_full(a)
        label = "코드 전체: " + " ".join(a.paths or ["."])
        if not files:
            sys.exit("해당 경로에 코드 파일이 없습니다.")
    else:
        diff, label = collect(a)
        if not diff.strip():
            sys.exit("리뷰할 변경이 없습니다.")
        files = sorted({l[6:] for l in diff.splitlines() if l.startswith("+++ b/")})
    limit = a.max_chars or (MAX_CHARS_FULL if a.full else MAX_CHARS)

    # 안전장치 — .env 의 비밀 값이 보낼 내용에 섞였으면 멈춘다
    leaked = [k for k, v in {**env, **({"OPENROUTER_API_KEY": key} if key else {})}.items()
              if len(v) >= 8 and v in diff]
    if leaked:
        sys.exit(f"⛔ 보낼 내용에 .env 값이 들어 있습니다({', '.join(sorted(set(leaked)))}) — 요청하지 않았습니다.")

    print(f"▶ 대상: {label} · 파일 {len(files)}개 · {len(diff):,}자 · 모델 {model}", file=sys.stderr)
    if a.full:  # 파일이 많으니 폴더별 크기로 보여 준다
        by = {}
        for f in files:
            d = os.path.dirname(f) or "(루트)"
            n, c = by.get(d, (0, 0))
            by[d] = (n + 1, c + os.path.getsize(os.path.join(ROOT, f)))
        for d, (n, c) in sorted(by.items(), key=lambda x: -x[1][1]):
            print(f"   - {d}/  {n}개 · {c:,}바이트", file=sys.stderr)
    else:
        for f in files:
            print(f"   - {f}", file=sys.stderr)
    if len(diff) > limit:
        sys.exit(f"⛔ {len(diff):,}자 — 한도 {limit:,}자 초과. 경로를 지정해 좁혀 주세요"
                 f"(예: --full ios/HiHeight / --full scripts api). 꼭 보내려면 --max-chars.")
    # ── 사전 점검: 모델 정보로 예산을 설계한다(빈 응답·컨텍스트 초과·예상 밖 비용 방지) ──
    mode = "full" if a.full else "diff"
    info = model_info(model)
    ctx = info.get("context_length") or 0
    top = info.get("top_provider") or {}
    max_out = top.get("max_completion_tokens") or 0
    params = set(info.get("supported_parameters") or [])
    price_in = float(info["pricing"]["prompt"]); price_out = float(info["pricing"]["completion"])
    est_lo, est_hi = int(len(diff) / CHARS_PER_TOKEN[1]), int(len(diff) / CHARS_PER_TOKEN[0])
    max_tokens = a.max_tokens or DEFAULT_MAX_TOKENS[mode]
    if max_out and max_tokens > max_out:
        print(f"   ⚠️ 출력 상한 {max_tokens:,} → 모델 최대 {max_out:,} 로 줄임", file=sys.stderr)
        max_tokens = max_out
    reasoning = None
    if "reasoning" in params or "reasoning_effort" in params:
        if a.reasoning_tokens:
            reasoning = {"max_tokens": a.reasoning_tokens, "exclude": True}
        elif a.effort != "none":
            reasoning = {"effort": a.effort, "exclude": True}
    warns = []
    if ctx and est_hi + max_tokens > ctx:
        warns.append(f"입력(최대 {est_hi:,}) + 출력 상한({max_tokens:,}) 이 컨텍스트 {ctx:,} 를 넘을 수 있음 — 범위를 좁히거나 --max-tokens 를 낮추세요")
    if a.reasoning_tokens and max_tokens - a.reasoning_tokens < ANSWER_RESERVE[mode]:
        warns.append(f"답 몫이 {max_tokens - a.reasoning_tokens:,} 토큰뿐(권장 {ANSWER_RESERVE[mode]:,}↑) — --max-tokens 를 올리세요")
    if not a.reasoning_tokens and max_tokens < ANSWER_RESERVE[mode] * 3 and reasoning:
        warns.append(f"추론이 출력 상한을 다 쓰면 빈 응답이 납니다 — 상한 {max_tokens:,} 는 {mode} 리뷰에 빠듯함(권장 {ANSWER_RESERVE[mode] * 3:,}↑)")
    if model in OBSERVED:
        warns.append("실측 메모: " + OBSERVED[model])
    cost_in = (est_lo * price_in, est_hi * price_in)
    print(f"   예산: 입력 약 {est_lo:,}~{est_hi:,} 토큰 · 출력 상한 {max_tokens:,}(모델 최대 {max_out:,}) · "
          f"추론 {('상한 ' + format(a.reasoning_tokens, ',')) if a.reasoning_tokens else (a.effort if reasoning else '미지원/끔')} · "
          f"컨텍스트 {ctx:,}", file=sys.stderr)
    print(f"   비용: 입력 ${cost_in[0]:.3f}~{cost_in[1]:.3f} + 출력 최대 ${max_tokens * price_out:.3f} "
          f"→ 최대 약 ${cost_in[1] + max_tokens * price_out:.2f} (단가 ${price_in * 1e6:g}/${price_out * 1e6:g} per 1M)",
          file=sys.stderr)
    for w in warns:
        print(f"   ⚠️ {w}", file=sys.stderr)
    if a.dry_run:
        return
    if not key:
        sys.exit("⛔ OPENROUTER_API_KEY 가 없습니다 — .env 에 OPENROUTER_API_KEY=sk-or-... 를 추가하세요.")

    body = {
        "model": model,
        "messages": [
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content": (
                f"다음은 {label} 의 현재 코드다(각 줄 앞 숫자는 줄번호, `=== 경로 ===` 는 파일 구분). "
                f"변경분이 아니라 코드 전체를 리뷰해 줘. 영향이 큰 결함부터, 최대 30개.\n\n{diff}"
                if a.full else f"다음 변경({label})을 리뷰해 줘.\n\n```diff\n{diff}\n```")},
        ],
        "max_tokens": max_tokens,
    }
    if reasoning:
        body["reasoning"] = reasoning
    req = urllib.request.Request(
        ENDPOINT, data=json.dumps(body).encode(),
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
    )
    t0 = time.time()
    done = threading.Event()

    def ticker():  # 응답을 한꺼번에 받으므로, 기다리는 동안 경과 시간만 같은 줄에 갱신
        while not done.wait(5):
            print(f"\r⏳ 응답 대기 중… {time.time() - t0:.0f}초 (Ctrl+C 로 중단)", end="", file=sys.stderr, flush=True)
    if sys.stderr.isatty():
        threading.Thread(target=ticker, daemon=True).start()
    else:
        print("⏳ 요청 보냄 — 응답을 한꺼번에 받습니다(수 분 걸릴 수 있음)", file=sys.stderr, flush=True)
    try:
        with urllib.request.urlopen(req, timeout=900) as r:
            res = json.load(r)
    except urllib.error.HTTPError as e:
        hint = {401: "키가 틀렸거나 폐기됨", 402: "크레딧 부족", 403: "권한/가드레일 차단",
                429: "요청 한도 초과 — 잠시 후 재시도", 502: "모델 제공자 오류", 503: "가용 제공자 없음"}
        sys.exit(f"⛔ HTTP {e.code} {hint.get(e.code, '')}\n{e.read().decode(errors='replace')[:800]}")
    except urllib.error.URLError as e:
        sys.exit(f"⛔ 연결 실패: {e.reason}")
    except KeyboardInterrupt:
        sys.exit("\n⛔ 중단함(이미 처리된 만큼은 과금될 수 있음).")
    finally:
        done.set()
        if sys.stderr.isatty():
            print("\r" + " " * 50 + "\r", end="", file=sys.stderr)

    if "error" in res and not res.get("choices"):
        sys.exit(f"⛔ 오류: {json.dumps(res['error'], ensure_ascii=False)[:800]}")
    ch = res["choices"][0]
    text = (ch.get("message") or {}).get("content") or ""
    if ch.get("error"):
        text += f"\n\n⚠️ 응답 중 오류: {ch['error'].get('message')}"
    u = res.get("usage") or {}
    r_tok = (u.get("completion_tokens_details") or {}).get("reasoning_tokens")
    if not text.strip():
        text = (f"⚠️ 빈 응답(finish_reason={ch.get('finish_reason')}, 추론 {r_tok} / 출력 {u.get('completion_tokens')} 토큰) — "
                f"추론이 출력 상한 {max_tokens:,} 를 다 썼습니다. 재시도: --max-tokens {min(max_tokens * 3, max_out or max_tokens * 3)} "
                f"또는 --reasoning-tokens {max(max_tokens - ANSWER_RESERVE[mode], 4000)} 로 답 몫 보장.")
    stat = (f"모델 {res.get('model', model)} · 입력 {u.get('prompt_tokens', '?'):,} / 출력 {u.get('completion_tokens', '?'):,} 토큰"
            if isinstance(u.get('prompt_tokens'), int) else f"모델 {res.get('model', model)}")
    if isinstance(r_tok, int):
        stat += f" (추론 {r_tok:,})"
    if u.get("cost") is not None:
        stat += f" · ${u['cost']:.4f}"
    stat += f" · {time.time() - t0:.0f}초"

    print(text)
    print(f"\n— {stat}", file=sys.stderr)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    doc = f"# OpenRouter 리뷰 — {label}\n\n{stat}\n\n파일 {len(files)}개: {', '.join(files)}\n\n---\n\n{text}\n"
    outs = [OUT]
    if a.full:
        slug = "_".join(p.strip("/").replace("/", "-") or "root" for p in (a.paths or ["."])).replace(".", "root")
        outs.append(os.path.join(ROOT, "cache", f"or_review_full_{slug}.md"))
    for o in outs:
        with open(o, "w", encoding="utf-8") as f:
            f.write(doc)
    print(f"— 저장: {', '.join(os.path.relpath(o, ROOT) for o in outs)}", file=sys.stderr)


if __name__ == "__main__":
    main()
