# 조회 전용 점검: Solid Cloud 접속, 인증, provider 호환을 확인한다. 자원을 만들지 않는다.
# 9주차 실습과 같은 provider 버전을 쓴다.
terraform {
  required_providers {
    cloudstack = {
      source  = "cloudstack/cloudstack"
      version = "~> 0.5.0"
    }
  }
  required_version = ">= 1.0"
}

provider "cloudstack" {
  api_url    = var.api_url
  api_key    = var.api_key
  secret_key = var.secret_key
}
