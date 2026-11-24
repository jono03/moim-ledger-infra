# 이미 있는 것을 읽기만 한다.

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

# VPC 구역에 쓰는 네트워크 오퍼링. 콘솔에서 Enabled로 보였던 것.
data "cloudstack_network_offering" "vpc_tier" {
  filter {
    name  = "name"
    value = "^DefaultIsolatedNetworkOfferingForVpcNetworks$"
  }
}

# 수업 실습에서 쓴 격리 네트워크 오퍼링 (VPC가 안 될 때의 대안)
data "cloudstack_network_offering" "isolated" {
  filter {
    name  = "name"
    value = "^DefaultIsolatedNetworkOfferingWithSourceNatService$"
  }
}
