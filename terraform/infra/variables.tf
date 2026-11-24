variable "api_url" {
  description = "CloudStack API 엔드포인트"
  type        = string
  default     = "https://dku.kloud.zone/client/api"
}

variable "api_key" {
  description = "API Key. 콘솔 우측 상단 프로필 > 사용자 상세 > API 키 생성"
  type        = string
  sensitive   = true
}

variable "secret_key" {
  description = "Secret Key"
  type        = string
  sensitive   = true
}

variable "name_prefix" {
  description = "모든 자원 이름 앞에 붙는 접두사"
  type        = string
  default     = "moim"
}

variable "ssh_public_key_path" {
  description = "VM에 넣을 SSH 공개 키 파일 경로"
  type        = string
  default     = "~/.ssh/moim_ed25519.pub"
}

variable "admin_cidrs" {
  description = "관리자 SSH와 시연 화면 접근을 허용할 주소 (학교 VPN 대역)"
  type        = list(string)
  default     = ["10.100.0.0/16"]
}

variable "app_count" {
  description = "앱 서버 대수 (확장 시연 때 3)"
  type        = number
  default     = 2

  validation {
    condition     = var.app_count >= 2 && var.app_count <= 3
    error_message = "앱 서버는 2~3대만 허용한다."
  }
}

variable "app_egress_open" {
  description = "앱 구역의 외부 통신을 넓게 열지 여부. 기본은 닫힘(은행 주소만 허용, S4 개선). 처음 구축 때 패키지 설치에만 true로 연다"
  type        = bool
  default     = false
}

variable "db_disk_gb" {
  description = "DB 데이터 디스크 크기(GB)"
  type        = number
  default     = 20
}

variable "backup_disk_gb" {
  description = "백업 VM 데이터 디스크 크기(GB)"
  type        = number
  default     = 50
}

variable "skip_vms" {
  description = "잠시 만들지 않을 VM (서버 쪽 작업이 멈춰 정리될 때까지 빼 둘 때)"
  type        = list(string)
  default     = []
}

variable "lb_protocol" {
  description = "LB 방식. tcp-proxy는 사용자 주소를 Nginx에 넘김(로그인 실패 제한이 사용자별로 동작). tcp는 비교 시험용. 바꾸면 Nginx의 nginx_proxy_protocol도 맞춰야 함"
  type        = string
  default     = "tcp-proxy"
  validation {
    condition     = contains(["tcp-proxy", "tcp"], var.lb_protocol)
    error_message = "tcp-proxy 또는 tcp"
  }
}
