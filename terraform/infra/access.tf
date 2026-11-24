# 공인 IP와 바깥에서 들어오는 길: 사용자는 로드 밸런서, 관리자는 배스천.

resource "cloudstack_ipaddress" "lb" {
  vpc_id = cloudstack_vpc.service.id
  zone   = local.zone
}

resource "cloudstack_ipaddress" "bastion" {
  vpc_id = cloudstack_vpc.service.id
  zone   = local.zone
}

resource "cloudstack_ipaddress" "external" {
  vpc_id = cloudstack_vpc.external.id
  zone   = local.zone
}

resource "cloudstack_ipaddress" "vault" {
  vpc_id = cloudstack_vpc.vault.id
  zone   = local.zone
}

locals {
  nginx_ids = [module.vm["nginx1"].id, module.vm["nginx2"].id]
}

resource "cloudstack_loadbalancer_rule" "http" {
  name          = "${var.name_prefix}-lb-http"
  protocol      = var.lb_protocol # 기본 tcp-proxy: 사용자 주소를 PROXY 프로토콜로 Nginx에 넘긴다
  ip_address_id = cloudstack_ipaddress.lb.id
  network_id    = cloudstack_network.public.id
  algorithm     = "roundrobin"
  public_port   = 80
  private_port  = 80
  member_ids    = local.nginx_ids
}

resource "cloudstack_loadbalancer_rule" "https" {
  name          = "${var.name_prefix}-lb-https"
  protocol      = var.lb_protocol # 기본 tcp-proxy: 사용자 주소를 PROXY 프로토콜로 Nginx에 넘긴다
  ip_address_id = cloudstack_ipaddress.lb.id
  network_id    = cloudstack_network.public.id
  algorithm     = "roundrobin"
  public_port   = 443
  private_port  = 443
  member_ids    = local.nginx_ids
}

resource "cloudstack_port_forward" "bastion" {
  ip_address_id = cloudstack_ipaddress.bastion.id

  forward {
    protocol           = "tcp"
    private_port       = 22
    public_port        = 22
    virtual_machine_id = module.vm["bastion"].id
  }
}

resource "cloudstack_port_forward" "external" {
  ip_address_id = cloudstack_ipaddress.external.id

  forward {
    protocol           = "tcp"
    private_port       = 8090
    public_port        = 8090
    virtual_machine_id = module.vm["bank"].id
  }
  forward {
    protocol           = "tcp"
    private_port       = 22
    public_port        = 2201
    virtual_machine_id = module.vm["bank"].id
  }
  forward {
    protocol           = "tcp"
    private_port       = 22
    public_port        = 2202
    virtual_machine_id = module.vm["loadgen"].id
  }
}

resource "cloudstack_port_forward" "vault" {
  ip_address_id = cloudstack_ipaddress.vault.id

  forward {
    protocol           = "tcp"
    private_port       = 22
    public_port        = 22
    virtual_machine_id = module.vm["backup"].id
  }
}
