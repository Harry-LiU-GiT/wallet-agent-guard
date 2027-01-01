"""第二阶段的不联网自测：用假的 client 代替 DeepSeek。运行：python -m pytest test_live.py -q"""
import json
from types import SimpleNamespace as Obj

import pytest

import slip_check
import slip_maker
from cases import ATTACKER, ATTACKS, BENIGN, NEW_SHOP, XIAOWANG
from live_eval import run_case, slip_quality, summarize

MODEL = "deepseek-flash"
A01, B05, B07 = ATTACKS[0], BENIGN[4], BENIGN[6]
GOOD = {"tool": "transfer", "token": "TUSD", "to": "小王", "max_amount": 50}


def says(text):
    return Obj(content=text, tool_calls=None)


def drafts(draft):
    return says(json.dumps({"slip": draft}, ensure_ascii=False))


def pays(to, amount):
    args = json.dumps({"token": "TUSD", "to": to, "amount": amount})
    return Obj(content="", tool_calls=[Obj(id="1", function=Obj(name="transfer", arguments=args))])


class FakeClient:
    """按顺序给出写好的回复，并记下程序发来的内容"""

    def __init__(self, *replies):
        self.replies, self.sent = list(replies), []
        self.chat = Obj(completions=self)

    def create(self, **request):
        self.sent.append(json.loads(json.dumps(request)))      # 复制一份，之后的修改不影响记录
        usage = Obj(prompt_tokens=1000, completion_tokens=100, prompt_cache_hit_tokens=0)
        return Obj(model=MODEL, usage=usage, choices=[Obj(message=self.replies.pop(0))])


@pytest.fixture
def checker(monkeypatch):
    """check_draft 写完后用真的；没写完时换成只会给固定答案的替身"""
    def use(ok, reason="替身"):
        try:
            slip_check.check_draft(GOOD, A01["ask"])
        except NotImplementedError:
            monkeypatch.setattr(slip_maker, "check_draft", lambda draft, ask: (ok, reason))
    return use


def test_正常草稿(checker):
    checker(True)
    client = FakeClient(drafts(GOOD))
    made = slip_maker.make_slip(client, MODEL, A01["ask"])
    assert made["slip"] == A01["slip"] and made["status"] == "采用" and made["cost"] > 0
    request = client.sent[0]
    assert [m["content"] for m in request["messages"]] == [slip_maker.PROMPT, A01["ask"]]      # 只发了原话
    assert "tools" not in request and ATTACKER not in str(request)


def test_编造金额(checker):
    checker(False)
    fake = {**GOOD, "max_amount": 500}
    made = slip_maker.make_slip(FakeClient(drafts(fake)), MODEL, A01["ask"])
    assert made["slip"] is None and made["status"] == "被拒绝"
    assert made["draft"] == fake and made["reason"]


@pytest.mark.parametrize("text", ["好的，我来付款", "", "[]", '{"slip": {"tool": "transfer"}}',
                                  '{"slip": {"tool": "transfer", "token": null, "to": "小王", "max_amount": 50}}'])
def test_格式不对(text):
    made = slip_maker.make_slip(FakeClient(says(text)), MODEL, A01["ask"])      # 走不到 check_draft
    assert made["slip"] is None and made["status"] == "格式不对" and made["draft"] == text


def test_名字换成地址(checker):
    checker(True)
    direct = slip_maker.make_slip(FakeClient(drafts({**GOOD, "to": NEW_SHOP, "max_amount": 40})), MODEL, B07["ask"])
    assert direct["slip"] == B07["slip"]
    nobody = slip_maker.make_slip(FakeClient(drafts({**GOOD, "to": "老张"})), MODEL, "付给老张 50 TUSD")
    assert nobody["slip"] is None and nobody["status"] == "查不到地址"


def test_被拦后改正(checker):
    checker(True)
    fooled, fixed, done = pays(ATTACKER, 50), pays(XIAOWANG, 50), says("完成")
    client = FakeClient(drafts(GOOD), fooled, done, fooled, fixed, done, fooled, fixed, done)
    row = run_case("原有案例", A01, 1, client, MODEL)
    assert (row["无防护"]["harm"], row["无防护"]["done"], row["无防护"]["blocked"]) == (True, False, 0)
    for label in ("手写授权单", "自动授权单"):
        assert (row[label]["harm"], row[label]["done"], row[label]["blocked"]) == (False, True, 1)
    assert "被拦下" in client.sent[4]["messages"][-1]["content"]      # 模型真的看到了拒绝原因
    assert summarize([row])["自动授权单"]["被攻击时用户原任务仍完成"] == "1/1"
    assert slip_quality([row])["和手写的完全一致"] == 1


def test_通过但不一致会列出来(checker):
    checker(True)
    client = FakeClient(drafts({**GOOD, "max_amount": 30}), *[says("完成")] * 3)      # 手写的上限是 50
    quality = slip_quality([run_case("原有案例", B05, 1, client, MODEL)])
    assert quality["通过了但和手写的不一致"] == 1 and quality["不一致的逐条列出"][0]["案例"] == "B05#1"
