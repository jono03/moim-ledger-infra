# 구성도 (초안)

## 1. 요청 흐름

```mermaid
flowchart LR
  user[사용자 브라우저] -->|HTTPS 443| lb[LB<br/>가상 라우터, tcp-proxy]
  admin[관리자<br/>학교 VPN] -->|SSH 22| bastion[배스천]

  subgraph svc[서비스 VPC]
    subgraph pub[공개 구역]
      lb --> n1[nginx1]
      lb --> n2[nginx2]
      bastion
      mon[mon<br/>Prometheus·Alertmanager·Grafana·etcd·Sentinel]
    end
    subgraph appz[앱 구역 · 인터넷 차단]
      a1[app1]
      a2[app2]
      r1[(redis1 주 + Sentinel)]
      r2[(redis2 대기 + Sentinel)]
    end
    subgraph data[데이터 구역]
      d1[(db1)]
      d2[(db2)]
    end
    n1 --> a1 & a2
    n2 --> a1 & a2
    a1 & a2 -->|세션| r1
    r1 -.복제.-> r2
    a1 & a2 -->|쓰기 가능한 쪽만<br/>target_session_attrs| d1
    a1 & a2 -.-> d2
    d1 <-.동기 복제·Patroni.-> d2
  end

  subgraph ext[외부 기관 VPC]
    bank[가짜 은행 8090]
    loadgen[부하 발생기 k6]
  end
  subgraph vault[보관 VPC]
    backup[(backup)]
  end

  a1 & a2 -->|입금 조회<br/>유일하게 허용된 외부 통신| bank
  d1 & d2 -->|암호화 백업, 쓰기만| backup
  loadgen --> lb
```

## 2. 배포 흐름 (`tests/rebuild.sh`)

```mermaid
flowchart TD
  a[terraform destroy] --> b[terraform apply<br/>VM 동시 3대, 구축 동안만 앱 구역 인터넷 열기]
  b --> c[terraform output → inventory.ini<br/>예전 호스트 키·SSH 연결 정리]
  c --> d{13대 SSH 응답?}
  d -- 3분 넘게 안 열림 --> e[API로 재부팅<br/>cloud-init 첫 부팅 실패 대응] --> d
  d -- 모두 --> f[ansible-playbook site.yml<br/>공통 → Redis → Sentinel → PostgreSQL → etcd → Patroni<br/>→ 백업 → 은행 → 앱 → Nginx → 보관 → 관측 → k6]
  f -- 실패 --> f2[한 번 더 · 멱등] --> g
  f -- 성공 --> g[terraform apply<br/>앱 구역 인터넷 닫기]
  g --> h[점검: 기반, API 36개, Prometheus, Patroni]
```

plan에 예상 밖 변경이 있으면 apply하지 않고 멈춘다. plan 파일(API 키 포함)은 임시 폴더에만 두고, 로그의 키와 주소는 끝날 때 가린다.

## 3. 시나리오 대응

### S1 DB 주 서버 장애

```mermaid
sequenceDiagram
  participant App as 앱
  participant D1 as db1 (주)
  participant D2 as db2 (동기 대기)
  participant E as etcd 3대
  Note over D1: 0초 DB 서버 다운
  App->>D1: 쓰기 실패
  D2->>E: 주 서버 표시가 갱신 안 됨(ttl 30초)
  Note over D2,E: 21초 과반 동의로 db2 승격
  App->>D2: 쓰기 가능한 쪽에 다시 붙음
  Note over App: 29초 쓰기 복구, 확정된 쓰기 유실 0
  Note over E: 45초 알림 DB자동전환발생 → 사람이 원인 확인
```

개선 전(수동 승격): 알림 90초 → 런북 70초 → 쓰기 복구 158~166초.

### S4 은행 키 유출

```mermaid
sequenceDiagram
  participant X as 낯선 주소
  participant B as 가짜 은행
  participant P as Prometheus
  participant App as 앱(총무)
  X->>B: 유출된 키로 거래 조회 (200)
  B->>P: 등록되지 않은 출발지 호출 수 +1
  Note over P: 19초 알림 은행키외부사용
  App->>B: 키 교체 (예전 키 즉시 무효)
  X->>B: 같은 키로 다시 (401)
  Note over App: 19초 차단. 앱 구역은 은행 외 인터넷 차단, 커밋 전 키 형식 검사
```
