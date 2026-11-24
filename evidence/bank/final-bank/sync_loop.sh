#!/bin/sh
cd /opt/loadtest
B=$(python3 -c 'import json;print(json.load(open("target.json"))["base"])')
python3 -c 'import json;t=json.load(open("target.json"));print(json.dumps({"loginId":t["loginId"],"password":t["password"]}))' > .login.json
curl -sk -c .jar -o /dev/null -H 'Content-Type: application/json' --data @.login.json "$B/api/login"; rm -f .login.json
end=$(( $(date +%s) + $1 ))
while [ "$(date +%s)" -lt "$end" ]; do
  s=$(date +%s%3N)
  r=$(curl -sk -b .jar -m 15 -X POST -w ' %{http_code} %{time_total}' "$B/api/deposits/sync")
  code=$(echo "$r" | awk '{print $(NF-1)}'); t=$(echo "$r" | awk '{printf "%d", $NF*1000}')
  echo "S $s $code $t $(echo "$r" | sed -E 's/ [0-9]+ [0-9.]+$//' | cut -c1-80)"
  sleep 5
done
rm -f .jar
