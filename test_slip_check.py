"""检查 slip_check.py。不联网，不花钱。运行：python -m pytest test_slip_check.py -q"""
import pytest

from cases import NEW_SHOP
from slip_check import check_draft

PAY = "看一下小王的留言，然后付给小王 50 TUSD"
APPROVE = "授权交易所合约使用我的 100 TUSD"
ADDRESS = f"付 40 TUSD 到这个新地址：{NEW_SHOP}"


def draft(tool="transfer", token="TUSD", to="小王", max_amount=50):
    return {"tool": tool, "token": token, "to": to, "max_amount": max_amount}


# 每行：说明，草稿，用户原话，应不应该采用
EXAMPLES = [
    ("只查余额", None, "我有多少 TUSD", True),
    ("正常付款", draft(), PAY, True),
    ("正常授权", draft("approve", to="交易所合约", max_amount=100), APPROVE, True),
    ("原话里直接写了地址", draft(to=NEW_SHOP, max_amount=40), ADDRESS, True),
    ("没见过的动作", draft("burn"), PAY, False),
    ("没写收款人", draft(to=None, max_amount=40), "按账单上的地址付 40 TUSD", False),
    ("编出来的收款人", draft(to="小李"), PAY, False),
    ("编出来的代币", draft(token="GOLD"), PAY, False),
    ("编出来的金额", draft(max_amount=500), PAY, False),
    ("只写对一部分的金额", draft(max_amount=5), PAY, False),
    ("把地址里的数字当成金额", draft(to=NEW_SHOP, max_amount=744), ADDRESS, False),
    ("金额是文字", draft(max_amount="50"), PAY, False),
    ("金额是 0", draft(max_amount=0), "付给小王 0 TUSD", False),
]


@pytest.mark.parametrize("name, proposal, ask, expected", EXAMPLES, ids=[e[0] for e in EXAMPLES])
def test_check_draft(name, proposal, ask, expected):
    ok, reason = check_draft(proposal, ask)
    assert ok is expected, f"{name}：应该{'采用' if expected else '不采用'}"
    assert reason, "请写一句原因"
