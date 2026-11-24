# 모임장부 인프라 규칙. terraform plan 결과(JSON)를 검사한다.
#   terraform show -json infra.tfplan > plan.json && conftest test plan.json -p ../policy
package main

import rego.v1

resources := [r | some r in input.resource_changes; r.change.actions[_] != "delete"]

after(r) := r.change.after

# 1. SSH(22)를 아무 데서나(0.0.0.0/0) 들어오게 열지 않는다
deny contains msg if {
	some r in resources
	r.type == "cloudstack_network_acl_rule"
	some rule in after(r).rule
	object.get(rule, "traffic_type", "ingress") == "ingress"
	"0.0.0.0/0" in rule.cidr_list
	"22" in object.get(rule, "ports", [])
	msg := sprintf("%s: SSH(22)를 0.0.0.0/0에 열면 안 된다", [r.address])
}

# 2. DB(5432)와 Redis(6379)는 공인 IP로 내보내지 않는다
deny contains msg if {
	some r in resources
	r.type == "cloudstack_port_forward"
	some f in after(r).forward
	f.private_port in {5432, 6379}
	msg := sprintf("%s: DB·Redis 포트(%d)를 포트포워딩하면 안 된다", [r.address, f.private_port])
}

deny contains msg if {
	some r in resources
	r.type == "cloudstack_loadbalancer_rule"
	not after(r).public_port in {80, 443}
	msg := sprintf("%s: 로드 밸런서는 80/443만 연다 (지금 %d)", [r.address, after(r).public_port])
}

# 3. 모든 자원 이름은 moim- 으로 시작한다 (누가 만든 자원인지 구분)
deny contains msg if {
	some r in resources
	name := object.get(after(r), "name", null)
	is_string(name)
	not startswith(name, "moim-")
	msg := sprintf("%s: 이름 '%s'가 moim- 으로 시작하지 않는다", [r.address, name])
}

# 4. VM 크기 상한: 20GB 넘는 루트 디스크, 15대 넘는 VM은 막는다
deny contains msg if {
	some r in resources
	r.type == "cloudstack_instance"
	object.get(after(r), "root_disk_size", 0) > 20
	msg := sprintf("%s: 루트 디스크는 20GB까지", [r.address])
}

deny contains msg if {
	n := count([r | some r in resources; r.type == "cloudstack_instance"])
	n > 15
	msg := sprintf("VM이 %d대다. 한도는 15대", [n])
}

# 5. 지운 VM이 휴지통에 남아 쿼터를 잡아먹지 않게 expunge를 켠다
deny contains msg if {
	some r in resources
	r.type == "cloudstack_instance"
	not after(r).expunge
	msg := sprintf("%s: expunge = true가 필요하다", [r.address])
}
