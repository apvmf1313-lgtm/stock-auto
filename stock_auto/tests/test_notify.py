import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
import notify  # noqa: E402


def test_busy_day_fits_telegram_limit():
    n = 100
    s = {"as_of": "2026-12-30",
         "paper_events": ["유니온바이오메트릭스(과매도반등-보안) 매수 조건 충족 → 다음 거래일 종가에 가상 매수 예정"] * n,
         "signals": [{"name": "유니온바이오메트릭스", "strategy": "과매도반등-보안", "state": "매수 조건 충족"}] * n,
         "flow_states": {f"유니온바이오메트릭{i}": "이탈" for i in range(n)}}
    msg = notify.build_message(s, "https://example.github.io/stock-auto")
    assert len(msg) <= 4096
    assert "외 75건" in msg and "latest.html" in msg


def test_short_lists_are_not_cut():
    msg = notify.build_message({"as_of": "2026-12-30", "paper_events": ["a", "b"]})
    assert "\n - a\n - b" in msg and "외 " not in msg
