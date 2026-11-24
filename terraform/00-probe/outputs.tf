output "zone" {
  value = { id = data.cloudstack_zone.dku.id, name = data.cloudstack_zone.dku.name }
}

output "template_id" {
  value = data.cloudstack_template.ubuntu.id
}

output "offering_ids" {
  value = {
    small  = data.cloudstack_service_offering.small.id
    medium = data.cloudstack_service_offering.medium.id
  }
}

output "network_offering_ids" {
  value = {
    vpc_tier = data.cloudstack_network_offering.vpc_tier.id
    isolated = data.cloudstack_network_offering.isolated.id
  }
}
