# 시험 전용: VPC 하나에 구역(tier)을 몇 개까지 붙일 수 있는지, affinity group을 만들 수 있는지 본다.
# VM은 만들지 않는다. 확인이 끝나면 바로 destroy한다.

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

resource "cloudstack_vpc" "test" {
  name         = "tftest-vpc"
  display_text = "tier limit test"
  cidr         = "10.100.0.0/16"
  vpc_offering = var.vpc_offering
  zone         = data.cloudstack_zone.dku.name
}

resource "cloudstack_network_acl" "test" {
  name   = "tftest-acl"
  vpc_id = cloudstack_vpc.test.id
}

# 구역은 하나씩 순서대로 만든다. 몇 번째에서 실패하는지 보려는 것이라 병렬로 만들지 않는다.
resource "cloudstack_network" "tier1" {
  name             = "tftest-tier1"
  cidr             = "10.100.1.0/24"
  network_offering = data.cloudstack_network_offering.vpc_tier.id
  vpc_id           = cloudstack_vpc.test.id
  acl_id           = cloudstack_network_acl.test.id
  zone             = data.cloudstack_zone.dku.name
}

resource "cloudstack_network" "tier2" {
  name             = "tftest-tier2"
  cidr             = "10.100.2.0/24"
  network_offering = data.cloudstack_network_offering.vpc_tier.id
  vpc_id           = cloudstack_vpc.test.id
  acl_id           = cloudstack_network_acl.test.id
  zone             = data.cloudstack_zone.dku.name
  depends_on       = [cloudstack_network.tier1]
}

resource "cloudstack_network" "tier3" {
  name             = "tftest-tier3"
  cidr             = "10.100.3.0/24"
  network_offering = data.cloudstack_network_offering.vpc_tier.id
  vpc_id           = cloudstack_vpc.test.id
  acl_id           = cloudstack_network_acl.test.id
  zone             = data.cloudstack_zone.dku.name
  depends_on       = [cloudstack_network.tier2]
}

resource "cloudstack_network" "tier4" {
  count            = var.tier_count >= 4 ? 1 : 0
  name             = "tftest-tier4"
  cidr             = "10.100.4.0/24"
  network_offering = data.cloudstack_network_offering.vpc_tier.id
  vpc_id           = cloudstack_vpc.test.id
  acl_id           = cloudstack_network_acl.test.id
  zone             = data.cloudstack_zone.dku.name
  depends_on       = [cloudstack_network.tier3]
}

resource "cloudstack_network" "tier5" {
  count            = var.tier_count >= 5 ? 1 : 0
  name             = "tftest-tier5"
  cidr             = "10.100.5.0/24"
  network_offering = data.cloudstack_network_offering.vpc_tier.id
  vpc_id           = cloudstack_vpc.test.id
  acl_id           = cloudstack_network_acl.test.id
  zone             = data.cloudstack_zone.dku.name
  depends_on       = [cloudstack_network.tier4]
}

resource "cloudstack_affinity_group" "test" {
  name = "tftest-anti-affinity"
  type = "host anti-affinity"
}
