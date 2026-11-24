# VM 13대 (+확장 시연 때 앱 1대). 이름, 구역, 고정 IP, 사양을 한곳에 모았다.
locals {
  vms = merge(
    {
      bastion = { tier = "public", ip = "10.10.1.10", size = "small", role = "bastion", disk = 0 }
      nginx1  = { tier = "public", ip = "10.10.1.11", size = "small", role = "nginx", disk = 0 }
      nginx2  = { tier = "public", ip = "10.10.1.12", size = "small", role = "nginx", disk = 0 }
      mon     = { tier = "public", ip = "10.10.1.21", size = "medium", role = "monitoring", disk = 20 }
      redis1  = { tier = "app", ip = "10.10.2.21", size = "small", role = "redis", disk = 0 }
      redis2  = { tier = "app", ip = "10.10.2.22", size = "small", role = "redis", disk = 0 }
      db1     = { tier = "data", ip = "10.10.3.11", size = "medium", role = "db", disk = var.db_disk_gb }
      db2     = { tier = "data", ip = "10.10.3.12", size = "medium", role = "db", disk = var.db_disk_gb }
      bank    = { tier = "external", ip = "10.20.1.11", size = "small", role = "bank", disk = 0 }
      loadgen = { tier = "external", ip = "10.20.1.12", size = "medium", role = "loadgen", disk = 0 }
      backup  = { tier = "vault", ip = "10.30.1.11", size = "small", role = "backup", disk = var.backup_disk_gb }
    },
    { for i in range(var.app_count) : "app${i + 1}" => { tier = "app", ip = "10.10.2.${11 + i}", size = "medium", role = "app", disk = 0 } }
  )

  networks = {
    public   = cloudstack_network.public.id
    app      = cloudstack_network.app.id
    data     = cloudstack_network.data.id
    external = cloudstack_network.external.id
    vault    = cloudstack_network.vault.id
  }

  offerings = {
    small  = data.cloudstack_service_offering.small.id
    medium = data.cloudstack_service_offering.medium.id
  }
}

module "vm" {
  source   = "./modules/vm"
  for_each = { for k, v in local.vms : k => v if !contains(var.skip_vms, k) }

  name           = "${var.name_prefix}-${each.key}"
  role           = each.value.role
  offering_id    = local.offerings[each.value.size]
  network_id     = local.networks[each.value.tier]
  ip_address     = each.value.ip
  template_id    = data.cloudstack_template.ubuntu.id
  zone           = local.zone
  ssh_public_key = trimspace(file(pathexpand(var.ssh_public_key_path)))
  data_disk_gb   = each.value.disk
}
