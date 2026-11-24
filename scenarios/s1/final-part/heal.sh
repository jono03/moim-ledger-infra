#!/bin/sh
# 분리를 풀기 직전, db1에만 있는 내용과 읽기전용 여부를 떠 둔다
sudo -u postgres psql -d moim -tAc "select title from expenses where title like 'final-part-%'" > /run/s1_db1_titles.txt 2>&1
sudo -u postgres psql -tAc "select pg_is_in_recovery()" >> /run/s1_db1_titles.txt 2>&1
date +%s > /run/s1_heal
for ip in 10.10.3.12 10.10.1.20; do iptables -D INPUT -s $ip -j DROP; iptables -D OUTPUT -d $ip -j DROP; done
