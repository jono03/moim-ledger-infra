resource "cloudstack_instance" "this" {
  name             = var.name
  display_name     = var.name
  service_offering = var.offering_id
  network_id       = var.network_id
  ip_address       = var.ip_address
  template         = var.template_id
  zone             = var.zone
  root_disk_size   = 20
  expunge          = true
  user_data = templatefile("${path.module}/../../templates/cloud-init.tftpl", {
    hostname       = var.name
    role           = var.role
    ssh_public_key = var.ssh_public_key
  })
}

resource "cloudstack_disk" "data" {
  count              = var.data_disk_gb > 0 ? 1 : 0
  name               = "${var.name}-data"
  attach             = true
  disk_offering      = "Custom"
  size               = var.data_disk_gb
  virtual_machine_id = cloudstack_instance.this.id
  zone               = var.zone
}
