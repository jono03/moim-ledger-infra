# 재시험: 네 번째 네트워크 실패가 VPC당 구역 한도인지, 계정·존 전체의 할당 문제인지 가른다.
# 1단계 VPC-A + 구역 3개 / 2단계 VPC-B + 구역 1개 / 3단계 VPC-A에 구역 4번째. VM은 만들지 않는다.

data "cloudstack_zone" "dku" {
  filter {
    name  = "name"
    value = "DKU"
  }
}

data "cloudstack_network_offering" "vpc_tier" {
  filter {
    name  = "name"
    value = "^DefaultIsolatedNetworkOfferingForVpcNetworks$"
  }
}

locals {
  zone     = data.cloudstack_zone.dku.name
  offering = data.cloudstack_network_offering.vpc_tier.id
}

# ---- VPC-A ----
resource "cloudstack_vpc" "a" {
  name         = "tftest-vpc-a"
  display_text = "retest A"
  cidr         = "10.110.0.0/16"
  vpc_offering = "Default VPC offering"
  zone         = local.zone
}

resource "cloudstack_network_acl" "a" {
  name   = "tftest-acl-a"
  vpc_id = cloudstack_vpc.a.id
}

resource "cloudstack_network" "a1" {
  name             = "tftest-a-tier1"
  cidr             = "10.110.1.0/24"
  network_offering = local.offering
  vpc_id           = cloudstack_vpc.a.id
  acl_id           = cloudstack_network_acl.a.id
  zone             = local.zone
}

resource "cloudstack_network" "a2" {
  name             = "tftest-a-tier2"
  cidr             = "10.110.2.0/24"
  network_offering = local.offering
  vpc_id           = cloudstack_vpc.a.id
  acl_id           = cloudstack_network_acl.a.id
  zone             = local.zone
  depends_on       = [cloudstack_network.a1]
}

resource "cloudstack_network" "a3" {
  name             = "tftest-a-tier3"
  cidr             = "10.110.3.0/24"
  network_offering = local.offering
  vpc_id           = cloudstack_vpc.a.id
  acl_id           = cloudstack_network_acl.a.id
  zone             = local.zone
  depends_on       = [cloudstack_network.a2]
}

resource "cloudstack_network" "a4" {
  count            = var.enable_a_tier4 ? 1 : 0
  name             = "tftest-a-tier4"
  cidr             = "10.110.4.0/24"
  network_offering = local.offering
  vpc_id           = cloudstack_vpc.a.id
  acl_id           = cloudstack_network_acl.a.id
  zone             = local.zone
  depends_on       = [cloudstack_network.a3]
}

# ---- VPC-B ----
resource "cloudstack_vpc" "b" {
  count        = var.enable_vpc_b ? 1 : 0
  name         = "tftest-vpc-b"
  display_text = "retest B"
  cidr         = "10.120.0.0/16"
  vpc_offering = "Default VPC offering"
  zone         = local.zone
}

resource "cloudstack_network_acl" "b" {
  count  = var.enable_vpc_b ? 1 : 0
  name   = "tftest-acl-b"
  vpc_id = cloudstack_vpc.b[0].id
}

resource "cloudstack_network" "b1" {
  count            = var.enable_vpc_b ? 1 : 0
  name             = "tftest-b-tier1"
  cidr             = "10.120.1.0/24"
  network_offering = local.offering
  vpc_id           = cloudstack_vpc.b[0].id
  acl_id           = cloudstack_network_acl.b[0].id
  zone             = local.zone
}
