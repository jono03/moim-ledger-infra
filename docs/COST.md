# 비용 환산

Solid Cloud는 학교 자원이라 요금이 없다. 같은 구성을 공개 클라우드(AWS 서울 리전, 온디맨드)로 옮긴다고 가정해 월 비용을 환산했다.
단가는 AWS 공개 가격 API(서울 리전 `ap-northeast-2`, 2026-11-01 적용분)에서 11/24에 확인했다. 환율 1달러 1,400원 가정, 한 달 730시간.

| 구분 | 항목 | 대상 | 수량 | 단가(월, USD) | 월 비용(USD) |
|---|---|---|---|---|---|
| 운영 | t3.small (Small 1vCPU·2GB 대응, 2vCPU·2GB) | bastion, nginx1·2, redis1·2, backup | 6 | 18.98 | 113.9 |
| 운영 | t3.medium (Medium 2vCPU·4GB) | app1·2, db1·2, mon | 5 | 37.96 | 189.8 |
| 운영 | gp3 디스크 (GB) | 루트 20GB×11 가정 + 데이터 110GB | 330 | 0.09 | 30.1 |
| 운영 | 공인 IPv4 | LB, 배스천, 보관, NAT | 4 | 3.65 | 14.6 |
| 운영 | ALB | LB 1개 + LCU 1개 가정 | 1 | 22.27 | 22.3 |
| 운영 | NAT Gateway | 서비스 VPC 1개 (가상 라우터 NAT 대응) | 1 | 43.07 | 43.1 |
| 시험용 | t3.small | bank(가짜 은행) | 1 | 18.98 | 19.0 |
| 시험용 | t3.medium | loadgen | 1 | 37.96 | 38.0 |
| 시험용 | gp3 디스크 (GB) | 루트 20GB×2 | 40 | 0.09 | 3.6 |
| 운영 합계 | | | | | 413.7 (약 58만 원) |
| 시험용 합계 | | | | | 60.6 (약 8만 원) |

## 단가 출처

AWS Price List API: `https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/<서비스>/current/ap-northeast-2/index.csv` (11/24 조회)

| 항목 | 단가 | 서비스 파일 |
|---|---|---|
| t3.small, Linux, 온디맨드 | 0.026달러/시간 | AmazonEC2 |
| t3.medium, Linux, 온디맨드 | 0.052달러/시간 | AmazonEC2 |
| gp3 디스크 | 0.0912달러/GB-월 | AmazonEC2 |
| 공인 IPv4 | 0.005달러/시간 | AmazonVPC |
| ALB | 0.0225달러/시간 + LCU 0.008달러/시간 | AWSELB |
| NAT Gateway | 0.059달러/시간 (처리량 0.059달러/GB 별도) | AmazonEC2 |

## 가정과 메모

- Small(1vCPU·2GB)에 딱 맞는 사양이 없어 t3.small(2vCPU·2GB)로 대응. Medium은 t3.medium과 같다
- 루트 디스크는 템플릿 크기를 확인하지 못해 20GB로 가정
- 데이터 전송, NAT 처리량 요금, 백업 보관 용량 증가, CloudWatch 같은 부가 서비스는 뺐다
- CloudStack의 가상 라우터가 하던 NAT·LB를 각각 NAT Gateway·ALB로 바꿨다. 이 둘만 월 60달러 정도로 운영 비용의 15%
- 시험용(가짜 은행, 부하 발생기)은 운영에서 빠진다

## 줄일 수 있는 곳

- 장기 약정 할인을 쓰면 인스턴스 비용을 더 낮출 수 있다
- 회원 6만 명·피크 100건/초에서 앱 CPU는 23%, DB 주 서버는 16%였다(`evidence/load/summary.md`). 앱을 t3.small로 내리는 건 다시 재 보고 판단
- mon(관측)은 관리형 서비스로 바꾸면 서버는 줄지만 지표 수 기준 요금이 붙는다
