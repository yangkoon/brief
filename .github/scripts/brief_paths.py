#!/usr/bin/env python3
"""브리프 HTML의 저장 위치를 한곳에서 정하는 공용 모듈.

브리프 HTML은 저장소의 _briefs/ 폴더에서 관리합니다.
예전 방식대로 저장소 루트에 올라온 파일도 인식하며, tidy 명령이 _briefs/ 로 옮깁니다.
같은 이름이 두 곳에 있으면 방금 올라온 것으로 보고 루트 파일을 우선합니다.

사용법:
  brief_paths.py changed --base <SHA> --head <SHA> [--include-modified]
      새로 등록된 호의 파일명을 출력합니다. 폴더만 옮긴 파일은 새 호로 보지 않습니다.
  brief_paths.py tidy
      루트에 있는 브리프 HTML을 _briefs/ 로 옮깁니다(git mv, 커밋은 하지 않음).
"""

from __future__ import annotations

import argparse
import fnmatch
import glob
import re
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
BRIEFS_DIR_NAME = "_briefs"
BRIEF_RE = re.compile(r"^(AEC|AI\+)_Brief_(\d+)\.html$")


def find_briefs(repo_root: Path = REPO_ROOT, pattern: str = "*_Brief_*.html") -> list[Path]:
    """브리프 HTML 경로를 파일명 순으로 반환합니다."""
    by_name: dict[str, Path] = {}
    for folder in (repo_root / BRIEFS_DIR_NAME, repo_root):  # 뒤쪽(루트)이 우선
        for p in folder.glob(pattern):
            by_name[p.name] = p
    return [by_name[name] for name in sorted(by_name)]


def resolve_paths(item: str, repo_root: Path = REPO_ROOT) -> list[Path]:
    """파일명·경로·와일드카드를 실제 파일 경로로 바꿉니다. 없으면 빈 목록."""
    named = find_briefs(repo_root, Path(item).name)
    if named:
        return named
    return [Path(p) for p in sorted(glob.glob(item))]


def _git(*args: str) -> str:
    return subprocess.run(
        ["git", "-c", "core.quotepath=off", *args],
        cwd=REPO_ROOT, check=True, capture_output=True, text=True,
    ).stdout


def _briefs_at(ref: str) -> dict[str, str]:
    """해당 커밋의 {파일명: 내용 해시}."""
    folder: dict[str, str] = {}
    root: dict[str, str] = {}
    for line in _git("ls-tree", "-r", ref).splitlines():
        info, path = line.split("\t", 1)
        parent, _, name = path.rpartition("/")
        if not fnmatch.fnmatch(name, "*_Brief_*.html"):
            continue
        if parent == BRIEFS_DIR_NAME:
            folder[name] = info.split()[2]
        elif parent == "":
            root[name] = info.split()[2]
    return {**folder, **root}


def cmd_changed(args: argparse.Namespace) -> int:
    before, after = _briefs_at(args.base), _briefs_at(args.head)
    names = [
        n for n, blob in after.items()
        if n not in before or (args.include_modified and before[n] != blob)
    ]
    print(" ".join(sorted(names)))
    return 0


def cmd_tidy(_: argparse.Namespace) -> int:
    dest = REPO_ROOT / BRIEFS_DIR_NAME
    moved = []
    for p in sorted(REPO_ROOT.glob("*_Brief_*.html")):
        if not BRIEF_RE.match(p.name):
            continue
        dest.mkdir(exist_ok=True)
        _git("mv", "-f", p.name, f"{BRIEFS_DIR_NAME}/{p.name}")
        moved.append(p.name)
    print(f"[tidy] {BRIEFS_DIR_NAME}/ 로 옮긴 파일: {' '.join(moved) or '없음'}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="브리프 HTML 위치 관리")
    sub = parser.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("changed", help="새로 등록된 호의 파일명 출력")
    c.add_argument("--base", required=True)
    c.add_argument("--head", required=True)
    c.add_argument("--include-modified", action="store_true", help="내용이 바뀐 호도 포함")
    c.set_defaults(func=cmd_changed)
    t = sub.add_parser("tidy", help="루트의 브리프 HTML을 _briefs/ 로 이동")
    t.set_defaults(func=cmd_tidy)
    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
