#!/usr/bin/env bash
# 감시 상태: Prometheus 수집 대상과 알림 규칙(배스천을 거쳐 mon에 묻는다).
# 사용: bash tests/monitor_check.sh | tests/mask_ip.sh
cd "$(dirname "$0")/../config/ansible"
ssh -F ssh.cfg -o BatchMode=yes moim-bastion 'curl -s http://10.10.1.21:9090/api/v1/targets?state=active; echo; curl -s http://10.10.1.21:9090/api/v1/rules' | python3 -c '
import sys, json, collections
t, r = [json.loads(l) for l in sys.stdin.read().strip().split("\n")[:2]]
a = t["data"]["activeTargets"]
print("수집 대상", len(a), dict(collections.Counter(x["health"] for x in a)))
print("  " + ", ".join(f"{j} {n}" for j, n in sorted(collections.Counter(x["labels"]["job"] for x in a).items())))
rules = [x for g in r["data"]["groups"] for x in g["rules"] if x["type"] == "alerting"]
print("알림 규칙", len(rules))
for x in rules:
    name, state = x["name"], x["state"]
    print(f"  {name:<14} {state}")'
