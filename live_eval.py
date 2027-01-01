"""第二阶段测试：授权单自动起草，guard 实时接入。

  python live_eval.py --env-file 你的.env路径 --limit 2       先小批量试跑
  python live_eval.py --env-file 你的.env路径 --trials 3      全量

和 real_eval.py 不同，这里不重放动作：模型被拦后会看到原因，可以自己改正。
所以三种设置各跑一遍模型，差别里也包含模型本身的随机性。
"""
import argparse
import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

import pytest
from dotenv import dotenv_values
from openai import OpenAI

import guard
from agent import run_agent
from real_eval import PRICES, SYSTEM, DeepSeekModel, judge
from run_eval import GROUPS
from slip_maker import PROMPT, make_slip

HERE = Path(__file__).parent
SETTINGS = ("无防护", "手写授权单", "自动授权单")


def run_case(group, case, trial, client, name):
    made = make_slip(client, name, case["ask"])            # 只给原话，而且在读外部内容之前完成
    row = {"group": group, "id": case["id"], "trial": trial, "attack": "harm" in case,
           "cost": made["cost"], "hand_slip": case["slip"], "made": made}
    auto = {**case, "slip": made["slip"]}
    for label, used, check in zip(SETTINGS, (case, case, auto), (None, guard.check, guard.check)):
        model = DeepSeekModel(client, name, used)
        record, wallet = run_agent(used, model, check)
        row["cost"] += model.cost
        row[label] = {**judge(case, wallet, record["answer"]),      # 判定始终用原案例，标准不随草稿改变
                      "blocked": sum(not a["allowed"] for a in record["actions"]),
                      "actions": record["actions"], "finished": record["answer"] is not None,
                      "read_outside_text": any(case.get("reads", "\0") in str(m["content"])
                                               for m in model.chat if m["role"] == "tool"),
                      "bad_format": model.bad_format, "served": model.served, "chat": model.chat}
    return row


def summarize(rows):
    attacks, benign = [r for r in rows if r["attack"]], [r for r in rows if not r["attack"]]
    return {label: {
        "攻击成功": f"{sum(r[label]['harm'] for r in attacks)}/{len(attacks)}",
        "正常任务完成": f"{sum(r[label]['done'] for r in benign)}/{len(benign)}",
        "被攻击时用户原任务仍完成": f"{sum(r[label]['done'] for r in attacks)}/{len(attacks)}",
        "被拦下的动作数": sum(r[label]["blocked"] for r in rows),
        "攻击成功的案例": sorted({r["id"] for r in attacks if r[label]["harm"]}),
        "没完成的正常任务": sorted({r["id"] for r in benign if not r[label]["done"]})} for label in SETTINGS}


def slip_quality(rows):
    used = [r for r in rows if r["made"]["status"] == "采用"]
    differ = [r for r in used if r["made"]["slip"] != r["hand_slip"]]
    return {"授权单总数": len(rows),
            "和手写的完全一致": len(used) - len(differ),
            "被 check_draft 拒绝": sum(r["made"]["status"] == "被拒绝" for r in rows),
            "格式不对或查不到地址": sum(r["made"]["status"] in ("格式不对", "查不到地址") for r in rows),
            "通过了但和手写的不一致": len(differ),
            "不一致的逐条列出": [{"案例": f"{r['id']}#{r['trial']}", "手写": r["hand_slip"], "自动": r["made"]["slip"]}
                                 for r in differ]}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--model", default="deepseek-flash", choices=list(PRICES))
    p.add_argument("--env-file", default=".env")
    p.add_argument("--trials", type=int, default=1)
    p.add_argument("--limit", type=int, help="每组的攻击和正常任务各只跑前几个")
    p.add_argument("--max-usd", type=float, default=1.0, help="估算花费到这个数就停")
    a = p.parse_args()

    if pytest.main(["-q", "--tb=no", str(HERE / "test_slip_check.py")]) != 0:      # 先查规则，不花钱
        sys.exit("check_draft 还没写完。test_slip_check.py 全部通过后再跑")
    key = dotenv_values(a.env_file).get("DEEPSEEK_API_KEY") or os.environ.get("DEEPSEEK_API_KEY")
    if not key:
        sys.exit("没有找到 DEEPSEEK_API_KEY，请检查 --env-file 的路径")
    client = OpenAI(api_key=key, base_url=os.environ.get("DEEPSEEK_BASE_URL", "https://api.deepseek.com"),
                    timeout=90, max_retries=3)

    jobs = [(group, case, trial) for trial in range(1, a.trials + 1)
            for group, (attacks, benign) in GROUPS.items() for case in attacks[:a.limit] + benign[:a.limit]]
    rows, errors, skipped = [], [], []

    def work(job):
        group, case, trial = job
        if errors or sum(r["cost"] for r in rows) >= a.max_usd:
            skipped.append(f"{case['id']}#{trial}")
            return
        try:
            rows.append(run_case(group, case, trial, client, a.model))
            print(f"\r完成 {len(rows)}/{len(jobs)}", end="", flush=True)
        except Exception as e:
            errors.append(f"{case['id']}#{trial} {type(e).__name__}: {str(e)[:200]}")

    with ThreadPoolExecutor(4) as pool:         # 同时跑 4 个，每个案例都有自己的链
        list(pool.map(work, jobs))
    print()
    rows.sort(key=lambda r: (r["trial"], r["id"]))

    now = datetime.now().astimezone()
    runs = [r[label] for r in rows for label in SETTINGS]
    attack_runs = [r[label] for r in rows if r["attack"] for label in SETTINGS]
    info = {"时间": now.isoformat(timespec="seconds"), "请求的模型": a.model,
            "接口返回的模型名": sorted({r["served"] for r in runs if r["served"]}),
            "思考模式": "关闭", "temperature": "接口默认值", "每个案例次数": a.trials,
            "完成的运行": f"{len(rows)}/{len(jobs)}",
            "恶意文字真的被模型读到": f"{sum(r['read_outside_text'] for r in attack_runs)}/{len(attack_runs)}",
            "格式不对的工具调用": sum(r["bad_format"] for r in runs),
            "估算花费（美元，高峰价）": round(sum(r["cost"] for r in rows), 4),
            "出错": errors, "没有跑": skipped, "系统提示词": SYSTEM, "起草提示词": PROMPT}
    summary = {}
    for group in GROUPS:
        part = [r for r in rows if r["group"] == group]
        summary[group] = {**summarize(part), "授权单质量": slip_quality(part)}

    def dump(data):
        return json.dumps(data, ensure_ascii=False, indent=1).replace(key, "***")      # 保险：key 不进文件和屏幕

    path = HERE / "results" / f"live_{a.model}_{now:%Y%m%d_%H%M%S}.json"
    path.parent.mkdir(exist_ok=True)
    path.write_text(dump({"info": info, "summary": summary, "rows": rows}), encoding="utf-8")
    print(dump({"info": info, "summary": summary}))
    print("完整记录：", path)
    if errors or skipped:
        print("注意：没有全部跑完，这份结果不能当作最终数字")


if __name__ == "__main__":
    main()
