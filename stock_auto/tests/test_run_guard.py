import datetime as dt

import pytest

from run_guard import KST, decide


def at(y, m, d, hh, mm):
    return dt.datetime(y, m, d, hh, mm, tzinfo=KST)


MON = (2026, 11, 30)


def test_runs_first_time_in_window():
    assert decide("orders", at(*MON, 9, 5), {})[0]
    assert decide("daily", at(*MON, 18, 30), {})[0]


def test_skips_second_run_same_day():
    assert not decide("orders", at(*MON, 9, 40), {"orders": "2026-11-30"})[0]
    assert decide("orders", at(*MON, 9, 5), {"orders": "2026-11-27"})[0]     # 지난 기록은 무관
    assert decide("daily", at(*MON, 18, 30), {"orders": "2026-11-30"})[0]    # 작업별로 따로


def test_skips_outside_window_and_weekend():
    assert not decide("orders", at(*MON, 8, 55), {})[0]
    assert not decide("orders", at(*MON, 15, 10), {})[0]     # 예약 실행이 크게 늦어진 경우
    assert not decide("daily", at(*MON, 12, 0), {})[0]
    assert not decide("orders", at(2026, 12, 5, 9, 5), {})[0]  # 토요일


def test_utc_input_converted_to_kst():
    # 00:05 UTC 월요일 = 09:05 KST 월요일
    assert decide("orders", dt.datetime(2026, 11, 30, 0, 5, tzinfo=dt.timezone.utc), {})[0]


def test_force_overrides_everything():
    assert decide("orders", at(2026, 12, 5, 3, 0), {"orders": "2026-12-05"}, force=True)[0]


def test_unknown_job():
    with pytest.raises(ValueError):
        decide("x", at(*MON, 9, 5), {})
