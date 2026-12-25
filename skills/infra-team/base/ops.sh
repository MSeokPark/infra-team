#!/usr/bin/env bash
# Shared base for running a service: monitoring, alerts, backups and restores. Tested as it is;
# your own values go into ops.env beside it, your own alerts into alerts/*.yml, your own targets into targets/*.yml.
#
#   sudo bash ops.sh setup                       install, and again after every change of ops.env, alerts or targets
#   sudo bash ops.sh agents [ssh user]           measure the other servers of SERVERS, set up over SSH
#   sudo bash ops.sh test                        send one test alert every way there is
#   sudo bash ops.sh status                      what is down, which alerts are on, the last backups
#   sudo bash ops.sh backup                      back up now; it also runs by itself every day at BACKUP_AT
#   sudo bash ops.sh snapshots                   list what can be brought back
#   sudo bash ops.sh restore <id|latest> <folder>    files into a new folder, never over the live ones
#   sudo bash ops.sh restore-db <database> [id]      into <database>_restored beside the live one, or in its place when that is empty or gone
#   sudo bash ops.sh verify                      bring the newest backup back for a try; runs by itself every week
set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
STATE=/var/lib/ops
METRICS=$STATE/metrics
CONFIG=$STATE/config
AGENT=1.13.1
AGENT_SUM_amd64=5c00c5234f1ee45900b25539a5a0ab82146a098c15c16a4ec3bc855b597a6477
AGENT_SUM_arm64=96d82b3b261803f89815b325601cbbc58f49cd8265617bfde1527211934bdd48

die() { echo "ops: $*" >&2; exit 1; }
say() { echo "ops: $*"; }

load() {
  [ -f "$DIR/ops.env" ] || die "ops.env is missing: copy ops.env.example to ops.env and fill it in"
  local file
  for file in "$DIR/ops.env" "$DIR"/targets/*.yml; do
    if [ -f "$file" ] && grep -Eq '^[^#]*<[^>]*>' "$file"; then die "${file#"$DIR"/} still has a value in <...> to fill in"; fi
  done
  chmod 600 "$DIR/ops.env"
  set -a
  # shellcheck disable=SC1091
  . "$DIR/ops.env"
  set +a
  [ -n "${NAME:-}" ] || die "NAME is empty in ops.env"
  OPS_LANG="${OPS_LANG:-en}"
}

compose() { STATE=$STATE CONFIG=$CONFIG GRAFANA_ROOT_URL="${GRAFANA_ROOT_URL:-}" docker compose -f "$DIR/ops-compose.yaml" "$@"; }

unit() { # unit <name> <what it does> <timer line>
  printf '[Unit]\nDescription=%s\n\n[Service]\nType=oneshot\nExecStart=/bin/bash %s/ops.sh %s\n' "$2" "$DIR" "$1" > "/etc/systemd/system/ops-$1.service"
  printf '[Unit]\nDescription=%s\n\n[Timer]\n%s\nPersistent=true\n\n[Install]\nWantedBy=timers.target\n' "$2" "$3" > "/etc/systemd/system/ops-$1.timer"
  systemctl daemon-reload
  systemctl enable --quiet "ops-$1.timer"
  systemctl restart "ops-$1.timer"
}

# ---- measuring one server

agent() { # agent <address of the monitoring server, or local>
  local arch sum name="node_exporter-$AGENT.linux" listen=":9100" folder
  case "$(uname -m)" in x86_64) arch=amd64 ;; aarch64) arch=arm64 ;; *) die "no agent for $(uname -m)" ;; esac
  sum="AGENT_SUM_$arch"; name="$name-$arch"
  [ "$1" != local ] || listen="127.0.0.1:9100"
  install -d -m 755 "$METRICS"
  if [ ! -x "/opt/$name/node_exporter" ]; then
    folder="$(mktemp -d)"
    curl -fsSL --retry 3 -o "$folder/agent.tar.gz" "${AGENT_URL:-https://github.com/prometheus/node_exporter/releases/download/v$AGENT}/$name.tar.gz"
    echo "${!sum}  $folder/agent.tar.gz" | sha256sum -c --quiet || die "the downloaded agent is not the expected file"
    tar -xzf "$folder/agent.tar.gz" -C /opt --no-same-owner
    rm -r "$folder"
  fi
  id node_exporter >/dev/null 2>&1 || useradd --system --no-create-home --shell /usr/sbin/nologin node_exporter
  cat > /etc/systemd/system/node_exporter.service <<EOF
[Unit]
Description=Measurements of this server for the monitoring
After=network-online.target
Wants=network-online.target

[Service]
User=node_exporter
ExecStart=/opt/$name/node_exporter --web.listen-address=$listen --collector.systemd --collector.textfile.directory=$METRICS
Restart=always
RestartSec=5
NoNewPrivileges=true
ProtectSystem=strict
ProtectHome=read-only
IPAddressDeny=any
IPAddressAllow=localhost $([ "$1" = local ] || echo "$1")

[Install]
WantedBy=multi-user.target
EOF
  unit note "Write down which containers run" $'OnBootSec=1min\nOnUnitActiveSec=1min'
  systemctl enable --quiet node_exporter
  systemctl restart node_exporter
  if [ "$1" != local ] && command -v ufw >/dev/null && [[ "$(ufw status)" = *"Status: active"* ]]; then
    ufw allow from "$1" to any port 9100 proto tcp >/dev/null
  fi
  if [ "$1" != local ] && [ -f /etc/host/firewall.nft ] && ! grep -qsxF "9100@$1" /etc/host/also; then # the firewall of host.sh
    echo "9100@$1" >> /etc/host/also
    sed -i "0,/^    iif lo accept$/s||&\n    ip$([[ "$1" != *:* ]] || echo 6) saddr $1 tcp dport 9100 accept|" /etc/host/firewall.nft
    [ -z "$(nft list table inet host 2>/dev/null)" ] || nft -f /etc/host/firewall.nft
  fi
  say "this server is measured"
}

note() { # the containers that should always run, for the monitoring
  command -v docker >/dev/null || return 0
  local new="$METRICS/.containers.$$" ids
  ids="$(docker ps -aq)"
  {
    echo '# TYPE ops_container_up gauge'
    echo '# TYPE ops_container_restarts_total counter'
    # shellcheck disable=SC2086
    [ -z "$ids" ] || docker inspect -f '{{.Name}} {{.HostConfig.RestartPolicy.Name}} {{.State.Running}} {{if .State.Health}}{{.State.Health.Status}}{{else}}none{{end}} {{.RestartCount}}' $ids |
      while read -r name policy running health restarts; do
        case "$policy" in no | "" | on-failure) continue ;; esac
        [ "$running" = true ] && [ "$health" != unhealthy ] && up=1 || up=0
        printf 'ops_container_up{container="%s"} %s\nops_container_restarts_total{container="%s"} %s\n' "${name#/}" "$up" "${name#/}" "$restarts"
      done
  } > "$new"
  chmod 644 "$new"
  mv "$new" "$METRICS/containers.prom"
}

agents() {
  local user="${1:-root}" entry name address missed=()
  [ -n "${MONITOR_IP:-}" ] || die "MONITOR_IP, the address of this server for the others, is empty in ops.env"
  for entry in ${SERVERS:-}; do
    name="${entry%%=*}"; address="${entry#*=}"; address="${address%%:*}"
    say "$name ($address)"
    # As the person who called sudo, whose SSH keys open the servers.
    sudo -u "${SUDO_USER:-root}" --preserve-env=SSH_AUTH_SOCK ssh -o ConnectTimeout=10 "$user@$address" \
      "sudo install -d -m 755 /opt/ops && sudo tee /opt/ops/ops.sh >/dev/null && sudo env AGENT_URL='${AGENT_URL:-}' bash /opt/ops/ops.sh agent $MONITOR_IP" < "$DIR/ops.sh" || missed+=("$name")
  done
  [ "${#missed[@]}" -eq 0 ] || die "not set up: ${missed[*]}; the message above says why, and the SSH user needs sudo without a password"
}

# ---- monitoring

quoted() { printf '%s' "$1" | sed -e 's/\\/\\\\/g' -e 's/"/\\"/g'; }

secret() { # secret <file> <value> <user the program runs as>
  printf '%s' "$2" > "$STATE/secrets/$1"
  chown "$3" "$STATE/secrets/$1"
  chmod 400 "$STATE/secrets/$1"
}

targets() { # the servers and sites of ops.env, as Prometheus reads them
  local out="$CONFIG/targets" entry name address low line url words n=0 first=1
  {
    printf '[{"targets":["127.0.0.1:9100"],"labels":{"instance":"%s","wake":"yes"}}' "$NAME"
    for entry in ${SERVERS:-}; do
      name="${entry%%=*}"; address="${entry#*=}"; low=yes
      case "$address" in *:low) low=no; address="${address%:low}" ;; esac
      printf ',\n {"targets":["%s:9100"],"labels":{"instance":"%s","wake":"%s"}}' "$address" "$name" "$low"
    done
    echo ']'
  } > "$out/servers.json"
  printf 'modules:\n' > "$CONFIG/blackbox.yml"
  {
    printf '['
    while read -r url words; do
      [ -n "$url" ] || continue
      n=$((n + 1))
      printf '  site%s:\n    prober: http\n    timeout: 10s\n    http:\n      preferred_ip_protocol: ip4\n' "$n" >> "$CONFIG/blackbox.yml"
      if [ -n "$words" ]; then
        printf '      fail_if_body_not_matches_regexp: ["%s"]\n' "$(quoted "$(printf '%s' "$words" | sed 's/[][\.*^$+?(){}|]/\\&/g')")" >> "$CONFIG/blackbox.yml"
      fi
      [ "$first" = 1 ] || printf ',\n '
      first=0
      printf '{"targets":["%s"],"labels":{"__param_module":"site%s"}}' "$url" "$n"
    done <<< "${SITES:-}"
    echo ']'
  } > "$out/sites.json"
  [ "$n" -gt 0 ] || printf '  site1:\n    prober: http\n' >> "$CONFIG/blackbox.yml"
  for line in "$DIR"/targets/*.yml; do [ ! -f "$line" ] || install -m 644 "$line" "$out/own-$(basename "$line")"; done
}

routing() { # who hears of an alert: mail for all, a call for the critical ones
  local over="Over"; [ "$OPS_LANG" != ko ] || over="해결됨"
  local text='{{ range .Alerts }}{{ if eq .Status "resolved" }}['$over'] {{ end }}{{ or .Annotations.summary .Annotations.'$OPS_LANG' .Labels.alertname }}{{ "\n" }}{{ end }}'
  local title='['$NAME'] {{ if eq .Status "resolved" }}'$over': {{ end }}{{ .CommonLabels.alertname }} {{ .CommonLabels.instance }}'
  local mail chat="" call=""
  mail="    email_configs: [{to: '$MAIL_TO', send_resolved: true, html: '', text: '$text', headers: {Subject: '$title'}}]"
  [ -z "${CHAT_WEBHOOK:-}" ] || chat="    slack_configs: [{api_url_file: /secrets/chat, send_resolved: true, title: '$title', text: '$text'}]"
  [ -z "${PAGER_KEY:-}" ] || call="    pagerduty_configs: [{routing_key_file: /secrets/pager, description: '$title', details: {what: '$text'}}]"
  {
    printf "global:\n  smtp_smarthost: '%s'\n  smtp_from: '%s'\n  smtp_require_tls: %s\n" "$SMTP_HOST" "$MAIL_FROM" "${SMTP_TLS:-true}"
    [ -z "${SMTP_USER:-}" ] || printf "  smtp_auth_username: '%s'\n  smtp_auth_password_file: /secrets/smtp\n" "$SMTP_USER"
    cat <<'EOF'
route:
  receiver: morning
  group_by: [alertname, instance, about]
  repeat_interval: 24h
  routes:
    - {receiver: heartbeat, matchers: ['alertname="Heartbeat"'], group_wait: 0s, group_interval: 1m, repeat_interval: 4m}
    - {receiver: morning, matchers: ['wake="no"']}
    - {receiver: wake, matchers: ['severity="critical"'], repeat_interval: 4h}
inhibit_rules:
  - {source_matchers: ['alertname="ServerDown"'], target_matchers: ['alertname!="ServerDown"'], equal: [instance]}
  # Only where both say what they are about: without the label every alert of one server would count as the same.
  - {source_matchers: ['severity="critical"', 'about!=""'], target_matchers: ['severity="warning"', 'about!=""'], equal: [instance, about]}
receivers:
EOF
    printf '  - name: morning\n%s\n%s\n  - name: wake\n%s\n%s\n%s\n  - name: heartbeat\n' "$mail" "$chat" "$mail" "$chat" "$call"
    [ -z "${HEARTBEAT_URL:-}" ] || printf '    webhook_configs: [{url_file: /secrets/heartbeat, send_resolved: false}]\n'
  } > "$CONFIG/alertmanager.yml"
  secret smtp "${SMTP_PASSWORD:-}" 65534
  secret chat "${CHAT_WEBHOOK:-}" 65534
  secret pager "${PAGER_KEY:-}" 65534
  secret heartbeat "${HEARTBEAT_URL:-}" 65534
}

setup() {
  local key file
  for key in MAIL_TO MAIL_FROM SMTP_HOST GRAFANA_PASSWORD; do [ -n "${!key:-}" ] || die "$key is empty in ops.env"; done
  if ! docker compose version >/dev/null 2>&1; then
    grep -q '^ID=ubuntu' /etc/os-release || die "install Docker Engine with its Compose plugin first: https://docs.docker.com/engine/install/"
    apt-get update -q
    DEBIAN_FRONTEND=noninteractive apt-get install -yq docker.io docker-compose-v2 curl
    systemctl enable --quiet --now docker
  fi
  [ "$(timedatectl show -p NTP --value 2>/dev/null)" = yes ] || timedatectl set-ntp true 2>/dev/null || say "turn on clock synchronization on this server"
  # Written and checked beside the settings in use, which stay as they are when something is wrong.
  CONFIG=$STATE/config.new
  [ ! -d "$CONFIG" ] || rm -r "$CONFIG"
  install -d -m 755 "$STATE" "$CONFIG" "$CONFIG/alerts" "$CONFIG/targets" "$STATE/secrets" "$METRICS"
  install -d -m 700 "$STATE/dumps"

  agent local
  targets
  routing
  secret grafana "$GRAFANA_PASSWORD" 472
  for file in "$DIR/ops-alerts.yml" "$DIR"/alerts/*.yml; do [ ! -f "$file" ] || install -m 644 "$file" "$CONFIG/alerts/"; done
  install -m 644 "$DIR/ops-dashboard.json" "$CONFIG/dashboard.json"

  compose --progress quiet pull
  compose run --rm --no-deps -T --entrypoint promtool prometheus check config /etc/prometheus/prometheus.yml > "$STATE/check.txt" 2>&1 || { cat "$STATE/check.txt"; die "an alert rule or a target file is wrong; nothing was changed"; }
  compose run --rm --no-deps -T --entrypoint amtool alertmanager check-config /config/alertmanager.yml > "$STATE/check.txt" 2>&1 || { cat "$STATE/check.txt"; die "a mail or call setting in ops.env is wrong; nothing was changed"; }
  [ ! -d "$STATE/config" ] || rm -r "$STATE/config"
  mv "$CONFIG" "$STATE/config"
  CONFIG=$STATE/config
  compose --progress quiet up -d --force-recreate --remove-orphans
  for file in 9090/-/ready 9093/-/ready 9115/-/healthy 3000/api/health; do
    curl -fsS --retry 40 --retry-delay 2 --retry-all-errors -o /dev/null "http://127.0.0.1:$file" 2>/dev/null || die "a part does not start: docker compose -f $DIR/ops-compose.yaml logs"
  done
  compose exec -T grafana sh -c 'grafana cli admin reset-admin-password --password-from-stdin < /run/secrets/grafana' >/dev/null 2>&1 || say "Grafana kept its old password"

  if [ -n "${BACKUP_REPO:-}${BACKUP_REPO_NEAR:-}" ]; then
    [ -n "${BACKUP_PASSWORD:-}" ] || die "BACKUP_PASSWORD is empty in ops.env"
    each_repo start_repo || die "the place for the backups does not answer"
    unit backup "Back up to every place" "OnCalendar=*-*-* ${BACKUP_AT:-02:30}:00"
    unit verify "Bring the newest backup back for a try" "OnCalendar=Sun *-*-* ${VERIFY_AT:-05:00}:00"
  else
    say "no backups: BACKUP_REPO is empty in ops.env"
  fi
  note
  say "ready; see it with: ssh -L 3000:127.0.0.1:3000 <this server>, then http://localhost:3000 (admin)"
  say "now run: sudo bash ops.sh test"
}

amtool() { compose exec -T alertmanager amtool --alertmanager.url=http://127.0.0.1:9093 "$@"; }

try_alerts() {
  # A name of its own each time: the same alert again within four hours would not be sent.
  amtool alert add alertname=Test severity=critical "instance=\"$NAME $(date +%H:%M:%S)\"" \
    --annotation='en="This is a test: whoever is called at night has to get this."' \
    --annotation='ko="시험 알림입니다. 밤에 깨워야 할 사람에게 이 알림이 와야 합니다."' \
    --end="$(date -u -d '+2 minutes' +%Y-%m-%dT%H:%M:%SZ)"
  say "sent; within a minute it has to arrive by mail${CHAT_WEBHOOK:+, in the chat}${PAGER_KEY:+ and as a call}"
}

ask() {
  local answer
  answer="$(compose exec -T prometheus promtool query instant http://127.0.0.1:9090 "$1" | sed -E 's/ => (.*) @\[.*/ \1/')"
  echo "${answer:-  none}"
}

status() {
  echo "Not answering:"; ask 'up == 0 or probe_success == 0'
  echo "Alerts that are on:"; ask 'ALERTS{alertstate="firing",alertname!="Heartbeat"}'
  echo "Hours since the last good backup, and since one was brought back for a try:"
  ask 'round((time() - ops_backup_seconds) / 3600, 0.1)'; ask 'round((time() - ops_verify_seconds) / 3600, 0.1)'
}

# ---- backups

repo_restic() { # repo_restic <far|near> [docker options --] <restic arguments>
  local repo="$BACKUP_REPO" options=(--rm -i --network host --hostname "$NAME" -v ops-restic-cache:/root/.cache/restic) key
  [ "$1" = far ] || repo="$BACKUP_REPO_NEAR"
  shift
  for key in $(compgen -e | grep -E '^(AWS_|AZURE_|B2_|GOOGLE_|OS_|RESTIC_)'); do options+=(-e "$key"); done
  case "$repo" in
    /*) options+=(-v "$repo:$repo") ;;
    sftp:*) options+=(-v /root/.ssh:/root/.ssh:ro) ;;
  esac
  while [ "${1:-}" = -v ]; do options+=(-v "$2"); shift 2; done
  RESTIC_REPOSITORY="$repo" RESTIC_PASSWORD="$BACKUP_PASSWORD" docker run "${options[@]}" -e RESTIC_REPOSITORY -e RESTIC_PASSWORD \
    "${IMAGE_PREFIX:-}restic/restic:0.20.0" "$@"
}

each_repo() { # each_repo <function> [arguments]: every place there is, also after one failed
  local bad=0
  [ -z "${BACKUP_REPO_NEAR:-}" ] || "$1" near "${@:2}" || bad=1
  [ -z "${BACKUP_REPO:-}" ] || "$1" far "${@:2}" || bad=1
  return "$bad"
}

start_repo() { repo_restic "$1" cat config >/dev/null 2>&1 || repo_restic "$1" init; }

mark() { # mark <metric> <place>: the time of the last success, for the monitoring
  local file="$METRICS/$1-$2.prom"
  printf '# TYPE ops_%s_seconds gauge\nops_%s_seconds{place="%s"} %s\n' "$1" "$1" "$2" "$(date +%s)" > "$file.new"
  chmod 644 "$file.new"
  mv "$file.new" "$file"
}

in_db() { # in_db <container> <script>: run it there with the database's own root password at hand
  docker exec -i "$1" sh -c 'p="${MARIADB_ROOT_PASSWORD:-${MYSQL_ROOT_PASSWORD:-}}"; f="${MARIADB_ROOT_PASSWORD_FILE:-${MYSQL_ROOT_PASSWORD_FILE:-}}"
    [ -z "$f" ] || p="$(cat "$f")"; [ -z "$p" ] || export MYSQL_PWD="$p"; '"$2"
}

dump_all() {
  local entry kind container base user file
  for entry in ${DUMPS:-}; do
    IFS=: read -r kind container base user <<< "$entry"
    file="$STATE/dumps/$base.dump"
    case "$kind" in
      postgres) docker exec "$container" pg_dump -U "${user:-postgres}" -Fc "$base" > "$file.new" ;;
      mariadb) in_db "$container" "mariadb-dump -u${user:-root} --single-transaction --routines --triggers --events '$base'" > "$file.new" ;;
      mysql) in_db "$container" "mysqldump -u${user:-root} --single-transaction --routines --triggers --events '$base'" > "$file.new" ;;
      *) die "DUMPS: $entry does not start with postgres:, mariadb: or mysql:" ;;
    esac
    [ -s "$file.new" ] || die "the dump of $base is empty"
    mv "$file.new" "$file"
  done
  # Whatever else has to be written out first, such as an application's own export into $DUMP_FOLDER.
  [ ! -f "$DIR/before-backup.sh" ] || DUMP_FOLDER="$STATE/dumps" bash "$DIR/before-backup.sh"
}

backup_to() {
  local path mounts=(-v "$STATE/dumps:$STATE/dumps:ro") paths=("$STATE/dumps")
  for path in ${BACKUP_PATHS:-}; do
    [ -e "$path" ] || { say "$path of BACKUP_PATHS is not there"; return 1; }
    mounts+=(-v "$path:$path:ro"); paths+=("$path")
  done
  repo_restic "$1" "${mounts[@]}" backup --quiet --host "$NAME" "${paths[@]}" || { say "backup to the $1 place failed"; return 1; }
  mark backup "$1"
  [ "${BACKUP_KEEP:-yes}" = no ] || repo_restic "$1" forget --quiet --host "$NAME" --group-by host --prune \
    --keep-daily "${KEEP_DAYS:-14}" --keep-weekly "${KEEP_WEEKS:-8}" --keep-monthly "${KEEP_MONTHS:-12}" || { say "old backups at the $1 place could not be removed"; return 1; }
}

backup() {
  exec 9> "$STATE/lock"
  flock -w 3600 9 || die "another backup is still running"
  dump_all
  each_repo backup_to || die "not every backup worked"
  say "backed up"
}

place() { [ -n "${BACKUP_REPO:-}" ] && echo far || echo near; }

restore() {
  [ -n "${1:-}" ] && [ -n "${2:-}" ] || die "say what and where to: restore <id or latest> <new folder>"
  [ ! -e "$2" ] || [ -z "$(ls -A "$2")" ] || die "$2 is not empty; files are only brought back into a new folder"
  install -d -m 700 "$2"
  repo_restic "${FROM:-$(place)}" -v "$(cd "$2" && pwd):/to" --no-lock restore "$1" --host "$NAME" --target /to
  say "the files are in $2; compare them before you copy any of them back"
}

bring_db() { # bring_db <place> <snapshot> <database> <new name>
  local entry kind container base user missing="" whole=""
  [ "$4" != "$3" ] || { missing="IF NOT EXISTS"; whole="--single-transaction"; } # its own name: only for an empty one
  for entry in ${DUMPS:-}; do
    IFS=: read -r kind container base user <<< "$entry"
    [ "$base" = "$3" ] || continue
    case "$kind" in
      postgres)
        { [ -n "$whole" ] && docker exec "$container" psql -U "${user:-postgres}" -d "$4" -c '' >/dev/null 2>&1; } ||
          docker exec "$container" createdb -U "${user:-postgres}" "$4" || return 1
        repo_restic "$1" --no-lock dump --host "$NAME" "$2" "$STATE/dumps/$base.dump" | docker exec -i "$container" pg_restore -U "${user:-postgres}" --no-owner --exit-on-error $whole -d "$4" ;;
      *)
        in_db "$container" "\$(command -v mariadb || command -v mysql) -u${user:-root} -e 'CREATE DATABASE $missing \`$4\`'" < /dev/null || return 1
        repo_restic "$1" --no-lock dump --host "$NAME" "$2" "$STATE/dumps/$base.dump" | in_db "$container" "\$(command -v mariadb || command -v mysql) -u${user:-root} '$4'" ;;
    esac
    return
  done
  say "$3 is not among the DUMPS of ops.env"
  return 1
}

count_db() { # how many tables the database has, 0 when it is not there; fails when that cannot be told
  local entry kind container base user there
  for entry in ${DUMPS:-}; do
    IFS=: read -r kind container base user <<< "$entry"
    [ "$base" = "$1" ] || continue
    if [ "$kind" = postgres ]; then
      there="$(docker exec "$container" psql -U "${user:-postgres}" -d postgres -Atc "SELECT count(*) FROM pg_database WHERE datname='$2'")" || return 1
      if [ "$there" = 0 ]; then echo 0; else docker exec "$container" psql -U "${user:-postgres}" -d "$2" -Atc "SELECT count(*) FROM pg_stat_user_tables"; fi || return 1
    else
      in_db "$container" "\$(command -v mariadb || command -v mysql) -u${user:-root} -Ne \"SELECT count(*) FROM information_schema.tables WHERE table_schema='$2'\"" < /dev/null
    fi
  done
}

drop_try() { # only ever the copy made for a try
  local entry kind container base user
  for entry in ${DUMPS:-}; do
    IFS=: read -r kind container base user <<< "$entry"
    [ "$base" = "$1" ] || continue
    if [ "$kind" = postgres ]; then docker exec "$container" dropdb -U "${user:-postgres}" --if-exists "${base}_try" 2>/dev/null
    else in_db "$container" "\$(command -v mariadb || command -v mysql) -u${user:-root} -e 'DROP DATABASE IF EXISTS \`${base}_try\`'" < /dev/null; fi
  done
}

restore_db() {
  [ -n "${1:-}" ] || die "say which database: restore-db <database> [id or latest]"
  local live
  live="$(count_db "$1" "$1")" || die "cannot look into $1, so nothing was changed; see that its container runs"
  [ -n "$live" ] || die "$1 is not among the DUMPS of ops.env"
  if [ "$live" -eq 0 ]; then # lost, or new and empty: there is nothing to keep beside it
    bring_db "${FROM:-$(place)}" "${2:-latest}" "$1" "$1" || die "not brought back; if $1 holds a part of its tables now, drop it before the next try"
    say "$1 was empty or gone, so the backup is in its place, with $(count_db "$1" "$1") tables; start what uses it"
    return
  fi
  bring_db "${FROM:-$(place)}" "${2:-latest}" "$1" "$1_restored" || die "not brought back; if $1_restored is there from before, rename or drop it first"
  say "$1_restored has $(count_db "$1" "$1_restored") tables, the live $1 has $(count_db "$1" "$1"); the live one was not touched"
}

verify_place() {
  local entry base
  repo_restic "$1" check --quiet || { say "the backups at the $1 place are damaged"; return 1; }
  for entry in ${DUMPS:-}; do
    base="$(cut -d: -f3 <<< "$entry")"
    drop_try "$base" || return 1
    bring_db "$1" latest "$base" "${base}_try" || { drop_try "$base"; say "$base could not be brought back from the $1 place"; return 1; }
    [ "$(count_db "$base" "${base}_try")" -gt 0 ] || { drop_try "$base"; say "$base came back empty from the $1 place"; return 1; }
    drop_try "$base"
  done
  [ -n "${DUMPS:-}" ] || [ -n "$(repo_restic "$1" --no-lock ls --host "$NAME" latest | head -n 3)" ] || { say "the newest backup at the $1 place is empty"; return 1; }
  mark verify "$1"
}

verify() {
  exec 9> "$STATE/lock"
  flock -w 7200 9 || die "a backup is still running"
  each_repo verify_place || die "a backup could not be brought back"
  say "every newest backup was brought back for a try"
}

list_snapshots() { say "$1 place"; repo_restic "$1" --no-lock snapshots --host "$NAME" --compact; }

# ----

[ "$(id -u)" -eq 0 ] || die "run it with sudo"
command="${1:-}"
[ "$#" -eq 0 ] || shift
case "$command" in
  agent) agent "${1:?the address of the monitoring server}" ;;
  note) note ;;
  setup | agents | status | backup | restore | verify) load; "$command" "$@" ;;
  test) load; try_alerts ;;
  snapshots) load; each_repo list_snapshots ;;
  restore-db) load; restore_db "$@" ;;
  *) sed -n '5,13s/^#  *//p' "${BASH_SOURCE[0]}"; exit 1 ;;
esac
