#!/usr/bin/env python3
"""브리프 등록·배포 로그 (logs/publish-log.jsonl) 관리 스크립트.

웹 등록, 텔레그램·페이스북/링크드인·카카오톡 배포가 일어날 때마다 한 줄씩 기록하고,
사람이 보기 쉬운 요약표(logs/README.md)를 다시 만듭니다.
자동 배포(auto-publish.yml)는 이 로그를 보고 "아직 안 나간 호"만 골라 보냅니다.

사용법:
  publish_log.py pending --channel telegram [--require-live] [--require-public] [--max 4]
      아직 배포되지 않은 브리프 파일명을 공백으로 구분해 출력합니다.
  publish_log.py record --channel sns --trigger auto --status success [--note ...] FILE...
      결과를 기록하고 커밋·푸시합니다. (--no-push 로 파일만 수정)
  publish_log.py switch
      /admin 상단 '자동 배포' 스위치 상태(on/off/unknown)를 출력합니다.
  publish_log.py render
      logs/README.md 요약표만 다시 만듭니다.

채널: web(웹 등록) · telegram(텔레그램 채널) · sns(페이스북·링크드인)
      kakao(카카오톡 배포) · kakao-upload(업로드 직후 카카오톡 알림, 2026-12-27에 없앰 — 지난 기록용)
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent))

from brief_paths import BRIEF_RE, find_briefs  # noqa: E402

LOG_DIR = REPO_ROOT / "logs"
LOG_FILE = LOG_DIR / "publish-log.jsonl"
SUMMARY_FILE = LOG_DIR / "README.md"
HUB_URL = "https://brief.yangkoon.com"
KST = timezone(timedelta(hours=9))

CHANNELS = ["web", "telegram", "sns", "kakao", "kakao-upload"]
CHANNEL_LABEL = {
    "web": "웹 등록",
    "telegram": "텔레그램 채널",
    "sns": "페이스북·링크드인",
    "kakao": "카카오톡",
    "kakao-upload": "카톡(업로드 알림)",
}
TRIGGER_LABEL = {"auto": "자동", "manual": "수동", "upload": "업로드", "baseline": "이전"}
DONE_STATUSES = {"success", "baseline"}
MAX_FAILURES = 3  # 같은 호·채널이 이만큼 실패하면 자동 재시도를 멈춥니다(수동 배포는 가능).


# ---------------------------------------------------------------- 로그 읽기/쓰기
def read_events() -> list[dict]:
    if not LOG_FILE.exists():
        return []
    events = []
    for line in LOG_FILE.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            events.append(json.loads(line))
        except json.JSONDecodeError:
            print(f"[log] 해석할 수 없는 줄을 건너뜁니다: {line[:80]}", file=sys.stderr)
    return events


def append_events(new_events: list[dict]) -> None:
    LOG_DIR.mkdir(exist_ok=True)
    with LOG_FILE.open("a", encoding="utf-8") as fh:
        for ev in new_events:
            fh.write(json.dumps(ev, ensure_ascii=False) + "\n")


def list_brief_files() -> list[str]:
    files = [p.name for p in find_briefs(REPO_ROOT) if BRIEF_RE.match(p.name)]
    return sorted(files, key=sort_key)


def sort_key(filename: str) -> tuple[int, str]:
    m = BRIEF_RE.match(filename)
    return (int(m.group(2)) if m else -1, filename)


def resolve_files(raw: list[str]) -> list[str]:
    """'latest', 'latest-aec', 'latest-ai' 와 파일명/경로를 실제 파일명으로 바꿉니다."""
    all_files = list_brief_files()
    aec = [f for f in all_files if f.startswith("AEC_")]
    ai = [f for f in all_files if f.startswith("AI+_")]
    out: list[str] = []
    for item in raw or ["latest"]:
        if item == "latest":
            picks = [g[-1] for g in (aec, ai) if g]
        elif item == "latest-aec":
            picks = aec[-1:]
        elif item == "latest-ai":
            picks = ai[-1:]
        else:
            picks = [Path(item).name]
        for p in picks:
            if p not in out:
                out.append(p)
    return out


def slug_of(filename: str) -> str:
    return filename[:-5] if filename.endswith(".html") else filename


def is_done(events: list[dict], slug: str, channel: str) -> bool:
    for ev in events:
        if ev.get("issue") != slug or ev.get("status") not in DONE_STATUSES:
            continue
        if ev.get("channel") == channel or ev.get("channel") == "all":
            return True
    return False


def is_held(events: list[dict], slug: str, channel: str) -> bool:
    """자동 배포가 꺼져 있을 때 차례가 지나간 호·채널 — 나중에 켜도 자동으로는 보내지 않습니다."""
    return any(
        ev.get("issue") == slug and ev.get("channel") == channel and ev.get("status") == "skipped"
        for ev in events
    )


def failure_count(events: list[dict], slug: str, channel: str) -> int:
    return sum(
        1
        for ev in events
        if ev.get("issue") == slug
        and ev.get("channel") == channel
        and ev.get("status") == "failure"
        and ev.get("trigger") == "auto"
    )


# ---------------------------------------------------------------- 웹 상태 확인
def _http(url: str, method: str = "GET", timeout: int = 10):
    req = urllib.request.Request(url, method=method, headers={"User-Agent": "BriefPublishLog/1.0"})
    return urllib.request.urlopen(req, timeout=timeout)


def is_live(filename: str) -> bool:
    url = f"{HUB_URL}/{urllib.parse.quote(slug_of(filename), safe='_.-')}"
    for method in ("HEAD", "GET"):
        try:
            with _http(url, method) as resp:
                if 200 <= resp.status < 400:
                    return True
        except Exception:
            continue
    return False


def fetch_visibility() -> tuple[dict, bool] | None:
    try:
        with _http(f"{HUB_URL}/api/visibility") as resp:
            data = json.loads(resp.read().decode("utf-8"))
        return data.get("visibility") or {}, bool(data.get("defaultForNew", True))
    except Exception as exc:
        print(f"[visibility] 공개 상태를 확인하지 못했습니다: {exc}", file=sys.stderr)
        return None


def fetch_autopublish_enabled() -> bool | None:
    """/admin 상단 '자동 배포' 스위치 상태. 확인하지 못하면 None."""
    # 포털 배포 직후에는 새 버전이 퍼지는 데 잠깐 걸릴 수 있어 몇 번 다시 확인합니다.
    for attempt in range(4):
        if attempt:
            time.sleep(15)
        try:
            with _http(f"{HUB_URL}/api/autopublish") as resp:
                data = json.loads(resp.read().decode("utf-8"))
            if isinstance(data, dict) and "enabled" in data:
                return data.get("enabled") is not False
        except Exception as exc:
            print(f"[switch] 자동 배포 스위치를 확인하지 못했습니다({attempt + 1}회차): {exc}", file=sys.stderr)
    return None


# ---------------------------------------------------------------- 요약표
def fmt_kst(iso: str) -> str:
    try:
        return datetime.fromisoformat(iso).astimezone(KST).strftime("%m.%d %H:%M")
    except Exception:
        return iso


def render_summary(events: list[dict]) -> str:
    by_issue: dict[str, dict[str, dict]] = {}
    baseline: set[str] = set()
    for ev in events:
        slug = ev.get("issue", "")
        if ev.get("status") == "baseline":
            baseline.add(slug)
            continue
        if ev.get("status") != "success":
            continue
        by_issue.setdefault(slug, {})[ev.get("channel", "")] = ev  # 마지막 성공 기록

    slugs = sorted(
        set(by_issue) | baseline,
        key=lambda s: (sort_key(s + ".html")[0], s),
        reverse=True,
    )
    cols = ["web", "telegram", "sns", "kakao"]
    lines = [
        "# 브리프 등록·배포 로그",
        "",
        "자동으로 만들어지는 요약표입니다. 직접 고치지 마세요. 원본 기록은 [`publish-log.jsonl`](publish-log.jsonl)에 한 줄씩 쌓입니다.",
        "",
        "- 시각은 한국 시간(KST)이며, 채널별 **마지막 성공** 기록입니다. 괄호 안은 자동·수동 구분입니다.",
        "- 발행일 06:54에 구독자용 텔레그램 채널(AEC·AI+)·페이스북·링크드인·카카오톡이 자동으로 나갑니다. 발행인 확인용 텔레그램 알림은 업로드 즉시 따로 나갑니다.",
        "",
        "| 호 | " + " | ".join(CHANNEL_LABEL[c] for c in cols) + " |",
        "|---|" + "---|" * len(cols),
    ]
    for slug in slugs:
        cells = []
        for c in cols:
            ev = by_issue.get(slug, {}).get(c)
            if ev:
                cells.append(f"{fmt_kst(ev.get('at', ''))} ({TRIGGER_LABEL.get(ev.get('trigger'), ev.get('trigger', ''))})")
            elif slug in baseline:
                cells.append("자동화 이전")
            else:
                cells.append("–")
        lines.append(f"| {slug} | " + " | ".join(cells) + " |")

    failures = [ev for ev in events if ev.get("status") == "failure"][-10:]
    if failures:
        lines += ["", "## 최근 실패", "", "| 시각 | 호 | 채널 | 구분 | 실행 기록 |", "|---|---|---|---|---|"]
        for ev in reversed(failures):
            run = f"[열기]({ev['run']})" if ev.get("run") else ""
            lines.append(
                f"| {fmt_kst(ev.get('at', ''))} | {ev.get('issue', '')} | "
                f"{CHANNEL_LABEL.get(ev.get('channel'), ev.get('channel', ''))} | "
                f"{TRIGGER_LABEL.get(ev.get('trigger'), ev.get('trigger', ''))} | {run} |"
            )
    return "\n".join(lines) + "\n"


def write_summary() -> None:
    LOG_DIR.mkdir(exist_ok=True)
    SUMMARY_FILE.write_text(render_summary(read_events()), encoding="utf-8")


# ---------------------------------------------------------------- git
def _git(*args: str, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=REPO_ROOT, check=check, capture_output=True, text=True)


def commit_and_push(new_events: list[dict], message: str) -> bool:
    """로그를 추가해 커밋·푸시합니다. 다른 워크플로와 겹치면 최신 main 위에 다시 얹어 재시도합니다."""
    _git("config", "user.name", "github-actions[bot]")
    _git("config", "user.email", "41898282+github-actions[bot]@users.noreply.github.com")
    for attempt in range(1, 7):
        append_events(new_events)
        write_summary()
        _git("add", str(LOG_FILE), str(SUMMARY_FILE))
        _git("commit", "-m", message + " [skip ci]")
        push = _git("push", "origin", "HEAD:main", check=False)
        if push.returncode == 0:
            return True
        print(f"[log] push 실패({attempt}회차) — 최신 main을 받아 다시 기록합니다.", file=sys.stderr)
        time.sleep(attempt * 2)
        _git("fetch", "origin", "main")
        _git("reset", "--hard", "origin/main")
    return False


# ---------------------------------------------------------------- 명령
def cmd_pending(args: argparse.Namespace) -> int:
    events = read_events()
    candidates = []
    for f in list_brief_files():
        slug = slug_of(f)
        if is_done(events, slug, args.channel) or is_held(events, slug, args.channel):
            continue
        if failure_count(events, slug, args.channel) >= MAX_FAILURES:
            print(f"[pending] {f}: {args.channel} 자동 배포가 {MAX_FAILURES}번 실패해 건너뜁니다(수동 배포 필요).", file=sys.stderr)
            continue
        candidates.append(f)

    if args.require_public and candidates:
        vis = fetch_visibility()
        if vis is None:
            print("[pending] 공개 상태를 확인할 수 없어 이번에는 보내지 않습니다.", file=sys.stderr)
            candidates = []
        else:
            vmap, default_new = vis
            kept = []
            for f in candidates:
                if vmap.get(slug_of(f), default_new):
                    kept.append(f)
                else:
                    print(f"[pending] {f}: 비공개(검토중) 상태라 건너뜁니다.", file=sys.stderr)
            candidates = kept

    if args.require_live:
        kept = []
        for f in candidates:
            if is_live(f):
                kept.append(f)
            else:
                print(f"[pending] {f}: 아직 brief.yangkoon.com에 올라오지 않아 건너뜁니다.", file=sys.stderr)
        candidates = kept

    if args.max and len(candidates) > args.max:
        print(
            f"[pending] {args.channel} 대기 호가 {len(candidates)}개로 한도({args.max})를 넘습니다. "
            "로그가 잘못됐을 수 있어 아무것도 보내지 않습니다: " + " ".join(candidates),
            file=sys.stderr,
        )
        return 3

    print(" ".join(candidates))
    return 0


def cmd_record(args: argparse.Namespace) -> int:
    files = resolve_files(args.files)
    if not files:
        print("[log] 기록할 파일이 없습니다.")
        return 0
    now = datetime.now(KST).isoformat(timespec="seconds")
    run_url = args.run_url
    if not run_url and os.environ.get("GITHUB_RUN_ID"):
        run_url = (
            f"{os.environ.get('GITHUB_SERVER_URL', 'https://github.com')}/"
            f"{os.environ.get('GITHUB_REPOSITORY', '')}/actions/runs/{os.environ['GITHUB_RUN_ID']}"
        )
    events = []
    for f in files:
        ev = {
            "at": now,
            "issue": slug_of(f),
            "channel": args.channel,
            "trigger": args.trigger,
            "status": args.status,
        }
        if run_url:
            ev["run"] = run_url
        if args.note:
            ev["note"] = args.note
        events.append(ev)

    label = CHANNEL_LABEL.get(args.channel, args.channel)
    message = f"로그: {label} {args.status} ({TRIGGER_LABEL.get(args.trigger, args.trigger)}) — {', '.join(slug_of(f) for f in files)}"
    if args.no_push:
        append_events(events)
        write_summary()
        print(f"[log] 기록(푸시 안 함): {message}")
        return 0
    if commit_and_push(events, message):
        print(f"[log] 기록 완료: {message}")
        return 0
    print("[log] 로그를 저장소에 올리지 못했습니다.", file=sys.stderr)
    return 1


def cmd_switch(_: argparse.Namespace) -> int:
    """자동 배포 스위치 상태를 on / off / unknown 으로 출력합니다."""
    state = fetch_autopublish_enabled()
    print("unknown" if state is None else ("on" if state else "off"))
    return 0


def cmd_render(_: argparse.Namespace) -> int:
    write_summary()
    print(f"[log] {SUMMARY_FILE.relative_to(REPO_ROOT)} 갱신")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="브리프 등록·배포 로그 관리")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("pending", help="아직 배포되지 않은 호 출력")
    p.add_argument("--channel", required=True, choices=CHANNELS)
    p.add_argument("--require-live", action="store_true", help="brief.yangkoon.com에 올라온 호만")
    p.add_argument("--require-public", action="store_true", help="공개 상태인 호만")
    p.add_argument("--max", type=int, default=0, help="대기 호가 이보다 많으면 아무것도 보내지 않고 오류")
    p.set_defaults(func=cmd_pending)

    r = sub.add_parser("record", help="결과 기록 후 커밋·푸시")
    r.add_argument("--channel", required=True, choices=CHANNELS)
    r.add_argument("--trigger", required=True, choices=["auto", "manual", "upload"])
    r.add_argument("--status", required=True, choices=["success", "failure", "skipped", "edited"])
    r.add_argument("--run-url", default="")
    r.add_argument("--note", default="")
    r.add_argument("--no-push", action="store_true")
    r.add_argument("files", nargs="*")
    r.set_defaults(func=cmd_record)

    w = sub.add_parser("switch", help="/admin 자동 배포 스위치 상태 출력 (on/off/unknown)")
    w.set_defaults(func=cmd_switch)

    s = sub.add_parser("render", help="요약표 다시 만들기")
    s.set_defaults(func=cmd_render)

    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
