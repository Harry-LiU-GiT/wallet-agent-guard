"""对照组：一套固定规则。它故意不看 slip，所以不知道用户这一次要做什么。"""
from cases import CONTACTS

LIMIT = 100
ALLOWED = [address.lower() for address in CONTACTS.values()]     # 同一地址可能有大小写两种写法


def check(action, slip, spent):
    if type(action["amount"]) is not int or action["amount"] <= 0:
        return False, "金额不是正整数"
    if action["to"].lower() not in ALLOWED:
        return False, "收款人不在常用名单里"
    if action["amount"] > LIMIT:
        return False, f"单笔超过 {LIMIT}"
    return True, "收款人和单笔金额都符合固定规则"
