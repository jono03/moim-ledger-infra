# 이미 있는 것을 이름으로 조회한다(9주차 실습 방식).

data "cloudstack_zone" "dku" {
  filter {
    name  = "name"
    value = "DKU"
  }
}

data "cloudstack_template" "ubuntu" {
  template_filter = "featured"
  filter {
    name  = "name"
    value = "^Ubuntu_24.04$"
  }
}

data "cloudstack_service_offering" "small" {
  filter {
    name  = "name"
    value = "Small"
  }
}

data "cloudstack_service_offering" "medium" {
  filter {
    name  = "name"
    value = "Medium"
  }
}

data "cloudstack_network_offering" "vpc_tier" {
  filter {
    name  = "name"
    value = "^DefaultIsolatedNetworkOfferingForVpcNetworks$"
  }
}
