output "public_ips" {
  description = "바깥에서 들어오는 주소"
  value = {
    service_lb  = cloudstack_ipaddress.lb.ip_address
    bastion     = cloudstack_ipaddress.bastion.ip_address
    external    = cloudstack_ipaddress.external.ip_address
    vault       = cloudstack_ipaddress.vault.ip_address
    service_nat = cloudstack_vpc.service.source_nat_ip
  }
}

output "private_ips" {
  description = "VM별 사설 IP"
  value       = { for k, v in module.vm : k => v.ip }
}

# Ansible 인벤토리. 서비스 VPC 안의 VM은 배스천을 거쳐 들어간다.
output "ansible_inventory" {
  value = templatefile("${path.module}/templates/inventory.tftpl", {
    vms         = { for k, v in local.vms : k => v if !contains(var.skip_vms, k) }
    bastion     = cloudstack_ipaddress.bastion.ip_address
    external    = cloudstack_ipaddress.external.ip_address
    vault       = cloudstack_ipaddress.vault.ip_address
    lb          = cloudstack_ipaddress.lb.ip_address
    service_nat = cloudstack_vpc.service.source_nat_ip
    prefix      = var.name_prefix
  })
}
