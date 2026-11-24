# VPC 3개. 서비스 VPC는 3구역(Solid Cloud는 VPC당 구역 3개까지).
locals {
  zone = data.cloudstack_zone.dku.name

  cidr = {
    service  = "10.10.0.0/16"
    public   = "10.10.1.0/24"
    app      = "10.10.2.0/24"
    data     = "10.10.3.0/24"
    external = "10.20.0.0/16"
    ext_tier = "10.20.1.0/24"
    vault    = "10.30.0.0/16"
    vault_t  = "10.30.1.0/24"
  }
}

resource "cloudstack_vpc" "service" {
  name         = "${var.name_prefix}-service"
  display_text = "모임장부 서비스"
  cidr         = local.cidr.service
  vpc_offering = "Redundant VPC offering" # 가상 라우터 이중화
  zone         = local.zone
}

resource "cloudstack_vpc" "external" {
  name         = "${var.name_prefix}-external"
  display_text = "외부 기관(가짜 은행, 부하 발생기)"
  cidr         = local.cidr.external
  vpc_offering = "Default VPC offering"
  zone         = local.zone
}

resource "cloudstack_vpc" "vault" {
  name         = "${var.name_prefix}-vault"
  display_text = "백업 보관"
  cidr         = local.cidr.vault
  vpc_offering = "Default VPC offering"
  zone         = local.zone
}

resource "cloudstack_network" "public" {
  name             = "${var.name_prefix}-public"
  cidr             = local.cidr.public
  network_offering = data.cloudstack_network_offering.vpc_tier.id
  vpc_id           = cloudstack_vpc.service.id
  acl_id           = cloudstack_network_acl.public.id
  zone             = local.zone
}

resource "cloudstack_network" "app" {
  name             = "${var.name_prefix}-app"
  cidr             = local.cidr.app
  network_offering = data.cloudstack_network_offering.vpc_tier.id
  vpc_id           = cloudstack_vpc.service.id
  acl_id           = cloudstack_network_acl.app.id
  zone             = local.zone
  depends_on       = [cloudstack_network.public]
}

resource "cloudstack_network" "data" {
  name             = "${var.name_prefix}-data"
  cidr             = local.cidr.data
  network_offering = data.cloudstack_network_offering.vpc_tier.id
  vpc_id           = cloudstack_vpc.service.id
  acl_id           = cloudstack_network_acl.data.id
  zone             = local.zone
  depends_on       = [cloudstack_network.app]
}

resource "cloudstack_network" "external" {
  name             = "${var.name_prefix}-ext"
  cidr             = local.cidr.ext_tier
  network_offering = data.cloudstack_network_offering.vpc_tier.id
  vpc_id           = cloudstack_vpc.external.id
  acl_id           = cloudstack_network_acl.external.id
  zone             = local.zone
}

resource "cloudstack_network" "vault" {
  name             = "${var.name_prefix}-vault"
  cidr             = local.cidr.vault_t
  network_offering = data.cloudstack_network_offering.vpc_tier.id
  vpc_id           = cloudstack_vpc.vault.id
  acl_id           = cloudstack_network_acl.vault.id
  zone             = local.zone
}
