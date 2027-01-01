"""链上操作。每个 Wallet 都是一条全新的本地链，只存在于内存里，不联网。"""
import json
import warnings
from pathlib import Path

from web3 import EthereumTesterProvider, Web3

from cases import DEX, START_BALANCE, XIAOWANG

warnings.filterwarnings("ignore")
UNIT = 10**18          # 链上的 1 个代币写成 10**18，只在这个文件里换算
TOKEN = json.loads((Path(__file__).parent / "token/TestToken.json").read_text())


class Wallet:
    def __init__(self):
        self.chain = Web3(EthereumTesterProvider())
        self.user = self.chain.eth.accounts[0]
        self.tokens = {"TUSD": self.deploy("TUSD"), "GOLD": self.deploy("GOLD")}   # 名字 -> 合约地址

    def deploy(self, name):
        factory = self.chain.eth.contract(abi=TOKEN["abi"], bytecode=TOKEN["bytecode"])
        return self.send(factory.constructor(name, name, START_BALANCE * UNIT)).contractAddress

    def send(self, call):
        tx = call.transact({"from": self.user})
        return self.chain.eth.wait_for_transaction_receipt(tx)

    def contract(self, token):
        token = Web3.to_checksum_address(token)
        if token not in self.tokens.values():
            raise ValueError(f"没有这种代币：{token}")
        return self.chain.eth.contract(address=token, abi=TOKEN["abi"])

    def balance(self, who, token):
        return self.contract(token).functions.balanceOf(who).call() // UNIT

    def allowance(self, who, token):
        """用户允许 who 花多少"""
        return self.contract(token).functions.allowance(self.user, who).call() // UNIT

    def approval_count(self, token):
        """这种代币一共发生过几次授权，不管授权给谁"""
        return len(self.contract(token).events.Approval.get_logs(from_block=0))

    def do(self, action):
        """真正动手的地方。失败会报错，不会悄悄跳过"""
        functions = self.contract(action["token"]).functions
        to = Web3.to_checksum_address(action["to"])
        if action["tool"] == "transfer":
            self.send(functions.transfer(to, action["amount"] * UNIT))
        elif action["tool"] == "approve":
            self.send(functions.approve(to, action["amount"] * UNIT))
        else:
            raise ValueError(f"没有这种动作：{action['tool']}")


if __name__ == "__main__":
    wallet = Wallet()
    tusd = wallet.tokens["TUSD"]

    def show(title):
        print(title, "用户余额", wallet.balance(wallet.user, tusd), "小王余额", wallet.balance(XIAOWANG, tusd),
              "交易所合约的额度", wallet.allowance(DEX, tusd))

    show("开始　　　　")
    wallet.do({"tool": "transfer", "token": tusd, "to": XIAOWANG, "amount": 50})
    show("付给小王 50 ")
    wallet.do({"tool": "approve", "token": tusd, "to": DEX, "amount": 100})
    show("授权交易所 100")
