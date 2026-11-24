# 전체 재생성 (11/22~23)

`tests/rebuild.sh <RUN>` 한 번으로 destroy → apply → 인벤토리·배스천 SSH 설정 → SSH 대기 → Ansible → 앱 구역 외부 통신 닫기 → 점검까지 사람 손 없이 진행한다. VM은 동시 3개씩 만든다(`-parallelism=3`).

## final2 (20:40, 보고서 기준 최종 구성)

| 단계 | 시간 |
|---|---|
| destroy | 99초 (44개) |
| apply | 193초 (44개, VM 13대 6~37초, 멈춤 없음) |
| SSH 대기 | 279초. redis2가 첫 부팅 cloud-init 실패로 SSH가 안 열려 3분 뒤 자동 재부팅(infra-findings 32) |
| Ansible site.yml | 741초, 한 번에 성공 |
| 앱 구역 외부 통신 닫기 | 11초 |
| 점검 | 기반 점검 통과, API 36/36, Prometheus 대상 21개 up, Patroni db1 Leader + db2 Sync Standby |
| 합계 | 1,366초 (약 23분) |

재생성 뒤 앱 서버에서 인터넷 000, 은행 200을 따로 확인했다(외부 통신 거부 규칙이 처음 구축부터 들어감, infra-findings 37).

## Sentinel 넣은 뒤 처음부터 만든 결과 (final4 + final4-keep)

destroy부터 다시 만든 구성에서 점검 결과: 기반 점검 통과, API 36/36, Prometheus 대상 21개 up, Patroni db1 Leader + db2 Sync Standby(지연 0). Sentinel 세 곳(redis1, redis2, mon) 모두 주 서버 redis1, 대기 1대, 다른 Sentinel 2개를 본다. 앱 서버에서 인터넷 000, 은행 200.

중간에 VPN이 끊겨 Ansible을 `--keep`으로 이어서 돌렸기 때문에 한 번에 걸린 시간은 없다. 단계별로는 destroy 88 + apply 289 + SSH 12 + Ansible 535 + 닫기 14초.

## Redis 역할 고친 뒤 처음부터 만든 결과 (final5 + final5-keep8, 11/23~24)

destroy 106초, apply에서 VM 12대는 정상이고 mon만 CloudStack 530으로 실패했다. `--keep`으로 일곱 번(final5-keep~keep7) 다시 해도 매번 1초 만에 실패해서, mon 고정 IP를 10.10.1.20에서 10.10.1.21로 바꿨다(`evidence/infra-findings.md` 40). final5-keep8에서 mon 22초, SSH 대기 288초(13대 모두 3분 안에 안 열려 재부팅), Ansible 662초, 외부 통신 닫기 11초, 전체 994초.

점검: 기반 점검 통과, API 36/36, Prometheus 대상 21개 up, Patroni db1 Leader + db2 Sync Standby(지연 0). Sentinel 세 곳 모두 주 서버 redis1, 대기 서버 redis2는 `flags=slave`. redis1·redis2 모두 비밀번호 없이 PING하면 NOAUTH. 이 구성에서 Redis 장애 시험(`evidence/redis/redis-final5`)은 7.3초 만에 전환됐다.

## 다른 회차

| 회차 | 구성 | 결과 |
|---|---|---|
| final1 (18:12) | 최종 구성(외부 통신 거부 규칙 넣기 전) | 1,219초 완주. destroy 106, apply 277, SSH 13, Ansible 700초. 점검 통과(Prometheus 확인만 예전 배스천 IP가 든 ssh.cfg 때문에 실패 → 재생성 때 ssh.cfg를 만들도록 고침) |
| before-build (19:53) | S1 개선 전(Patroni 끔, `ANSIBLE_EXTRA='{"patroni_enabled": false}'`) | destroy 중 네트워크 2개 삭제가 CloudStack 오류 530("You didn't select the attribute.")으로 실패. VM이 완전히 정리되기 전이었던 것으로 보임 |
| before-build2 | 같음 | 1분 뒤 다시: 남은 자원 삭제·생성 성공. Ansible 도중 VPN 끊김 |
| before-build3 (`--keep`) | 같음 | VPN 재연결 뒤 Ansible 291초로 마무리, 점검 통과 |
| final3 (11/23 00:31) | 최종 구성 + Redis Sentinel | destroy 253, apply 298초까지 정상. SSH 대기에서 배스천 TCP 연결이 열 번 중 두세 번만 되고(같은 호스트 키, ping은 손실 없음), app1·redis1·db1은 두 번 재부팅해도 22번이 안 열려 중단. 원인은 확인 못 함. 같은 밤 뒤에 VPN이 끊긴 것으로 보아 접속 경로 문제였을 가능성이 크다. 기록은 `final3-fail` |
| final4 (03:00) | 같음 | destroy 88, apply 289초, SSH 13대 12초. Ansible 도중 VPN 끊김(다른 VPC의 bank까지 13대 모두 접속 불가) |
| final4-keep (08:45, `--keep`) | 같음 | VPN 재연결 뒤 Ansible 535초 한 번에 성공, 외부 통신 닫기 14초. 점검 통과(아래) |

- VM 생성 멈춤(동시 10개로 13대 만들 때 두 번 모두 한 대씩 Starting에서 멈춤)은 동시 3개로 바꾼 뒤 11/21~23 동안 9번(run1~4, final1, before-build2, final2, final3, final4), 117대 만드는 동안 한 번도 없었다. 원인을 확정한 것은 아니다
- 첫 부팅 cloud-init 실패는 final2에서 13대 중 1대. 재부팅으로 넘어간다
- final3에서 SSH 대기 단계의 버그가 드러났다. 접속 시험이 시간 초과로 출력 없이 끝나면 "안 열린 VM" 목록이 비어 재부팅을 하지 않았고, 횟수로 세서 10분이 아니라 88분을 기다렸다. 시각 기준 10분, "전체 - 응답한 VM"으로 고쳤다. final4에서는 13대가 바로 열려 재부팅 경로는 다시 시험하지 못했다
- 이전 시행착오(run1~run5)는 `archive/2026-11-21/rebuild/`
