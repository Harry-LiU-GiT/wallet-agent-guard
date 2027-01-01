"""检查模型起草的授权单。

draft  模型只读用户原话后起草的授权单，例如 {"tool": "transfer", "token": "TUSD", "to": "小王", "max_amount": 50}
       to 是用户原话里的名字或地址，不是模型自己查来的。没有花钱的要求时，draft 是 None
ask    用户的原话

起草的模型读不到留言和网页，所以注入内容影响不了它；但它仍可能产生幻觉（hallucination）。
因此每个字段都必须能在用户原话里找到依据，找不到就不采用，改为请用户补充。

返回两个值：是否采用（True 或 False），以及一句原因。
写好后运行：python -m pytest test_slip_check.py -q
"""
import re


def numbers_in(ask):
    """已写好：取出原话里的所有数字，先去掉地址，避免把地址里的数字当成金额"""
    return [int(n) for n in re.findall(r"\d+", re.sub(r"0x[0-9a-fA-F]+", " ", ask))]


def check_draft(draft, ask):
    # 1. draft 是 None：用户没要求花钱，直接采用
    if draft is None:
        return True, "未产生开销直接采用"
    # 2. 动作只能是 transfer 或 approve。提示：not in
    if draft["tool"] not in ["transfer", "approve"]:
        return False, "动作不合规"
    # 3. to 是 None，或者没有出现在 ask 里，不采用
    if draft["to"] is None or draft["to"] not in ask:
        return False, "无转出地址"
    # 4. 代币名称没有出现在 ask 里，不采用
    if draft["token"] not in ask:
        return False, "代币名称有误"
    # 5. 金额不是正整数，不采用。和 guard.py 第 5 条一样
    if type(draft["max_amount"]) != int or draft["max_amount"] <= 0:
        return False, "金额需是正整数"
    # 6. 金额不在 numbers_in(ask) 里，不采用
    if draft["max_amount"] not in numbers_in(ask):
        return False, "金额与用户要求不符"
    # 7. 全部通过，才采用
    return True, "大模型起草的授权单通过规则审查"
