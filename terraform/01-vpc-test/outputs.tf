output "vpc_id" {
  value = cloudstack_vpc.test.id
}

output "tiers" {
  value = concat(
    [cloudstack_network.tier1.name, cloudstack_network.tier2.name, cloudstack_network.tier3.name],
    cloudstack_network.tier4[*].name,
    cloudstack_network.tier5[*].name,
  )
}

output "affinity_group" {
  value = cloudstack_affinity_group.test.name
}
