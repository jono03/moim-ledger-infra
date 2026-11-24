output "networks" {
  value = concat(
    [cloudstack_network.a1.name, cloudstack_network.a2.name, cloudstack_network.a3.name],
    cloudstack_network.a4[*].name,
    cloudstack_network.b1[*].name,
  )
}
