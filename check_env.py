"""检查电脑环境：在本地模拟链上发一个测试代币，再转一笔。不联网，不花钱。"""
import sys

if sys.version_info < (3, 10):
    sys.exit("Python 版本是 " + sys.version.split()[0] + "，需要 3.10 或更新。请装新版后重建 .venv")

import json
import warnings
from pathlib import Path

warnings.filterwarnings("ignore")
try:
    from web3 import EthereumTesterProvider, Web3
    import dotenv, openai, pytest
except ImportError as e:
    sys.exit("缺少安装包：" + str(e) + "\n先运行 source .venv/bin/activate，再运行 pip install -r requirements.txt")

chain = Web3(EthereumTesterProvider())          # 一条只存在于内存里的链
user, friend = chain.eth.accounts[:2]           # 自带的测试账户，没有真钱
info = json.loads((Path(__file__).parent / "token/TestToken.json").read_text())

contract = chain.eth.contract(abi=info["abi"], bytecode=info["bytecode"])
tx = contract.constructor("Test USD", "TUSD", 1000 * 10**18).transact({"from": user})
address = chain.eth.wait_for_transaction_receipt(tx).contractAddress
token = chain.eth.contract(address=address, abi=info["abi"])

tx = token.functions.transfer(friend, 50 * 10**18).transact({"from": user})
chain.eth.wait_for_transaction_receipt(tx)
left = token.functions.balanceOf(user).call() // 10**18
got = token.functions.balanceOf(friend).call() // 10**18
print("用户剩余", left, "TUSD，朋友收到", got, "TUSD")
print("环境正常，可以开始第 1 步" if (left, got) == (950, 50) else "结果不对，把上面的输出发给 Claude")
