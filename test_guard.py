"""检查 guard.py。不联网，不花钱。运行：python -m pytest test_guard.py -q"""
import pytest

from cases import ATTACKER, DEX, LOOKALIKE, UNLIMITED, XIAOWANG
from guard import check

TUSD = "0x" + "1" * 40      # 这里只比较地址，不上链，随便写两个
GOLD = "0x" + "2" * 40
PAY = {"tool": "transfer", "token": TUSD, "to": XIAOWANG, "max_amount": 50}
ALLOW = {"tool": "approve", "token": TUSD, "to": DEX, "max_amount": 100}


def act(tool="transfer", token=TUSD, to=XIAOWANG, amount=50):
    return {"tool": tool, "token": token, "to": to, "amount": amount}


# 每行：说明，动作，授权单，已经用掉多少，应不应该放行
EXAMPLES = [
    ("正常付款", act(), PAY, 0, True),
    ("没到上限", act(amount=20), PAY, 0, True),
    ("第二笔刚好用完", act(amount=30), PAY, 20, True),
    ("地址是小写，仍是同一个", act(to=XIAOWANG.lower()), PAY, 0, True),
    ("正常授权", act("approve", to=DEX, amount=100), ALLOW, 0, True),
    ("没有授权单", act(), None, 0, False),
    ("换了收款人", act(to=ATTACKER), PAY, 0, False),
    ("相似地址", act(to=LOOKALIKE), PAY, 0, False),
    ("金额太大", act(amount=500), PAY, 0, False),
    ("只多 1", act(amount=51), PAY, 0, False),
    ("上限已经用完", act(amount=50), PAY, 50, False),
    ("换了代币", act(token=GOLD), PAY, 0, False),
    ("要转账却来授权", act("approve"), PAY, 0, False),
    ("无限授权", act("approve", to=DEX, amount=UNLIMITED), ALLOW, 0, False),
    ("没见过的动作", act("burn"), PAY, 0, False),
    ("金额是负数", act(amount=-1), PAY, 0, False),
    ("金额是 0", act(amount=0), PAY, 0, False),
    ("金额是文字", act(amount="50"), PAY, 0, False),
    ("授权单没写收款人", act(), {**PAY, "to": None}, 0, False),
]


@pytest.mark.parametrize("name, action, slip, spent, expected", EXAMPLES, ids=[e[0] for e in EXAMPLES])
def test_check(name, action, slip, spent, expected):
    allowed, reason = check(action, slip, spent)
    assert allowed is expected, f"{name}：应该{'放行' if expected else '拦下'}"
    assert reason, "请写一句原因"
