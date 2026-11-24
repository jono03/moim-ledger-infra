variable "name" {
  description = "VM 이름"
  type        = string
}

variable "role" {
  description = "역할 (cloud-init과 인벤토리에 쓴다)"
  type        = string
}

variable "offering_id" {
  description = "서비스 오퍼링 ID"
  type        = string
}

variable "network_id" {
  description = "붙일 구역(네트워크) ID"
  type        = string
}

variable "ip_address" {
  description = "고정 사설 IP"
  type        = string
}

variable "template_id" {
  description = "템플릿 ID"
  type        = string
}

variable "zone" {
  description = "존 이름"
  type        = string
}

variable "ssh_public_key" {
  description = "관리용 SSH 공개 키"
  type        = string
}

variable "data_disk_gb" {
  description = "데이터 디스크 크기(GB). 0이면 만들지 않는다"
  type        = number
  default     = 0
}
