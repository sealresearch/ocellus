#!/bin/bash
# finished shards -> drop look-alikes of test pictures -> hand over to the trainer (folder r/); the first 200 screens of each source are kept out of training (folder h/)
cd /w; mkdir -p r h; while true; do
 for j in d/*[0-9][0-9][0-9].json; do b=$(basename $j .json); [ -f "$j" ] || continue; [ -f r/$b.json ] && continue
  (cd up && python3 dupes.py ../d/$b >> ../dupes.log 2>&1); ln -sf /w/d/$b.bin r/$b.bin; ln -sf /w/d/$b.bin h/$b.bin
  python3 -c "
import json,sys,os; b=sys.argv[1]; m=json.load(open('d/'+b+'.json')); k=200 if b.endswith('000') else 0
if k: json.dump(m[:k],open('h/'+b+'.json','w'))
json.dump(m[k:],open('r/'+b+'.tmp','w')); os.rename('r/'+b+'.tmp','r/'+b+'.json')" $b; echo "$(date +%T) $b" >> watch.log; done; sleep 20; done
