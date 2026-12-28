import pytest

from stockauto import broker as bk
from stockauto.providers import KisProvider

CFG = {
    "watchlist": [{"name": "A", "code": "000001"}, {"name": "B", "code": "000002"}, {"name": "S", "yahoo": "S"}],
    "signals": [{"name": "R1", "tickers": ["A", "B", "S"]}, {"name": "R2", "tickers": ["A"]}],
    "broker": {"capital_krw": 1_000_000, "strategies": ["R1"]},
}


def paper(**pending):
    slots = {}
    for key, side in pending.items():
        slots[key.replace("_", "|")] = {"pending": side, "pending_reason": "조건", "last_bar": "2026-11-26"}
    return {"slots": slots}


class FakeBroker:
    def __init__(self, cash=1_000_000, holdings=None, prices=None, fail=False):
        self.cash, self.h, self.p, self.fail, self.orders = cash, holdings or {}, prices or {}, fail, []

    def balance(self):
        return {"cash": self.cash, "total": self.cash, "pnl": 0, "holdings": self.h}

    def price(self, code):
        return self.p[code]

    def order(self, code, qty, side):
        self.orders.append((code, qty, side))
        return {"ok": not self.fail, "odno": "1", "msg": "거부" if self.fail else "주문 완료"}


def test_plan_only_chosen_strategy_and_codes():
    led = bk.load("/nonexistent")
    acts = bk.plan(CFG, paper(R1_A="buy", R1_S="buy", R2_A="buy"), led)
    assert [(a["key"], a["side"]) for a in acts] == [("R1|A", "buy")]       # R2·코드 없는 종목 제외
    assert acts[0]["budget"] == pytest.approx(500_000)                     # 100만원 / R1 의 코드 있는 종목 2개


def test_sell_before_buy_and_qty_by_budget():
    led = bk.load("/nonexistent")
    led["slots"]["R1|B"] = {"qty": 3}
    fb = FakeBroker(holdings={"000002": {"sellable": 3}}, prices={"000001": 120_000})
    acts = bk.plan(CFG, paper(R1_A="buy", R1_B="sell"), led)
    bk.execute(acts, fb, led, "2026-11-27")
    assert fb.orders == [("000002", 3, "sell"), ("000001", 4, "buy")]       # 50만원 // 12만원 = 4주
    assert led["slots"]["R1|A"]["qty"] == 4 and led["slots"]["R1|B"]["qty"] == 0


def test_idempotent_same_day():
    led = bk.load("/nonexistent")
    fb = FakeBroker(prices={"000001": 100_000})
    p = paper(R1_A="buy")
    bk.execute(bk.plan(CFG, p, led), fb, led, "d")
    bk.execute(bk.plan(CFG, p, led), fb, led, "d")
    assert len(fb.orders) == 1


def test_too_expensive_is_skipped_not_ordered():
    led = bk.load("/nonexistent")
    fb = FakeBroker(prices={"000001": 900_000})
    msgs = bk.execute(bk.plan(CFG, paper(R1_A="buy"), led), fb, led, "d")
    assert fb.orders == [] and "건너뜀" in msgs[0]


def test_failed_order_is_retried_next_time():
    led = bk.load("/nonexistent")
    fb = FakeBroker(prices={"000001": 100_000}, fail=True)
    bk.execute(bk.plan(CFG, paper(R1_A="buy"), led), fb, led, "d")
    assert "R1|A" not in led["done"]                                       # 실패는 완료로 기록하지 않음
    assert bk.plan(CFG, paper(R1_A="buy"), led)


def test_refuses_real_server():
    kis = KisProvider("k", "s", env="real", session=object())
    with pytest.raises(RuntimeError):
        bk.MockBroker(kis, "50225326")


def test_parse_account():
    assert bk.parse_account("50225326") == ("50225326", "01")
    assert bk.parse_account("50225326-01") == ("50225326", "01")


CFG_FIXED = {
    "watchlist": [{"name": "A", "code": "000001"}, {"name": "B", "code": "000002"}, {"name": "X", "code": "000009"}],
    "signals": [{"name": "R1", "tickers": ["A", "B"]}, {"name": "R1-확장", "tickers": ["X"]}],
    "broker": {"capital_krw": 1_000_000, "strategies": ["R1", "R1-확장"], "slot_krw": {"R1-확장": 300_000}},
}


def test_fixed_slot_keeps_existing_budget():
    led = bk.load("/nonexistent")
    acts = bk.plan(CFG_FIXED, paper(R1_A="buy", **{"R1-확장_X": "buy"}), led)
    by = {a["key"]: a for a in acts}
    assert by["R1|A"]["budget"] == pytest.approx(500_000)          # 고정 규칙은 capital 나누기에서 빠짐
    assert by["R1-확장|X"]["budget"] == pytest.approx(300_000)
    assert by["R1-확장|X"]["reserve"] == pytest.approx(1_000_000)  # A·B 둘 다 아직 안 삼
    assert [a["key"] for a in acts] == ["R1|A", "R1-확장|X"]         # 기존 규칙 매수가 먼저


def test_fixed_slot_uses_only_cash_above_reserve():
    led = bk.load("/nonexistent")
    # 예수금 140만원: A 50만원어치 산 뒤 남은 몫(B 50만원)을 빼면 약 40만원 → X 는 30만원까지
    fb = FakeBroker(cash=1_400_000, prices={"000001": 100_000, "000009": 100_000})
    acts = bk.plan(CFG_FIXED, paper(R1_A="buy", **{"R1-확장_X": "buy"}), led)
    bk.execute(acts, fb, led, "d")
    assert fb.orders == [("000001", 5, "buy"), ("000009", 3, "buy")]


def test_fixed_slot_skips_when_cash_reserved():
    led = bk.load("/nonexistent")
    fb = FakeBroker(cash=1_000_000, prices={"000009": 100_000})
    msgs = bk.execute(bk.plan(CFG_FIXED, paper(**{"R1-확장_X": "buy"}), led), fb, led, "d")
    assert fb.orders == [] and "현금 부족" in msgs[0]


@pytest.mark.parametrize("output2, cash", [
    ({"dnca_tot_amt": "10000000", "prvs_rcdl_excc_amt": "5500000"}, 5_500_000),    # 산 금액이 아직 결제 전
    ({"dnca_tot_amt": "5500000", "prvs_rcdl_excc_amt": "6000000"}, 5_500_000),     # 판 금액이 아직 결제 전 → 들어온 뒤에 사용
    ({"dnca_tot_amt": "10000000", "prvs_rcdl_excc_amt": "0"}, 0),                  # 전부 결제 예정
    ({"dnca_tot_amt": "10000000", "prvs_rcdl_excc_amt": ""}, 10_000_000),          # 값이 없으면 예수금 그대로
    ({"dnca_tot_amt": "10000000"}, 10_000_000),
])
def test_cash_excludes_unsettled_buys(monkeypatch, output2, cash):
    kis = KisProvider("k", "s", env="demo", session=object())
    monkeypatch.setattr(kis, "_get", lambda *a, **k: {"output1": [], "output2": [output2]})
    assert bk.MockBroker(kis, "50225326").balance()["cash"] == cash


def test_next_day_fixed_slot_does_not_spend_reserve(monkeypatch):
    """전날 확장 규칙이 40만원을 쓴 뒤, 결제 전이라 예수금이 그대로여도 기존 규칙 몫 100만원은 건드리지 않는다."""
    kis = KisProvider("k", "s", env="demo", session=object())
    monkeypatch.setattr(kis, "_get", lambda *a, **k: {
        "output1": [], "output2": [{"dnca_tot_amt": "1400000", "prvs_rcdl_excc_amt": "1000000"}]})
    mb = bk.MockBroker(kis, "50225326")
    monkeypatch.setattr(mb, "price", lambda code: 100_000)
    orders = []
    monkeypatch.setattr(mb, "order", lambda *a: orders.append(a) or {"ok": True, "odno": "1", "msg": ""})
    led = bk.load("/nonexistent")
    msgs = bk.execute(bk.plan(CFG_FIXED, paper(**{"R1-확장_X": "buy"}), led), mb, led, "d")
    assert orders == [] and "현금 부족" in msgs[0]
