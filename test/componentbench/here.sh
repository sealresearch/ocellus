# the trial on this PC: here.sh lanes -- command...   website, browsers and Ocellus run in the temporary Linux environment for as long as the command takes
cd "$(dirname "$0")"; N=$1; shift 2; export MSYS_NO_PATHCONV=1
wsl.exe -d OcellusTrial -u root -- bash /w/cb/wsl_up.sh $N $OCELLUS > here.log 2>&1 & B=$!
trap 'wsl.exe -d OcellusTrial -u root -- pkill -f wsl_up.sh; kill $B 2>/dev/null' EXIT
for k in $(seq 60); do sleep 1; grep -q "^up" here.log && break; done; tr -d '\0' < here.log
"$@"
