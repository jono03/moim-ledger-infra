#!/usr/bin/env bash
# Nginx 장애 시험 회차에서 Prometheus가 본 값: 수집기 응답(up)과 Nginx 상태(nginx_up)를 장애 뒤 4분 동안 1분 간격으로 보여 준다.
# up은 수집기(nginx-prometheus-exporter)가 살아 있으면 1이라, Nginx가 죽어도 '서버응답없음'(up == 0) 알림이 나지 않는다.
# 사용: tests/nginx_alert_check.sh <RUN 이름>
set -uo pipefail
RUN=${1:?RUN 이름}
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT/config/ansible"
T=$(cut -d. -f1 "$ROOT/evidence/nginx/$RUN/t_fail")
echo "장애 시각 $(date -r "$T" +%T), 이후 4분(1분 간격)"
for q in 'up{job="nginx"}' 'nginx_up'; do
  enc=$(python3 -c "import urllib.parse,sys;print(urllib.parse.quote(sys.argv[1]))" "$q")
  ssh -F ssh.cfg -o BatchMode=yes moim-bastion "curl -s 'http://10.10.1.21:9090/api/v1/query_range?query=$enc&start=$T&end=$((T+240))&step=60'" \
    | python3 -c "import sys,json
for r in json.load(sys.stdin)['data']['result']:
  print('$q'.split('{')[0], r['metric'].get('instance','').split(':')[0], [v[1] for v in r['values']])"
done
echo "-- 알림 규칙 중 Nginx 관련"
ssh -F ssh.cfg -o BatchMode=yes moim-bastion "curl -s http://10.10.1.21:9090/api/v1/rules" \
  | python3 -c "import sys,json
rs=[r for g in json.load(sys.stdin)['data']['groups'] for r in g['rules']]
hit=[r['name']+': '+r['query'] for r in rs if 'nginx' in r['query'] or r['name']=='서버응답없음']
print('\n'.join(hit) if hit else '없음')"
