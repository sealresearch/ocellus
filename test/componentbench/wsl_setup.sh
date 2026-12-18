# makes the temporary Linux environment that here.sh uses (about 5 minutes, 6 GB).  First, in PowerShell:  wsl --install Ubuntu-24.04 --name OcellusTrial --no-launch
# then:  wsl -d OcellusTrial -u root -- bash wsl_setup.sh /mnt/c/.../ocellus /mnt/c/.../ComponentBench     (its site already built with next build)
# away with it:  wsl --unregister OcellusTrial
ROOT="$1"; CB="$2"; HERE="$(cd "$(dirname "$0")" && pwd)"; export DEBIAN_FRONTEND=noninteractive; mkdir -p /w/cb /w/data; apt-get update -qq; apt-get install -y -qq xvfb python3-pip gcc curl ca-certificates xz-utils
(# the browser
mkdir -p /w/cb /w/out; pip install --break-system-packages -q playwright >/w/out/pip.log 2>&1; python3 -m playwright install --with-deps chromium >/w/out/pw.log 2>&1; echo playwright $?; tail -2 /w/out/pw.log
)
(# the engine
R="$ROOT"; mkdir -p /w/engine; cp -r "$R/engine/src" "$R/engine/kernels" "$R/engine/Cargo.toml" "$R/engine/Cargo.lock" /w/engine/; ls "$R/engine/build.rs" 2>/dev/null; cp "$R/model.bin" /w/gF.bin; md5sum /w/gF.bin
curl -sSf https://sh.rustup.rs | sh -s -- -y --profile minimal >/w/rust.log 2>&1; . ~/.cargo/env; cd /w/engine; cargo build --release 2>&1 | tail -4; ls -l target/release/ocellus
)
(# the test website
R="$CB/site"; mkdir -p /w/site /w/node; curl -sSf https://nodejs.org/dist/v24.16.0/node-v24.16.0-linux-x64.tar.xz | tar xJ -C /w/node --strip-components=1; export PATH=/w/node/bin:$PATH; node --version
cd "$R"; ls -a | tr '\n' ' '; tar cf - --exclude=./node_modules --exclude=./.next/cache . | tar xf - -C /w/site; cd /w/site; du -sh . .next | cat; ls *lock* ; npm ci --omit=dev --no-audit --no-fund --ignore-scripts 2>&1 | tail -4
)
cp -r "$CB/data/tasks_v1" "$CB/data/tasks_v2" "$CB/data/metadata" /w/data/; cp "$HERE/lane.py" "$HERE/wsl_up.sh" /w/cb/
