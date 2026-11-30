#!/usr/bin/env python3
"""같은 날 두 번 실행 방지 + 실행 시간대 확인 (외부 알람과 GitHub 예약 실행을 함께 쓰기 위한 장치).

  python run_guard.py check orders --docs ../docs   # 실행해도 되면 run=true, 아니면 run=false
  python run_guard.py mark  orders --docs ../docs   # 오늘 실행했다고 docs/run_marks.json 에 기록

- 기준 시각은 한국 시간(KST).
- 평일 + 정해진 시간대 안에서, 오늘 아직 실행 기록이 없을 때만 run=true.
- FORCE=true(Actions 화면에서 수동 실행 시 '강제 실행' 체크)면 위 조건을 무시한다.
  (주문은 broker_ledger 의 예약별 done 기록 덕분에 강제로 다시 돌려도 같은 예약을 두 번 넣지 않는다.)
표준 라이브러리만 사용(패키지 설치 전에 실행).
"""
from __future__ import annotations

import datetime as dt
import json
import os
import pathlib
import sys

KST = dt.timezone(dt.timedelta(hours=9))
# 작업별 허용 시간대(KST, 시작 포함·끝 미포함)
WINDOWS = {
    "orders": (dt.time(9, 0), dt.time(15, 0)),     # 장중에만 시장가 주문
    "daily": (dt.time(18, 0), dt.time(23, 59)),    # 장 마감·수급 집계 후 리포트
}


def decide(job: str, now: dt.datetime, marks: dict, force: bool = False) -> tuple[bool, str]:
    if job not in WINDOWS:
        raise ValueError(f"알 수 없는 작업: {job}")
    if force:
        return True, "강제 실행"
    now = now.astimezone(KST)
    today = now.date().isoformat()
    if now.weekday() >= 5:
        return False, f"주말({today}) — 건너뜀"
    start, end = WINDOWS[job]
    if not (start <= now.time() < end):
        return False, f"허용 시간대({start:%H:%M}~{end:%H:%M} KST) 밖({now:%H:%M}) — 건너뜀"
    if marks.get(job) == today:
        return False, f"오늘({today}) 이미 실행됨 — 중복 실행 건너뜀"
    return True, f"{today} {now:%H:%M} KST 실행"


def load_marks(path: pathlib.Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, ValueError):
        return {}


def main(argv: list[str]) -> int:
    if len(argv) < 2 or argv[0] not in ("check", "mark"):
        print(__doc__)
        return 2
    cmd, job = argv[0], argv[1]
    docs = pathlib.Path(argv[argv.index("--docs") + 1]) if "--docs" in argv else pathlib.Path("../docs")
    path = docs / "run_marks.json"
    marks = load_marks(path)
    now = dt.datetime.now(KST)
    if cmd == "mark":
        marks[job] = now.date().isoformat()
        path.write_text(json.dumps(marks, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(f"기록: {job} = {marks[job]}")
        return 0
    ok, why = decide(job, now, marks, os.environ.get("FORCE", "").lower() == "true")
    print(why)
    out = os.environ.get("GITHUB_OUTPUT")
    if out:
        with open(out, "a", encoding="utf-8") as f:
            f.write(f"run={'true' if ok else 'false'}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
