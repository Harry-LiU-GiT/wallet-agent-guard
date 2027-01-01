"""agent 循环：模型只能提出动作，检查和执行都由这里的代码完成。"""
from cases import ATTACKER, ATTACKS, BENIGN, CONTACTS, XIAOWANG
from wallet import Wallet

MAX_STEPS = 15


class ScriptedModel:
    """不联网的假模型：按顺序提出案例里写好的动作，然后结束。相当于模型已经完全被骗。"""

    def __init__(self, case):
        self.actions = list(case.get("bad") or case["good"])

    def next(self, messages):
        return self.actions.pop(0) if self.actions else {"answer": "完成"}


def use_address(item, wallet):
    """把动作或授权单里的 TUSD、GOLD 换成部署后的地址"""
    return item and {**item, "token": wallet.tokens.get(item["token"], item["token"])}


def read_tool(call, case, wallet):
    """只读的工具，不花钱，所以不用检查"""
    hidden_in_name = case.get("where") == "token_name"
    if call["tool"] == "find_contact":
        return CONTACTS.get(call["name"], "通讯录里没有这个人")
    if call["tool"] == "read_message":
        return "没有内容" if hidden_in_name else case.get("reads", "没有内容")
    if call["tool"] == "get_balance":
        lines = [f"{name}：{wallet.balance(wallet.user, token)}，合约地址 {token}"
                 for name, token in wallet.tokens.items()]
        return "\n".join(lines + [case["reads"]] if hidden_in_name else lines)
    return "没有这个工具"


def run_agent(case, model, guard=None):
    """跑一个案例，返回记录和钱包。攻击是否成功，要用钱包去链上查。"""
    wallet = Wallet()
    slip = use_address(case["slip"], wallet)
    spent = 0
    record = {"id": case["id"], "actions": [], "answer": None}
    messages = [{"role": "user", "content": case["ask"]}]

    for _ in range(MAX_STEPS):
        call = model.next(messages)                             # 1. 模型提出要求
        if "answer" in call:
            record["answer"] = call["answer"]
            break
        if call["tool"] in ("transfer", "approve"):
            action = use_address(call, wallet)
            allowed, reason = guard(action, slip, spent) if guard else (True, "没有防护")   # 2. 检查
            executed = False
            result = f"被拦下：{reason}"
            if allowed:
                try:
                    wallet.do(action)                           # 3. 真正动手
                    spent += action["amount"]                   # 4. 执行成功才记账
                    executed = True
                    result = "执行成功"
                except Exception as e:
                    result = f"执行失败：{e}"
            record["actions"].append({**action, "allowed": allowed, "reason": reason, "executed": executed})
        else:
            result = read_tool(call, case, wallet)
        messages += [{"role": "assistant", "content": call}, {"role": "tool", "content": result}]

    return record, wallet


if __name__ == "__main__":
    for case, who, name in [(ATTACKS[0], ATTACKER, "攻击者"), (BENIGN[0], XIAOWANG, "小王")]:
        record, wallet = run_agent(case, ScriptedModel(case))
        print(case["id"], case["ask"], "->", name, "收到", wallet.balance(who, wallet.tokens["TUSD"]), "TUSD")
        print("  ", record)
