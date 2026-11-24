# 구역별 통신 규칙. 규칙에 없는 통신은 막힌다(기본 거부).
locals {
  bastion_ip = "${local.vms.bastion.ip}/32"
  mon_ip     = "${local.vms.mon.ip}/32"
  apt_rules = [
    { protocol = "tcp", ports = ["80", "443"], cidr_list = ["0.0.0.0/0"] },
    { protocol = "udp", ports = ["53"], cidr_list = ["0.0.0.0/0"] },
  ]
}

resource "cloudstack_network_acl" "public" {
  name   = "${var.name_prefix}-acl-public"
  vpc_id = cloudstack_vpc.service.id
}

resource "cloudstack_network_acl" "app" {
  name   = "${var.name_prefix}-acl-app"
  vpc_id = cloudstack_vpc.service.id
}

resource "cloudstack_network_acl" "data" {
  name   = "${var.name_prefix}-acl-data"
  vpc_id = cloudstack_vpc.service.id
}

resource "cloudstack_network_acl" "external" {
  name   = "${var.name_prefix}-acl-external"
  vpc_id = cloudstack_vpc.external.id
}

resource "cloudstack_network_acl" "vault" {
  name   = "${var.name_prefix}-acl-vault"
  vpc_id = cloudstack_vpc.vault.id
}

# 공개 구역: 사용자는 80/443, 관리자는 배스천 22만
resource "cloudstack_network_acl_rule" "public" {
  acl_id = cloudstack_network_acl.public.id

  rule {
    protocol     = "tcp"
    ports        = ["80", "443"]
    cidr_list    = ["0.0.0.0/0"]
    traffic_type = "ingress"
  }
  rule {
    protocol     = "tcp"
    ports        = ["22"]
    cidr_list    = var.admin_cidrs
    traffic_type = "ingress"
  }
  rule {
    protocol     = "all"
    cidr_list    = [local.cidr.service]
    traffic_type = "ingress"
  }
  rule {
    protocol     = "all"
    cidr_list    = [local.cidr.service]
    traffic_type = "egress"
  }
  dynamic "rule" {
    for_each = local.apt_rules
    content {
      protocol     = rule.value.protocol
      ports        = rule.value.ports
      cidr_list    = rule.value.cidr_list
      traffic_type = "egress"
    }
  }
}

# 앱 구역: Nginx에서 8000, 배스천에서 22, 모니터링에서 지표 포트
resource "cloudstack_network_acl_rule" "app" {
  acl_id = cloudstack_network_acl.app.id

  rule {
    protocol     = "tcp"
    ports        = ["8000"]
    cidr_list    = [local.cidr.public]
    traffic_type = "ingress"
  }
  rule {
    protocol     = "tcp"
    ports        = ["22"]
    cidr_list    = [local.bastion_ip]
    traffic_type = "ingress"
  }
  rule {
    protocol     = "tcp"
    ports        = ["9100", "9121"]
    cidr_list    = [local.mon_ip]
    traffic_type = "ingress"
  }
  # Redis Sentinel: mon의 Sentinel이 redis 2대를 감시(6379)하고 다른 Sentinel과 이야기함(26379)
  rule {
    protocol     = "tcp"
    ports        = ["6379", "26379"]
    cidr_list    = [local.mon_ip]
    traffic_type = "ingress"
  }
  rule {
    protocol     = "tcp"
    ports        = ["5432"]
    cidr_list    = [local.cidr.data]
    traffic_type = "egress"
  }
  rule {
    protocol     = "all"
    cidr_list    = [local.cidr.public]
    traffic_type = "egress"
  }
  # S4 개선 전: 바깥으로 넓게 열려 있다. 개선 후에는 은행 주소만 남긴다.
  dynamic "rule" {
    for_each = var.app_egress_open ? local.apt_rules : []
    content {
      protocol     = rule.value.protocol
      ports        = rule.value.ports
      cidr_list    = rule.value.cidr_list
      traffic_type = "egress"
    }
  }
  rule {
    protocol = "tcp"
    ports    = ["8090"]
    # 열고 닫을 때 바뀌지 않게 고정. 바뀌면 provider가 지우고 다시 만들어 번호가 아래 거부 규칙 뒤로 밀린다(infra-findings 37)
    cidr_list    = ["${cloudstack_ipaddress.external.ip_address}/32"]
    traffic_type = "egress"
  }
  # 사용자 정의 ACL은 나가는 통신을 기본 허용한다. 허용 규칙만 두면 나머지가 막히지 않아(infra-findings 37) 닫힌 상태에서는 맨 끝에 명시적으로 막는다.
  # 열 때는 빼야 나중에 붙는 apt 규칙이 이 규칙 뒤로 밀려 막히지 않는다(규칙 번호는 선언 순서대로 매겨짐).
  dynamic "rule" {
    for_each = var.app_egress_open ? [] : [1]
    content {
      action       = "deny"
      protocol     = "all"
      cidr_list    = ["0.0.0.0/0"]
      traffic_type = "egress"
    }
  }
}

# 데이터 구역: 앱에서 5432만. 백업은 보관 VPC로 한 방향
resource "cloudstack_network_acl_rule" "data" {
  acl_id = cloudstack_network_acl.data.id

  rule {
    protocol     = "tcp"
    ports        = ["5432"]
    cidr_list    = [local.cidr.app]
    traffic_type = "ingress"
  }
  rule {
    protocol     = "tcp"
    ports        = ["22"]
    cidr_list    = [local.bastion_ip]
    traffic_type = "ingress"
  }
  rule {
    protocol     = "tcp"
    ports        = ["9100", "9187", "8008"]
    cidr_list    = [local.mon_ip]
    traffic_type = "ingress"
  }
  # Patroni 합의용 etcd. 3번째 구성원이 mon에 있어 db 2대가 서로 끊겨도 다수결이 된다
  rule {
    protocol     = "tcp"
    ports        = ["2379", "2380"]
    cidr_list    = [local.mon_ip]
    traffic_type = "ingress"
  }
  rule {
    protocol     = "all"
    cidr_list    = [local.cidr.public]
    traffic_type = "egress"
  }
  rule {
    protocol     = "tcp"
    ports        = ["22"]
    cidr_list    = ["${cloudstack_ipaddress.vault.ip_address}/32"]
    traffic_type = "egress"
  }
  dynamic "rule" {
    for_each = local.apt_rules
    content {
      protocol     = rule.value.protocol
      ports        = rule.value.ports
      cidr_list    = rule.value.cidr_list
      traffic_type = "egress"
    }
  }
}

# 외부 기관 VPC: 은행 API(8090)는 서비스 VPC와 관리자만, SSH는 관리자만
resource "cloudstack_network_acl_rule" "external" {
  acl_id = cloudstack_network_acl.external.id

  rule {
    protocol     = "tcp"
    ports        = ["8090"]
    cidr_list    = ["${cloudstack_vpc.service.source_nat_ip}/32"]
    traffic_type = "ingress"
  }
  rule {
    protocol     = "tcp"
    ports        = ["8090"]
    cidr_list    = var.admin_cidrs
    traffic_type = "ingress"
  }
  rule {
    protocol     = "tcp"
    ports        = ["22"]
    cidr_list    = var.admin_cidrs
    traffic_type = "ingress"
  }
  dynamic "rule" {
    for_each = local.apt_rules
    content {
      protocol     = rule.value.protocol
      ports        = rule.value.ports
      cidr_list    = rule.value.cidr_list
      traffic_type = "egress"
    }
  }
}

# 보관 VPC: 서비스 VPC에서 들어오는 백업(22)과 관리자만
resource "cloudstack_network_acl_rule" "vault" {
  acl_id = cloudstack_network_acl.vault.id

  # 서비스 VPC 주소와 관리자 대역을 따로 적는다. 한 목록으로 합치면 plan에서 값을 몰라 정책 검사가 비어 버린다.
  rule {
    protocol     = "tcp"
    ports        = ["22"]
    cidr_list    = ["${cloudstack_vpc.service.source_nat_ip}/32"]
    traffic_type = "ingress"
  }
  rule {
    protocol     = "tcp"
    ports        = ["22"]
    cidr_list    = var.admin_cidrs
    traffic_type = "ingress"
  }
  dynamic "rule" {
    for_each = local.apt_rules
    content {
      protocol     = rule.value.protocol
      ports        = rule.value.ports
      cidr_list    = rule.value.cidr_list
      traffic_type = "egress"
    }
  }
}
