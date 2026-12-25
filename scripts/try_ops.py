#!/usr/bin/env python3
"""Try the operations base for real, before a release that changes it or its versions.

python3 scripts/try_ops.py          # about ten minutes, needs Docker and the network
python3 scripts/try_ops.py --keep   # leaves the test servers running to look at

It starts two Ubuntu servers with systemd and one that takes every mail and web request, all as containers
named ops-try-*, installs the base on the first with its own `setup`, breaks things and reads which alerts arrive.
It removes only what it started.
"""

import argparse
import email
import email.policy
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

BASE = Path(__file__).resolve().parents[1] / "skills" / "infra-team" / "base"
RULES = Path(__file__).resolve().parents[1] / "tests" / "ops-rules.yml"
FILES = ("ops.sh", "ops-compose.yaml", "ops-alerts.yml", "ops-dashboard.json")
IMAGE = """FROM ubuntu:24.04
RUN apt-get update -q && DEBIAN_FRONTEND=noninteractive apt-get install -yq systemd systemd-sysv dbus curl openssh-server sudo iproute2 ca-certificates \\
 && systemctl mask systemd-logind getty.target console-getty.service && rm -f /usr/sbin/policy-rc.d
STOPSIGNAL SIGRTMIN+3
CMD ["/sbin/init"]
"""
SINK = '''import http.server, os, socketserver, threading
def note(kind, text):
    with open("/out/" + kind, "a", encoding="utf-8") as f: f.write(text + "\\n=====\\n")
class Mail(socketserver.StreamRequestHandler):
    def handle(self):
        say = lambda t: self.wfile.write((t + "\\r\\n").encode()); say("220 try"); data = None
        for raw in self.rfile:
            line = raw.decode("utf-8", "replace").rstrip("\\r\\n")
            if data is not None:
                if line == ".": note("mail", "\\n".join(data)); data = None; say("250 ok")
                else: data.append(line)
            elif line.upper() == "DATA": data = []; say("354 go on")
            elif line.upper() == "QUIT": say("221 bye"); return
            else: say("250 ok")
class Web(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        body = b"broken" if os.path.exists("/out/down") else b"<h1>Welcome (v1.0)</h1>"
        self.send_response(200); self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)
    def do_POST(self):
        note("web", self.path + " " + self.rfile.read(int(self.headers.get("Content-Length", 0))).decode("utf-8", "replace"))
        self.send_response(200); self.send_header("Content-Length", "2"); self.end_headers(); self.wfile.write(b"ok")
    def log_message(self, *a): pass
class Server(socketserver.ThreadingTCPServer): allow_reuse_address = True; daemon_threads = True
os.makedirs("/out", exist_ok=True)
threading.Thread(target=Server(("", 25), Mail).serve_forever, daemon=True).start(); Server(("", 80), Web).serve_forever()
'''
SETTINGS = """NAME='shop'
OPS_LANG='ko'
MAIL_TO='oncall@example.com'
MAIL_FROM='shop@example.com'
SMTP_HOST='ops-try-sink:25'
SMTP_TLS='false'
CHAT_WEBHOOK='http://ops-try-sink/chat'
HEARTBEAT_URL='http://ops-try-sink/heartbeat'
GRAFANA_PASSWORD='gr$fana"1'
MONITOR_IP='{monitor}'
SERVERS='web1={other} later={other}9'
SITES='
http://ops-try-sink/ Welcome (v1.0)
'
BACKUP_REPO_NEAR='/srv/near'
BACKUP_REPO='/srv/far'
BACKUP_PASSWORD='two words'
BACKUP_PATHS='/srv/app /etc/hostname'
DUMPS='postgres:pg:orders mariadb:maria:crm'
"""
OWN = """groups:
  - name: own
    rules:
      - {alert: QueueStuck, expr: "vector(9) > 5", labels: {severity: critical}, annotations: {summary: "STUCK {{ $value }}"}}
      - {alert: QueueLong, expr: "vector(7) > 5", labels: {severity: warning}, annotations: {summary: "QUEUE {{ $value }}"}}
"""
failed = []


def docker(*words, text=None, quiet=False):
    done = subprocess.run(["docker", *words], input=text, capture_output=True, text=True)
    if done.returncode and not quiet:
        sys.exit(f"docker {' '.join(words)[:200]}\n{done.stdout[-1500:]}{done.stderr[-1500:]}")
    return done


def run(script, server="mon"):
    done = docker("exec", "-i", f"ops-try-{server}", "bash", "-s", text=script, quiet=True)
    return done.returncode, done.stdout + done.stderr


def ops(words):
    return run(f"bash /opt/shop/ops.sh {words}")


def expect(what, good, said=""):
    print(("ok    " if good else "FAILED"), what, flush=True)
    if not good:
        failed.append(what)
        print(said[-1500:])


def put(name, text):
    docker("exec", "-i", "ops-try-mon", "sh", "-c", f"mkdir -p $(dirname {name}) && cat > {name}", text=text)


def mails():
    said = docker("exec", "ops-try-sink", "sh", "-c", "cat /out/mail 2>/dev/null || true").stdout
    read = [email.message_from_string(one, policy=email.policy.default) for one in said.split("\n=====\n") if "Subject" in one]
    return [f"{m['Subject']} | {m.get_body(('plain',)).get_content().strip()}" for m in read]


def wait_mail(what, words, minutes=7):
    until = time.monotonic() + minutes * 60
    while time.monotonic() < until and not any(all(w in one for w in words) for one in mails()):
        time.sleep(5)
    expect(what, any(all(w in one for w in words) for one in mails()), "\n".join(mails()))


def start():
    with tempfile.TemporaryDirectory() as folder:
        (Path(folder) / "Dockerfile").write_text(IMAGE)
        docker("build", "-q", "--force-rm", "-t", "ops-try", folder)
    docker("network", "create", "ops-try")
    docker("run", "-d", "--name", "ops-try-sink", "--network", "ops-try", "python:3-alpine", "python", "-u", "-c", SINK)
    server = ("run", "-d", "--network", "ops-try", "--privileged", "--cgroupns=private", "--tmpfs", "/run", "--tmpfs", "/tmp")
    docker(*server, "--name", "ops-try-mon", "--hostname", "mon", "-v", "/var/lib/docker", "-v", "/var/lib/containerd", "ops-try")
    docker(*server, "--name", "ops-try-web1", "--hostname", "web1", "ops-try")
    time.sleep(6)
    where = {n: docker("inspect", "-f", "{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}", f"ops-try-{n}").stdout.strip() for n in ("mon", "web1")}
    for name in FILES:
        put(f"/opt/shop/{name}", (BASE / name).read_text(encoding="utf-8"))
    put("/opt/shop/ops.env", SETTINGS.format(monitor=where["mon"], other=where["web1"]))
    run("mkdir -p /srv/app /srv/near /srv/far; echo hello > /srv/app/a.txt; mkdir -p /root/.ssh; ssh-keygen -q -t ed25519 -N '' -f /root/.ssh/id_ed25519;"
        "printf 'Host *\\n StrictHostKeyChecking accept-new\\n' > /root/.ssh/config")
    key = run("cat /root/.ssh/id_ed25519.pub")[1]
    run(f"mkdir -p /root/.ssh; echo '{key.strip()}' > /root/.ssh/authorized_keys; chmod 600 /root/.ssh/authorized_keys; systemctl enable --now ssh", "web1")


def trial():
    code, said = ops("setup")
    expect("setup installs Docker and starts every part", code == 0 and run("docker ps -q | wc -l")[1].strip() == "4", said)
    put("/srv/rules/test.yml", RULES.read_text(encoding="utf-8"))
    code, said = run("docker run --rm -v /var/lib/ops/config/alerts:/etc/prometheus/alerts:ro -v /srv/rules:/t:ro --entrypoint promtool $(docker inspect -f '{{.Config.Image}}' ops-prometheus-1) test rules /t/test.yml")
    expect("the alert rules answer made-up measurements as they should", code == 0 and "SUCCESS" in said, said)
    code, said = ops("agents")
    expect("the second server is measured over SSH, and one that is not there is named", code != 0 and "not set up: later;" in said and run("systemctl is-active node_exporter", "web1")[1].strip() == "active", said)
    code, said = run("curl -fsS -u 'admin:gr$fana\"1' http://127.0.0.1:3000/api/search")
    expect("Grafana takes the password and has the dashboard", '"uid":"ops"' in said, said)
    code, said = run("""docker run -d --name pg --restart unless-stopped -e POSTGRES_PASSWORD=x postgres:18-alpine
printf rootpw > /srv/dbpw; chmod 644 /srv/dbpw
docker run -d --name maria --restart unless-stopped -v /srv/dbpw:/run/secrets/r:ro -e MARIADB_ROOT_PASSWORD_FILE=/run/secrets/r -e MARIADB_DATABASE=crm mariadb:12
for i in $(seq 60); do docker exec maria mariadb -uroot -prootpw -e 'SELECT 1' crm && docker exec pg psql -U postgres -c 'SELECT 1' && break; sleep 2; done; sleep 4
docker exec pg psql -U postgres -c 'CREATE DATABASE orders'
docker exec pg psql -U postgres -d orders -c 'CREATE TABLE a AS SELECT g id FROM generate_series(1, 5000) g'
docker exec maria mariadb -uroot -prootpw crm -e "CREATE TABLE c(n varchar(20)); INSERT INTO c VALUES (0xEAB080)" """)
    code, said = ops("backup")
    expect("files and two databases are backed up to two places", code == 0 and "backed up" in said, said)
    code, said = ops("verify")
    expect("the newest backups are brought back for a try", code == 0, said)
    ops("restore-db orders"), ops("restore-db crm")
    said = run("docker exec pg psql -U postgres -d orders_restored -Atc 'SELECT count(*) FROM a'; docker exec maria mariadb -uroot -prootpw -Ne 'SELECT hex(n) FROM crm_restored.c'")[1]
    expect("both databases come back beside the live ones", said.split() == ["5000", "EAB080"], said)
    run("""docker exec pg psql -U postgres -c 'ALTER DATABASE orders RENAME TO orders_old'
docker exec maria mariadb -uroot -prootpw -e 'DROP DATABASE crm; CREATE DATABASE crm'""")
    lost = [ops("restore-db orders"), ops("restore-db crm")]
    run("docker exec pg psql -U postgres -c 'DROP DATABASE orders' -c 'CREATE DATABASE orders'")
    lost.append(ops("restore-db orders"))
    said = run("docker exec pg psql -U postgres -d orders -Atc 'SELECT count(*) FROM a'; docker exec maria mariadb -uroot -prootpw -Ne 'SELECT hex(n) FROM crm.c'")[1]
    expect("a database that is gone or empty comes back in its own place", said.split() == ["5000", "EAB080"] and all(c == 0 and "in its place" in s for c, s in lost), said + str(lost))
    run("docker exec maria mariadb -uroot -prootpw -e \"INSERT INTO crm.c VALUES ('new'); DROP DATABASE crm_restored\"; docker stop maria")
    code, said = ops("restore-db crm")
    run("docker start maria; for i in $(seq 60); do docker exec maria mariadb -uroot -prootpw -e 'SELECT 1' crm && break; sleep 2; done")
    ops("restore-db crm")
    rows = run("docker exec maria mariadb -uroot -prootpw -Ne 'SELECT count(*) FROM crm.c UNION ALL SELECT count(*) FROM crm_restored.c'")[1]
    expect("a database that does not answer or holds data is never written over", code != 0 and "nothing was changed" in said and rows.split() == ["2", "1"], said + rows)
    code, said = ops("restore latest /srv/back")
    again = ops("restore latest /srv/back")[0]
    expect("files come back into a new folder and never into one in use", code == 0 and again != 0 and "hello" in run("cat /srv/back/srv/app/a.txt")[1], said)

    put("/opt/shop/alerts/own.yml", "nonsense: [")
    code, said = ops("setup")
    ready = run("docker restart ops-prometheus-1; sleep 8; curl -fsS http://127.0.0.1:9090/-/ready")[0]
    expect("a wrong alert file changes nothing", code != 0 and ready == 0, said)
    put("/opt/shop/alerts/own.yml", OWN)
    code, said = ops("setup")
    expect("setup again takes the design's own alert", code == 0, said)

    ops("test")
    wait_mail("the test alert arrives by mail", ["Test shop", "시험 알림입니다"], 2)
    wait_mail("the design's own warning arrives beside its critical one", ["QueueLong", "QUEUE 7"], 2)
    docker("exec", "ops-try-sink", "touch", "/out/down")
    run("docker stop maria")
    run("systemctl stop node_exporter", "web1")
    wait_mail("a page without its words is reported", ["SiteDown", "응답하지 않습니다"])
    wait_mail("a stopped container is reported", ["ContainerDown", "maria"])
    wait_mail("a silent server is reported", ["ServerDown web1"])
    docker("exec", "ops-try-sink", "rm", "/out/down")
    run("docker start maria")
    run("systemctl start node_exporter", "web1")
    wait_mail("the end of a trouble is reported", ["해결됨: SiteDown"], 9)
    expect("nobody is called for a server never connected", not any("ServerDown later" in one for one in mails()))
    web = docker("exec", "ops-try-sink", "cat", "/out/web").stdout
    expect("chat and heartbeat are reached", "/chat " in web and "/heartbeat " in web, web)

    code, said = run("f=$(find /srv/near/data -type f | head -n 1); echo broken > $f; bash /opt/shop/ops.sh verify")
    expect("a damaged backup is noticed", code != 0 and "damaged" in said, said)
    code, said = run("echo 'EXTRA=<fill in>' >> /opt/shop/ops.env; bash /opt/shop/ops.sh backup")
    expect("a value not filled in stops it", code != 0 and "ops.env still has a value" in said, said)
    run("sed -i '$d' /opt/shop/ops.env")
    put("/opt/shop/targets/later.yml", '- targets: ["<address>:9100"]\n')
    code, said = run("bash /opt/shop/ops.sh setup")
    expect("a target not filled in stops it", code != 0 and "targets/later.yml still has a value" in said, said)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--keep", action="store_true", help="leave the test servers running")
    keep = parser.parse_args().keep
    if re.search(r"^ops-try", docker("ps", "-a", "--format", "{{.Names}}").stdout, re.M):
        sys.exit("ops-try-* containers are there from before; look at them and remove them first")
    try:
        start()
        trial()
    finally:
        if not keep:
            docker("rm", "-f", "-v", "ops-try-sink", "ops-try-mon", "ops-try-web1", quiet=True)
            docker("network", "rm", "ops-try", quiet=True)
            docker("image", "rm", "ops-try", quiet=True)
    print("everything worked" if not failed else f"{len(failed)} failed: " + "; ".join(failed))
    sys.exit(bool(failed))


if __name__ == "__main__":
    main()
