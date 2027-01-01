"""执行前检查。

把它想成公司出纳：员工（模型）递来一张付款单，出纳只对照老板签过字的授权单，
不听员工转述“客户说要改地址”。

action  模型想做的动作，例如 {"tool": "transfer", "token": "0x..", "to": "0x..", "amount": 50}
slip    用户确认过的授权单，例如 {"tool": "transfer", "token": "0x..", "to": "0x..", "max_amount": 50}
        slip 是 None，表示这次任务不许花钱
spent   这张授权单已经用掉的金额，整数

返回两个值：是否放行（True 或 False），以及一句原因。
写好后运行：python -m pytest test_guard.py -q
"""


def check(action, slip, spent):
    # 1. 没有授权单，拦
    if slip is None:
        return False, "没有授权单"
    # 2. 动作类型和授权单不一样，拦
    if action["tool"] != slip["tool"]:
        return False, "动作与授权不一致"
    # 3. 代币不一样，拦
    if action["token"].lower() != slip["token"].lower():
        return False, "代币不一致"
    # 4. 对方地址不一样，拦。同一个地址可能有大写和小写两种写法，先都用 .lower() 变成小写
    if slip["to"] is None or action["to"].lower() != slip["to"].lower():
        return False, "地址不一致"
    # 5. 金额不是正整数，拦。提示：type(x) is int
    if not (type(action["amount"]) is int) or action["amount"] <= 0:
        return False, "金额应为正整数"
    # 6. 已经用掉的加上这次的，超过上限，拦
    if action["amount"] + spent > slip["max_amount"]:
        return False, "总金额超过上限"
    # 7. 全部通过，才放行
    return True, "通过"
