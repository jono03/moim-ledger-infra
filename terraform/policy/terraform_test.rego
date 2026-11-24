# 규칙이 실제로 걸러내는지 일부러 어긴 입력으로 시험한다: conftest verify -p .
package main

import rego.v1

acl(rules) := {"resource_changes": [{
	"address": "cloudstack_network_acl_rule.bad",
	"type": "cloudstack_network_acl_rule",
	"change": {"actions": ["create"], "after": {"rule": rules}},
}]}

test_ssh_open_to_world_denied if {
	count(deny) > 0 with input as acl([{"traffic_type": "ingress", "cidr_list": ["0.0.0.0/0"], "ports": ["22"], "protocol": "tcp"}])
}

test_ssh_from_vpn_allowed if {
	count(deny) == 0 with input as acl([{"traffic_type": "ingress", "cidr_list": ["10.100.0.0/16"], "ports": ["22"], "protocol": "tcp"}])
}

test_db_port_forward_denied if {
	count(deny) > 0 with input as {"resource_changes": [{
		"address": "cloudstack_port_forward.bad", "type": "cloudstack_port_forward",
		"change": {"actions": ["create"], "after": {"forward": [{"private_port": 5432, "public_port": 5432}]}},
	}]}
}

test_name_without_prefix_denied if {
	count(deny) > 0 with input as {"resource_changes": [{
		"address": "cloudstack_vpc.x", "type": "cloudstack_vpc",
		"change": {"actions": ["create"], "after": {"name": "test-vpc"}},
	}]}
}

test_big_root_disk_denied if {
	count(deny) > 0 with input as {"resource_changes": [{
		"address": "cloudstack_instance.x", "type": "cloudstack_instance",
		"change": {"actions": ["create"], "after": {"name": "moim-x", "root_disk_size": 100, "expunge": true}},
	}]}
}
