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

variable "enable_vpc_b" {
  description = "2단계: 다른 VPC에 네 번째 네트워크를 만든다"
  type        = bool
  default     = false
}

variable "enable_a_tier4" {
  description = "3단계: VPC-A에 네 번째 구역을 붙인다"
  type        = bool
  default     = false
}
