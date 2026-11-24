# 시나리오별 기록

| 시나리오 | 상황 | 정리 | 보고서 |
|---|---|---|---|
| S1 새벽 DB 주 서버 장애 | 새벽 3시에 db1이 멈춤. 개선 전(수동 승격)과 개선 후(Patroni 자동 전환)를 같은 조건으로 비교하고, 네트워크 분리도 시험 | [s1/summary.md](s1/summary.md) | 8장 |
| S4 은행 연결 키 유출 | 은행 연결 키가 저장소에 올라가 낯선 주소에서 쓰임. 커밋 전 검사, 탐지 알림, 키 교체, 앱 구역 외부 통신 차단 | [s4/summary.md](s4/summary.md) | 9장 |

각 회차 폴더에는 `timeline.txt`(시각별 사건), `report.txt`(요청 집계), DB 대조 결과가 있다. k6 원본 로그(`k6.log`)는 크기 때문에 넣지 않았다.

- S1: 개선 전 `final-before1`·`final-before2`, 개선 후 `final-after`·`final-s1cap`·`s1-1123`, 네트워크 분리 `final-part`·`part-1123`
- S4: 첫 시도 `final-s4-try1`·`final-s4-try2`(실패 원인과 수정은 summary에), 개선 후 `final-s4`·`final-s4cap`·`s4-1123`

측정 스크립트는 `tests/s1_measure.sh`, `tests/s4_measure.sh`이다. S1 수동 승격과 복구 절차는 `config/ansible/s1-manual-promote.yml`, `s1-restore.yml`, `s1-auto-restore.yml`에 있다.
