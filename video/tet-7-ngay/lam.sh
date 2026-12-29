#!/bin/zsh
# Làm lại video từ đầu: ./lam.sh   (cần Google Chrome, Swift, Python có numpy)
set -e
cd "${0:A:h}"; T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
python3 giong.py $T
swiftc -O -parse-as-library ghep.swift -o $T/ghep 2>/dev/null & P0=$!
(python3 nhac.py $T/voice.npy $T/tieng.wav && afconvert -f m4af -d aac -b 192000 $T/tieng.wav $T/tieng.m4a) & P1=$!
node dung.mjs $T/khung 1/3 & P2=$!
node dung.mjs $T/khung 2/3 & P3=$!
node dung.mjs $T/khung 3/3 & P4=$!
for p in $P0 $P1 $P2 $P3 $P4; do wait $p; done
mkdir -p ../ra
$T/ghep $T/khung $T/tieng.m4a ../ra/cham-ho-ca-7-ngay-tet.mp4
