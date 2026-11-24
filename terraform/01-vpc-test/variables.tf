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

variable "tier_count" {
  description = "시험할 VPC 구역 수"
  type        = number
  default     = 5
}

variable "vpc_offering" {
  description = "VPC 오퍼링 이름"
  type        = string
  default     = "Default VPC offering"
}
