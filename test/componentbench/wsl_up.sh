# site and lanes in the temporary Linux environment, for as long as this script runs.  wsl_up.sh lanes
export PATH=/w/node/bin:$PATH NEXT_TELEMETRY_DISABLED=1 LD_LIBRARY_PATH=/usr/lib/wsl/lib; cd /w/site
pkill -9 -f lane.py; pkill -9 -f "ocellus mcp"; pkill -9 Xvfb; pkill -9 -f chrom; pkill -9 -f next; rm -rf /tmp/.X4* /tmp/.X11-unix/X4* /tmp/prof*
umount /tmp/.X11-unix 2>/dev/null; mkdir -p -m 1777 /tmp/.X11-unix
trap 'pkill -9 -f lane.py; pkill -9 -f "ocellus mcp"; pkill -9 Xvfb; pkill -9 -f chrom; kill $(jobs -p) 2>/dev/null' EXIT
node node_modules/next/dist/bin/next start -p 3002 -H 127.0.0.1 > /w/cb/site.log 2>&1 &
sleep 4; curl -s -o /dev/null -m 10 -w "site %{http_code}\n" "http://127.0.0.1:3002/task/table_static-mantine-T10?mode=benchmark"
cd /w/cb; rm -f lane*.log; for n in $(seq 0 $(($1-1))); do python3 lane.py $n ${2:-/w/engine/target/release/ocellus} /w/gF.bin > lane$n.log 2>&1 & sleep 4; done; sleep 4; cat lane*.log; echo up
wait
