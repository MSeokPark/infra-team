#!/usr/bin/env bash
# Shared base for a Linux server: safe settings, a firewall Docker cannot open, web addresses with HTTPS, small apps as a service.
# Tested as it is; your own values go into host.env beside it, and it works without one.
#
#   sudo bash host.sh setup                      the safe settings, and again after every change of host.env
#   sudo bash host.sh app <address>              run the small app of this folder there; with newer files, the same updates it
#   sudo bash host.sh key                        a new organiser link for the app of this folder
#   sudo bash host.sh site <address> <port>      a web address with HTTPS for a program that runs on this server
#   sudo bash host.sh status                     what runs, what is open and what needs doing
#   sudo bash host.sh off                        take the firewall away again
#
# An address is a name that points to this server, such as buy.example.com, or http://<its own IP address> inside a network.
# After the address or the port, `own` makes a certificate of this server's own, and `<certificate> <key>` uses two files.
set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
STATE=/etc/host

korean() { case "${HOST_LANG:-${LANG:-}}" in ko*) true ;; *) grep -qs 'lang="ko"' "$DIR"/*_server.py ;; esac; }
words() { if korean; then printf '%s' "$2"; else printf '%s' "$1"; fi; }
say() { echo "host: $(words "$@")"; }
die() { echo "host: $(words "$@")" >&2; exit 1; }
quiet() { "$@" > "$STATE/last.log" 2>&1 || { tail -n 20 "$STATE/last.log" >&2; die "this step failed: $1 $2" "이 단계가 실패했습니다: $1 $2"; }; }

load() {
  ADMIN_FROM='' OPEN='' WEB_FROM='' DOCKER=no TIMEZONE='' REBOOT_AT=04:30 SWAP=auto
  if [ -f "$DIR/host.env" ]; then
    ! grep -nE "^[A-Z_]+=.*<[^>]*>" "$DIR/host.env" >&2 || die "fill in the <...> of host.env first" "host.env의 <...>를 먼저 채우세요"
    # shellcheck disable=SC1091
    . "$DIR/host.env"
  fi
  [ "$(id -u)" = 0 ] || die "run it with sudo" "sudo로 실행하세요"
  # shellcheck disable=SC1091
  . /etc/os-release
  case "$ID" in ubuntu | debian) ;; *) die "this is for Ubuntu and Debian" "Ubuntu와 Debian용입니다" ;; esac
  install -d -m 755 "$STATE"
}

packages() { quiet env DEBIAN_FRONTEND=noninteractive apt-get -o DPkg::Lock::Timeout=300 install -yq "$@"; }

updates() {
  printf 'APT::Periodic::Update-Package-Lists "1";\nAPT::Periodic::Unattended-Upgrade "1";\n' > /etc/apt/apt.conf.d/20auto-upgrades
  {
    echo 'Unattended-Upgrade::Origins-Pattern { "origin=cloudsmith/caddy/stable"; };'
    [ -z "$REBOOT_AT" ] || printf 'Unattended-Upgrade::Automatic-Reboot "true";\nUnattended-Upgrade::Automatic-Reboot-Time "%s";\n' "$REBOOT_AT"
  } > /etc/apt/apt.conf.d/52host
  if [ -n "$REBOOT_AT" ]; then
    say "security updates install themselves, with a restart at $REBOOT_AT when one needs it" "보안 업데이트를 자동으로 설치하고, 필요할 때만 $REBOOT_AT에 재시작합니다"
  else
    say "security updates install themselves; restart the server yourself when status says so" "보안 업데이트를 자동으로 설치합니다. status가 알리면 직접 재시작하세요"
  fi
}

clocks() {
  [ -z "$TIMEZONE" ] || timedatectl set-timezone "$TIMEZONE" || die "TIMEZONE is not a name such as Asia/Seoul" "TIMEZONE은 Asia/Seoul 같은 이름이어야 합니다"
  [ "$(timedatectl show -p NTP --value 2>/dev/null)" = yes ] || timedatectl set-ntp true 2>/dev/null || say "turn on clock synchronization on this server" "이 서버의 시각 동기화를 켜 주세요"
}

swap() {
  local size=$SWAP
  [ "$(swapon --noheadings --show=NAME | wc -l)" = 0 ] || return 0
  if [ "$size" = auto ]; then
    [ "$(awk '/^MemTotal/{print int($2/1024)}' /proc/meminfo)" -lt 3800 ] || return 0
    size=2
  fi
  [ "$size" != no ] || return 0
  [ "$(df --output=avail -BG / | tail -n 1 | tr -dc 0-9)" -gt $((size + 5)) ] || return 0
  rm -f /swapfile
  if fallocate -l "${size}G" /swapfile && chmod 600 /swapfile && mkswap -q /swapfile > /dev/null 2>&1 && swapon /swapfile 2>/dev/null; then
    grep -q '^/swapfile ' /etc/fstab || echo '/swapfile none swap sw 0 0' >> /etc/fstab
    say "$size GB of swap, since this server has little memory" "메모리가 작아 스왑 ${size}GB를 만들었습니다"
  else
    rm -f /swapfile
  fi
}

has_key() {
  local home
  home="$(getent passwd "$1" | cut -d: -f6)"
  grep -qsE '(ssh-(ed25519|rsa)|ecdsa-sha2-|sk-(ssh|ecdsa)-)' "$home/.ssh/authorized_keys"
}

ssh_access() { # keys instead of passwords, never before a key is there
  command -v sshd > /dev/null || return 0
  if ! has_key "${SUDO_USER:-root}" && ! has_key root; then
    say "PASSWORDS STILL OPEN THIS SERVER: nobody has a key here. On your own computer run ssh-copy-id $(logname 2>/dev/null || echo root)@<this server>, then run setup again" \
      "아직 비밀번호로 접속할 수 있습니다. 등록된 키가 없기 때문입니다. 내 컴퓨터에서 ssh-copy-id $(logname 2>/dev/null || echo root)@<이 서버>를 실행한 뒤 setup을 다시 실행하세요"
    return 0
  fi
  install -d -m 755 /etc/ssh/sshd_config.d
  printf 'PasswordAuthentication no\nKbdInteractiveAuthentication no\nPermitRootLogin prohibit-password\nMaxAuthTries 4\n' > /etc/ssh/sshd_config.d/00-host.conf
  install -d -m 755 /run/sshd
  if ! sshd -t 2> "$STATE/last.log"; then
    rm -f /etc/ssh/sshd_config.d/00-host.conf
    cat "$STATE/last.log" >&2
    die "the SSH settings have an error of their own; nothing was changed there" "SSH 설정에 원래 오류가 있어 바꾸지 않았습니다"
  fi
  systemctl reload ssh 2>/dev/null || true
  [ "$(sshd -T 2>/dev/null | awk '$1=="passwordauthentication"{print $2}')" = no ] || die "another SSH setting still allows passwords: grep -r PasswordAuthentication /etc/ssh" "다른 SSH 설정이 비밀번호를 허용합니다: grep -r PasswordAuthentication /etc/ssh"
  say "SSH takes keys only, no passwords" "SSH는 비밀번호 없이 키로만 접속합니다"
}

# The firewall is a table of its own that looks before Docker does: a port Docker publishes stays closed until it is named here.
firewall() {
  local rules ssh peers
  if command -v ufw > /dev/null && grep -q '^Status: active' <<< "$(ufw status 2>/dev/null)"; then
    die "ufw is on here, and Docker goes around it: move its ports to OPEN in host.env, run ufw disable, then this again" "ufw가 켜져 있는데, Docker가 연 포트는 막지 못합니다. ufw의 포트를 host.env의 OPEN에 옮기고 ufw disable을 실행한 뒤 다시 실행하세요"
  fi
  ! systemctl -q is-active firewalld 2>/dev/null || die "firewalld is on here: move its ports to OPEN in host.env, turn it off, then run this again" "firewalld가 켜져 있습니다. 포트를 host.env의 OPEN에 옮기고 끈 뒤 다시 실행하세요"
  ssh="$(sshd -T 2>/dev/null | awk '$1=="port"{print $2}' | sort -u | tr '\n' ' ' || true)"
  peers="$(ss -Htn state established 2>/dev/null | awk -v ports=" ${ssh:-22} " '{n=split($3,a,":"); if (index(ports, " " a[n] " ")) print $4}' || true)"
  rules="$(ADMIN_FROM="$ADMIN_FROM" WEB_FROM="$WEB_FROM" OPEN="$OPEN $(cat "$STATE/also" 2>/dev/null || true)" SSH="${ssh:-22}" PEERS="$peers" WEB="$(cat "$STATE/web" 2>/dev/null || true)" python3 -I - << 'EOF'
import ipaddress, os, re, sys

def nets(text, name):
    try:
        return [ipaddress.ip_network(n, strict=False) for n in text.replace(",", " ").split()]
    except ValueError as error:
        sys.exit(f"{name}: {error}")

def source(net):
    return f"ip{'6' if net.version == 6 else ''} saddr {net} " if net else ""

admin, web, both, once = nets(os.environ["ADMIN_FROM"], "ADMIN_FROM"), nets(os.environ["WEB_FROM"], "WEB_FROM"), [], set()
for peer in os.environ["PEERS"].split():
    peer = ipaddress.ip_address(peer.rpartition(":")[0].strip("[]").partition("%")[0])
    peer = getattr(peer, "ipv4_mapped", None) or peer
    if admin and not peer.is_loopback and not any(peer in n for n in admin if n.version == peer.version):
        sys.exit(f"ADMIN_FROM leaves out {peer}, from where you are connected now: you could not come back in")
for word in os.environ["OPEN"].replace(",", " ").split() + ["WEB:" + w for w in os.environ["WEB"].split()]:
    own = word.startswith("WEB:")
    found = re.fullmatch(r"(\d{1,5})(?:-(\d{1,5}))?(?:/(tcp|udp))?(?:@(\S+))?", word[4:] if own else word)
    if not found or not all(0 < int(n) < 65536 for n in found.group(1, 2) if n):
        sys.exit(f"OPEN: {word} is not a port such as 443, 443@10.0.0.0/8 or 51820/udp")
    ports, kind = found[1] + ("-" + found[2] if found[2] else ""), found[3] or "tcp"
    for net in (web or [None]) if own else nets(found[4], "OPEN") if found[4] else [None]:
        both.append((source(net), kind, ports))
print("table inet host\ndelete table inet host\ntable inet host {")
print("  chain input {\n    type filter hook input priority -10; policy drop;")
print("    ct state established,related accept\n    ct state invalid drop\n    iif lo accept\n    meta l4proto { icmp, ipv6-icmp } accept\n    udp dport 546 ip6 saddr fe80::/10 accept")
print("    iifname \"docker0\" accept\n    iifname \"br-*\" accept")
for port in os.environ["SSH"].split():
    for net in admin or [None]:
        print(f"    {source(net)}tcp dport {port} accept")
for line in both:
    if line not in once:
        print(f"    {line[0]}{line[1]} dport {line[2]} accept")
    once.add(line)
print("  }\n  chain forward {\n    type filter hook forward priority -10; policy accept;")
print("    ct state established,related accept\n    iifname \"docker0\" accept\n    iifname \"br-*\" accept")
for line in sorted(once, key=str):
    print(f"    ct status dnat {line[0]}meta l4proto {line[1]} ct original proto-dst {line[2]} accept")
print("    ct status dnat drop\n  }\n}")
EOF
)" || die "the firewall stays as it was" "방화벽은 그대로 두었습니다"
  printf '%s\n' "$rules" > "$STATE/firewall.new"
  nft -c -f "$STATE/firewall.new" || die "the firewall stays as it was" "방화벽은 그대로 두었습니다"
  mv "$STATE/firewall.new" "$STATE/firewall.nft"
  cat > /etc/systemd/system/host-firewall.service << 'EOF'
[Unit]
Description=Firewall of this server
DefaultDependencies=no
Wants=network-pre.target
Before=network-pre.target shutdown.target
Conflicts=shutdown.target

[Service]
Type=oneshot
RemainAfterExit=yes
ExecStart=/usr/sbin/nft -f /etc/host/firewall.nft
ExecStop=/usr/sbin/nft delete table inet host

[Install]
WantedBy=sysinit.target
EOF
  systemctl daemon-reload
  systemctl enable --quiet host-firewall
  systemctl restart host-firewall
}

opened() { nft list chain inet host input 2>/dev/null | sed -nE 's/^\s*(ip6? saddr (\S+) )?(tcp|udp) dport (\S+) accept.*/\4\/\3@\2/p' | sed -e 's/@$//' -e 's/\/tcp//' | grep -v '^546/udp' | sort -u | sort -n | tr '\n' ' '; }

docker_engine() {
  [ "$DOCKER" = yes ] || return 0
  if ! docker compose version > /dev/null 2>&1; then
    install -d -m 755 /etc/apt/keyrings
    curl -fsSL "https://download.docker.com/linux/$ID/gpg" -o /etc/apt/keyrings/docker.asc || die "download.docker.com cannot be reached" "download.docker.com에 연결할 수 없습니다"
    chmod 644 /etc/apt/keyrings/docker.asc
    echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/$ID $VERSION_CODENAME stable" > /etc/apt/sources.list.d/docker.list
    quiet apt-get -o DPkg::Lock::Timeout=300 update -q
    if [ ! -f /etc/docker/daemon.json ]; then # else a chatty container fills the disk
      install -d -m 755 /etc/docker
      printf '{\n  "log-driver": "json-file",\n  "log-opts": {"max-size": "20m", "max-file": "5"},\n  "live-restore": true\n}\n' > /etc/docker/daemon.json
    fi
    packages docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
  fi
  systemctl enable --quiet --now docker
  say "Docker is ready; the ports of containers open only when OPEN names them" "Docker가 준비되었습니다. 컨테이너의 포트는 OPEN에 적은 것만 열립니다"
}

setup() {
  say "setting up this server; it takes one to three minutes" "서버를 준비합니다. 1~3분쯤 걸립니다"
  quiet apt-get -o DPkg::Lock::Timeout=300 update -q
  packages nftables unattended-upgrades python3 curl ca-certificates iproute2
  updates
  clocks
  swap
  ssh_access
  firewall
  docker_engine
  touch "$STATE/ready"
  say "open from outside: $(opened)" "밖에서 열려 있는 포트: $(opened)"
}

address_ok() {
  [[ "$1" =~ ^[a-z0-9]([a-z0-9.-]*[a-z0-9])?$ && "$1" == *.* && ! "$1" =~ ^[0-9.]+$ ]] ||
    die "$1 is not a name such as buy.example.com; inside a network without one, use http://<the IP address of this server>" "$1 은(는) buy.example.com 같은 이름이 아닙니다. 이름이 없는 사내망이면 http://<이 서버의 IP 주소>를 쓰세요"
}

caddy_server() {
  if ! command -v caddy > /dev/null; then
    curl -fsSL https://dl.cloudsmith.io/public/caddy/stable/gpg.key -o /usr/share/keyrings/caddy-stable.asc || die "dl.cloudsmith.io cannot be reached" "dl.cloudsmith.io에 연결할 수 없습니다"
    chmod 644 /usr/share/keyrings/caddy-stable.asc
    echo "deb [signed-by=/usr/share/keyrings/caddy-stable.asc] https://dl.cloudsmith.io/public/caddy/stable/deb/debian any-version main" > /etc/apt/sources.list.d/caddy-stable.list
    quiet apt-get -o DPkg::Lock::Timeout=300 update -q
    packages caddy
    printf '# Written by host.sh: one file in sites/ for each address.\nimport /etc/caddy/sites/*.caddy\n' > /etc/caddy/Caddyfile
  fi
  install -d -m 755 /etc/caddy/sites
  grep -q '^import /etc/caddy/sites/\*.caddy' /etc/caddy/Caddyfile || printf '\nimport /etc/caddy/sites/*.caddy\n' >> /etc/caddy/Caddyfile
}

site() { # site <address> <port> [own | <certificate> <key>]
  local address=$1 port=$2 tls='' file=/etc/caddy/sites/$1.caddy before=''
  address_ok "$address"
  [[ "$port" =~ ^[0-9]+$ ]] || die "the port is a number, such as 3000" "포트는 3000 같은 숫자입니다"
  if [ "${3:-}" = own ]; then
    tls='	tls internal'
  elif [ -n "${3:-}" ]; then
    [ -f "$3" ] && [ -f "${4:-}" ] || die "the certificate and its key are two files" "인증서와 개인 키 파일 두 개가 필요합니다"
    grep -q 'does match' <<< "$(openssl x509 -in "$3" -noout -checkhost "$address")" || die "this certificate is not for $address" "이 인증서는 $address 용이 아닙니다"
    [ "$(openssl x509 -in "$3" -noout -pubkey)" = "$(openssl pkey -in "$4" -pubout 2>/dev/null)" ] || die "the certificate and the key do not belong together" "인증서와 개인 키가 서로 맞지 않습니다"
  fi
  caddy_server
  if [ -n "${3:-}" ] && [ "$3" != own ]; then
    install -d -m 750 -g caddy /etc/caddy/certs
    install -m 640 -g caddy "$3" "/etc/caddy/certs/$address.crt"
    install -m 640 -g caddy "$4" "/etc/caddy/certs/$address.key"
    tls="	tls /etc/caddy/certs/$address.crt /etc/caddy/certs/$address.key"
  fi
  [ ! -f "$file" ] || before="$(cat "$file")"
  printf '%s {\n%s\n\tencode gzip\n\theader Strict-Transport-Security "max-age=31536000"\n\treverse_proxy 127.0.0.1:%s\n}\n' "$address" "$tls" "$port" > "$file"
  if ! caddy validate --config /etc/caddy/Caddyfile > "$STATE/last.log" 2>&1; then
    if [ -n "$before" ]; then printf '%s\n' "$before" > "$file"; else rm "$file"; fi
    tail -n 3 "$STATE/last.log" >&2
    die "the web server does not take this address; nothing was changed" "웹 서버가 이 주소를 받지 않아 바꾸지 않았습니다"
  fi
  printf '80 443 443/udp\n' > "$STATE/web"
  firewall
  systemctl enable --quiet caddy
  systemctl reload-or-restart caddy
  for _ in $(seq 1 45); do
    if curl -ksS -o /dev/null --max-time 4 --resolve "$address:443:127.0.0.1" "https://$address/" 2>/dev/null; then
      say "https://$address is ready" "https://$address 준비가 끝났습니다"
      return 0
    fi
    sleep 2
  done
  say "https://$address has no certificate yet. It comes by itself once both are true:" "https://$address 의 인증서를 아직 받지 못했습니다. 아래 두 가지가 맞으면 저절로 받습니다"
  say "1. the name points here: $address -> $(getent ahostsv4 "$address" | awk '{print $1; exit}' || true), this server: $(hostname -I)" "1. 이름이 이 서버를 가리켜야 합니다. 지금 $address -> $(getent ahostsv4 "$address" | awk '{print $1; exit}' || true), 이 서버: $(hostname -I)"
  say "2. ports 80 and 443 are open at your provider too, such as in its security group. See: journalctl -u caddy -n 30" "2. 서버 업체의 방화벽(보안 그룹)에서도 80, 443 포트를 열어야 합니다. 자세한 내용: journalctl -u caddy -n 30"
}

find_app() {
  local files=("$DIR"/*_server.py)
  [ "${#files[@]}" = 1 ] && [ -f "${files[0]}" ] || die "put host.sh into the folder of one app, beside its ..._server.py" "host.sh를 앱 폴더의 ..._server.py 옆에 두세요"
  SERVER="$(basename "${files[0]}")"
  read -r NAME PORT < <(python3 -I - "${files[0]}" << 'EOF'
import re, sys
text = open(sys.argv[1], encoding="utf-8").read()
name = re.search(r"\bApp\(\s*(?:name\s*=\s*)?['\"]([\w-]+)['\"]", text)
port = re.search(r"\bport\s*=\s*(\d+)", text)
print(name[1] if name else "", port[1] if port else 8420)
EOF
  )
  [ -n "$NAME" ] && [ -f "$DIR/app_base.py" ] || die "this app does not stand on app_base.py; run it another way and give it an address with: site" "app_base.py로 만든 앱이 아닙니다. 다른 방법으로 실행한 뒤 site 명령으로 주소를 붙이세요"
  UNIT="app-$NAME" HOME_OF=/opt/app-$NAME DATA=/var/lib/app-$NAME
}

as_app() { runuser -u "$UNIT" -- /usr/bin/python3 -B "$HOME_OF/current/$SERVER" --data "$DATA" "$@"; }

healthy() {
  for _ in $(seq 1 30); do
    [ "$(curl -fsS --max-time 3 "http://127.0.0.1:$PORT/healthz" 2>/dev/null | python3 -I -c 'import json,sys; print(json.load(sys.stdin).get("app"))' 2>/dev/null)" != "$NAME" ] || return 0
    sleep 1
  done
  return 1
}

app() { # app <address> [own | <certificate> <key>]
  local address=${1:-} plain='' before='' release fresh=yes old
  find_app
  [ -n "$address" ] || die "which address? sudo bash host.sh app buy.example.com" "주소를 함께 적으세요: sudo bash host.sh app buy.example.com"
  case "$address" in
    http://*) plain=yes PORT=80 address=${address#http://} address=${address%/} ;;
    *) address=${address#https://} address=${address%/} && address_ok "$address" ;;
  esac
  python3 -c 'import sys; sys.exit(sys.version_info < (3, 9))' || die "this server's Python is older than 3.9" "이 서버의 Python이 3.9보다 오래되었습니다"
  [ ! -f "$HOME_OF/address" ] || fresh=''
  if [ -z "$fresh" ] && [ -z "$plain" ]; then
    old="$(sed -nE 's/^ExecStart=.* --port ([0-9]+).*/\1/p' "/etc/systemd/system/$UNIT.service")"
    [ "$old" = 80 ] || PORT=${old:-$PORT}
  elif [ -z "$plain" ]; then
    while [ -n "$(ss -Hltn "( sport = :$PORT )")" ]; do PORT=$((PORT + 1)); done
  elif [ -n "$fresh" ] && [ -n "$(ss -Hltn '( sport = :80 )')" ]; then
    die "another program uses port 80 here; give the app a name instead: app buy.example.com" "80번 포트를 다른 프로그램이 쓰고 있습니다. buy.example.com 같은 이름으로 실행하세요"
  fi
  id "$UNIT" > /dev/null 2>&1 || useradd --system --user-group --home-dir "$DATA" --no-create-home --shell /usr/sbin/nologin "$UNIT"
  install -d -m 700 -o "$UNIT" -g "$UNIT" "$DATA"

  release="$HOME_OF/releases/$(date +%Y%m%d-%H%M%S)"
  install -d -m 755 "$release"
  tar -C "$DIR" --exclude=./data --exclude='./*.env' --exclude=__pycache__ --exclude=./.git --exclude=./.claude --exclude='./*.db*' -cf - . | tar -C "$release" --no-same-owner -xf -
  chown -R root:root "$release"
  chmod -R u=rwX,go=rX "$release"
  [ ! -L "$HOME_OF/current" ] || before="$(readlink "$HOME_OF/current")"
  if [ -f "$DIR/data/$NAME.db" ] && [ ! -f "$DATA/$NAME.db" ]; then # what was entered on the computer the app comes from
    python3 -I - "$DIR/data/$NAME.db" "$DATA/$NAME.db" << 'EOF'
import sqlite3, sys
source, target = sqlite3.connect(sys.argv[1]), sqlite3.connect(sys.argv[2])
source.backup(target)
EOF
    chown -R "$UNIT:$UNIT" "$DATA"
    say "the data of the folder came along" "폴더에 있던 데이터도 함께 옮겼습니다"
  elif [ -f "$DATA/$NAME.db" ] && [ -n "$before" ]; then
    install -d -m 700 -o "$UNIT" -g "$UNIT" "$DATA/backups"
    as_app --backup "$DATA/backups/$NAME-$(date +%Y-%m-%d)-before-$(date +%H%M%S)-0.db" > /dev/null
  fi
  ln -sfn "$release" "$HOME_OF/current"

  cat > "/etc/systemd/system/$UNIT.service" << EOF
[Unit]
Description=Small app $NAME
Wants=network-online.target
After=network-online.target

[Service]
User=$UNIT
Group=$UNIT
WorkingDirectory=$DATA
ExecStart=/usr/bin/python3 -B $HOME_OF/current/$SERVER --data $DATA --port $PORT $([ -n "$plain" ] && echo '--host 0.0.0.0' || echo '--host 127.0.0.1 --https')
Environment=PYTHONUNBUFFERED=1 PYTHONUTF8=1
Restart=always
RestartSec=3
UMask=0077
ReadWritePaths=$DATA
AmbientCapabilities=$([ -z "$plain" ] || echo CAP_NET_BIND_SERVICE)
CapabilityBoundingSet=$([ -z "$plain" ] || echo CAP_NET_BIND_SERVICE)
NoNewPrivileges=yes
ProtectSystem=strict
ProtectHome=yes
PrivateTmp=yes
PrivateDevices=yes
ProtectKernelTunables=yes
ProtectKernelModules=yes
ProtectControlGroups=yes
RestrictAddressFamilies=AF_INET AF_INET6 AF_UNIX AF_NETLINK
RestrictNamespaces=yes
RestrictSUIDSGID=yes
LockPersonality=yes
SystemCallArchitectures=native
SystemCallFilter=@system-service

[Install]
WantedBy=multi-user.target
EOF
  systemctl daemon-reload
  systemctl enable --quiet "$UNIT"
  systemctl restart "$UNIT"
  if ! healthy; then
    journalctl -u "$UNIT" -n 15 --no-pager -o cat >&2 || true
    if [ -n "$before" ]; then
      ln -sfn "$before" "$HOME_OF/current"
      systemctl restart "$UNIT"
      healthy || die "neither the new version nor the one before starts: journalctl -u $UNIT" "새 버전도 이전 버전도 켜지지 않습니다: journalctl -u $UNIT"
      die "the new version does not start, so the one before runs again; what it says is above" "새 버전이 켜지지 않아 이전 버전으로 되돌렸습니다. 이유는 위에 있습니다"
    fi
    systemctl disable --quiet --now "$UNIT"
    die "the app does not start; what it says is above" "앱이 켜지지 않습니다. 이유는 위에 있습니다"
  fi
  find "$HOME_OF/releases" -mindepth 1 -maxdepth 1 -type d | sort -r | tail -n +4 | xargs -r rm -r

  if [ -n "$plain" ]; then
    grep -qsw 443 "$STATE/web" || echo 80 > "$STATE/web"
    firewall
    ADDRESS="http://$address"
  else
    site "$address" "$PORT" "${@:2}"
    ADDRESS="https://$address"
  fi
  echo "$ADDRESS" > "$HOME_OF/address"
  if [ -n "$fresh" ]; then
    key
    say "it runs from now on, also after a restart; the data is in $DATA, a copy of each day in $DATA/backups" "이제 서버를 재시작해도 계속 켜져 있습니다. 데이터는 $DATA, 매일의 백업은 $DATA/backups에 있습니다"
  else
    say "updated: $ADDRESS" "새 버전으로 바꿨습니다: $ADDRESS"
  fi
}

key() {
  local link
  link="$(as_app --new-key | grep -oE '#key=[A-Za-z0-9_-]+')"
  say "open this once to be the organiser, and send it to nobody: $(cat "$HOME_OF/address" 2>/dev/null)/$link" "운영자가 되려면 이 주소를 한 번 여세요. 다른 사람에게 보내지 마세요: $(cat "$HOME_OF/address" 2>/dev/null)/$link"
}

status() {
  local unit file name end
  say "open from outside: $(opened)" "밖에서 열려 있는 포트: $(opened)"
  systemctl -q is-active host-firewall || say "THE FIREWALL IS OFF: sudo bash host.sh setup" "방화벽이 꺼져 있습니다: sudo bash host.sh setup"
  [ "$(sshd -T 2>/dev/null | awk '$1=="passwordauthentication"{print $2}')" != yes ] || say "SSH STILL TAKES PASSWORDS" "SSH가 아직 비밀번호를 받습니다"
  for unit in caddy docker $(systemctl list-unit-files --no-legend 'app-*.service' | awk '{print $1}'); do
    systemctl cat "$unit" > /dev/null 2>&1 || continue
    echo "  ${unit%.service}: $(systemctl is-active "$unit") $(cat "/opt/${unit%.service}/address" 2>/dev/null || true)"
  done
  for file in /etc/caddy/sites/*.caddy; do
    [ -f "$file" ] || continue
    name="$(basename "$file" .caddy)"
    end="$(echo | timeout 5 openssl s_client -connect 127.0.0.1:443 -servername "$name" 2>/dev/null | openssl x509 -noout -enddate 2>/dev/null | cut -d= -f2 || true)"
    echo "  https://$name: $(words "certificate until" "인증서 만료") ${end:-$(words "none yet" "아직 없음")}"
  done
  echo "  $(df -h --output=pcent,avail / | tail -n 1 | awk '{print $1, $2}') $(words "of the disk used, free" "디스크 사용, 남음")"
  [ ! -f /run/reboot-required ] || say "a security update waits for a restart${REBOOT_AT:+, which comes by itself at $REBOOT_AT}" "보안 업데이트가 재시작을 기다립니다${REBOOT_AT:+. $REBOOT_AT에 자동으로 재시작합니다}"
}

off() {
  systemctl disable --quiet --now host-firewall 2>/dev/null || true
  say "the firewall is off; everything that listens on this server can be reached. Turn it on with: setup" "방화벽을 껐습니다. 이 서버의 모든 포트가 밖에서 보입니다. 다시 켜려면 setup을 실행하세요"
}

ready() { if [ ! -f "$STATE/ready" ]; then setup; fi; }

main() {
  case "${1:-}" in
    setup) load; setup ;;
    app) load; ready; app "${@:2}" ;;
    key) load; find_app; key ;;
    site) load; [ "$#" -ge 3 ] || die "site <address> <port>" "site <주소> <포트>"; ready; site "${@:2}" ;;
    status) load; status ;;
    off) load; off ;;
    *) sed -n '2,14p' "$DIR/$(basename "${BASH_SOURCE[0]}")" | sed 's/^# \{0,1\}//'; exit 1 ;;
  esac
}

[ "${BASH_SOURCE[0]}" != "$0" ] || main "$@"
