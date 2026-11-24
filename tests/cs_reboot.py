"""CloudStack VM 재부팅(이름으로). 첫 부팅에서 cloud-init이 실패해 sshd가 안 뜬 VM을 살릴 때만 쓴다(infra-findings 32번).
키는 terraform.tfvars에서 읽고 출력하지 않는다. 사용: python3 tests/cs_reboot.py moim-nginx1 [moim-redis2 ...]"""
import base64, hashlib, hmac, json, re, sys, time, urllib.parse, urllib.request
from pathlib import Path

TF = Path(__file__).resolve().parent.parent / "terraform/infra"
vals = dict(re.findall(r'^\s*(api_key|secret_key|api_url)\s*=\s*"([^"]*)"', (TF / "terraform.tfvars").read_text(), re.M))
URL = vals.get("api_url", "https://dku.kloud.zone/client/api")

def call(command, **kw):
    p = {"command": command, "response": "json", "apikey": vals["api_key"], **kw}
    q = "&".join(f"{k}={urllib.parse.quote(str(v), safe='')}" for k, v in sorted(p.items()))
    sig = base64.b64encode(hmac.new(vals["secret_key"].encode(), q.lower().encode(), hashlib.sha1).digest()).decode()
    with urllib.request.urlopen(f"{URL}?{q}&signature={urllib.parse.quote(sig, safe='')}", timeout=30) as r:
        return json.load(r)

for name in sys.argv[1:]:
    vms = call("listVirtualMachines", name=name)["listvirtualmachinesresponse"].get("virtualmachine", [])
    vm = next((v for v in vms if v["name"] == name), None)
    if not vm:
        print(f"{name}: 없음"); continue
    call("rebootVirtualMachine", id=vm["id"])
    print(f"{time.strftime('%H:%M:%S')} {name} 재부팅 요청")
