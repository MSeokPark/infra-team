#!/usr/bin/env python3
"""Try the server base for real, before a release that changes it.

python3 scripts/try_host.py                        # about five minutes for each system, needs Docker and the network
python3 scripts/try_host.py --image debian:13      # one system only
python3 scripts/try_host.py --keep                 # leaves the test servers running to look at

It starts a server with systemd and a visitor's computer beside it, as containers named host-try-*, puts the example
app on the server with host.sh, and asks from the visitor's computer what can be reached. It removes only what it started.
"""

import argparse
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1] / "skills" / "infra-team"
BASE = SKILL / "base"
IMAGES = ("ubuntu:24.04", "ubuntu:26.04", "debian:13", "debian:12")
FILE = """FROM {image}
RUN apt-get update -q && DEBIAN_FRONTEND=noninteractive apt-get install -yq systemd systemd-sysv dbus curl openssh-server sudo iproute2 ca-certificates netcat-openbsd openssl \\
 && systemctl mask systemd-logind getty.target console-getty.service && rm -f /usr/sbin/policy-rc.d
STOPSIGNAL SIGRTMIN+3
CMD ["/sbin/init"]
"""
failed = []


def docker(*words, text=None, quiet=False):
    done = subprocess.run(["docker", *words], input=text, capture_output=True, text=True)
    if done.returncode and not quiet:
        sys.exit(f"docker {' '.join(words)[:200]}\n{done.stdout[-1500:]}{done.stderr[-1500:]}")
    return done


def run(script, server="server"):
    done = docker("exec", "-i", f"host-try-{server}", "bash", "-s", text=script, quiet=True)
    return done.returncode, done.stdout + done.stderr


def host(words, folder="/root/loans"):
    return run(f"cd / && bash {folder}/host.sh {words}")


def expect(what, good, said=""):
    print(("ok    " if good else "FAILED"), what, flush=True)
    if not good:
        failed.append(what)
        print(str(said)[-2500:])


def put(name, text):
    docker("exec", "-i", "host-try-server", "sh", "-c", f"mkdir -p $(dirname {name}) && cat > {name}", text=text)


def example(reference, language, nth=0):
    return re.findall(rf"```{language}\n(.*?)```", (SKILL / "references" / reference).read_text(encoding="utf-8"), re.S)[nth]


def start(image):
    with tempfile.TemporaryDirectory() as folder:
        (Path(folder) / "Dockerfile").write_text(FILE.format(image=image))
        docker("build", "-q", "--force-rm", "-t", "host-try", folder)
    docker("network", "create", "host-try")
    server = ("run", "-d", "--network", "host-try", "--privileged", "--cgroupns=private", "--tmpfs", "/run", "--tmpfs", "/tmp")
    docker(*server, "--name", "host-try-server", "--hostname", "server", "-v", "/var/lib/docker", "-v", "/var/lib/containerd", "host-try")
    docker(*server, "--name", "host-try-visitor", "--hostname", "visitor", "host-try")
    time.sleep(6)
    for name in ("app_base.py", "app-base.js", "app-base.css", "app-team.js", "host.sh"):
        put(f"/root/loans/{name}", (BASE / name).read_text(encoding="utf-8"))
    put("/root/loans/loans_server.py", example("base-server.md", "python"))
    head = example("base-page.md", "html").split("<body>")[0]
    put("/root/loans/loans.html", head + "<body>\n" + example("base-server.md", "html") + "</body></html>\n")


def address(name):
    return docker("inspect", "-f", "{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}", f"host-try-{name}").stdout.strip()


def reach(port, path="/", scheme="http", name=None, more=""):
    """What a visitor's computer gets: the status, or 000 when nothing answers."""
    where = address("server")
    to = f"--resolve {name}:{port}:{where} {scheme}://{name}:{port}{path}" if name else f"{scheme}://{where}:{port}{path}"
    return run(f"curl -ks -o /tmp/got -w '%{{http_code}}' --max-time 5 {more} {to}", "visitor")[1]


def trial():
    code, said = host("app loans.example.test own")
    expect("setup refuses nothing on a new server and the app runs at its address", code == 0 and "https://loans.example.test is ready" in said, said)
    expect("without a key, passwords stay on and it says so", "PASSWORDS STILL OPEN THIS SERVER" in said, said)
    link = re.search(r"https://loans\.example\.test/#key=(\S+)", said)
    expect("the organiser's link has the address people use", link, said)
    expect("a visitor reaches the app over HTTPS", reach(443, "/healthz", "https", "loans.example.test") == "200")
    expect("http leads to https", reach(80, "/", "http", "loans.example.test") == "308")
    expect("the app's own port is closed to a visitor", reach(8420) == "000")
    join = f"""curl -ks -c /tmp/c -b /tmp/c -H 'Content-Type: application/json' -H 'Origin: https://loans.example.test' --resolve loans.example.test:443:{address('server')} """
    code, said = run(join + f"""-d '{{"name":"Boss","team":"IT","key":"{link[1] if link else ''}"}}' https://loans.example.test/api/join; grep -c TRUE /tmp/c; cat /tmp/c""", "visitor")
    expect("the organiser joins through the web server, with a cookie for HTTPS only", re.search(r"loans\.example\.test\s+FALSE\s+/\s+TRUE", said), said)
    run(join + """-d '{"name":"Camera","stock":2}' https://loans.example.test/api/things""", "visitor")
    code, said = run(join + "https://loans.example.test/api/state", "visitor")
    expect("an entry is kept and the address to share is the public one", '"Camera"' in said, said)
    code, said = run("systemd-analyze security app-loans --no-pager | tail -n 1; ps -o user= -C python3; stat -c '%U %a' /var/lib/app-loans /var/lib/app-loans/loans.db")
    expect("the app runs as a user of its own and keeps its data to itself", "app-loans 700" in said and "app-loans 600" in said and "root" not in said.split("stat")[0].split("\n")[1], said)
    print("      " + said.split("\n")[0].strip())

    # an update that does not start, then a good one
    run("cp /root/loans/loans_server.py /root/keep.py; echo 'raise SystemExit(\"broken\")' > /root/loans/loans_server.py.new; { cat /root/loans/loans_server.py.new /root/keep.py; } > /root/loans/loans_server.py; rm /root/loans/loans_server.py.new")
    code, said = host("app loans.example.test own")
    expect("a version that does not start is taken back", code != 0 and "the one before runs again" in said and reach(443, "/healthz", "https", "loans.example.test") == "200", said)
    run("sed 's/Equipment loans/Things to lend/; s/photo INTEGER);/photo INTEGER, place TEXT NOT NULL);/' /root/keep.py > /root/loans/loans_server.py")
    put("/root/loans/ops.env", "SMTP_PASSWORD='secret'\n")
    code, said = host("app loans.example.test own")
    expect("newer files update it", code == 0 and "updated: https://loans.example.test" in said and "#key=" not in said, said)
    code, said = run(join + "https://loans.example.test/api/state", "visitor")
    expect("the entries and the sign-in are still there, with the new column", '"Camera"' in said and '"place": ""' in said and '"organiser": true' in said, said)
    expect("a copy was made before the update", "-before-" in said, said)
    expect("no file of passwords goes along", run("ls -A /opt/app-loans/current/ | grep -c env")[1].strip() == "0")
    run("rm /root/loans/ops.env")

    # keys, and the firewall
    run("ssh-keygen -q -t ed25519 -N '' -f /root/.ssh/id_ed25519", "visitor")
    key = run("cat /root/.ssh/id_ed25519.pub", "visitor")[1].strip()
    run(f"mkdir -p /root/.ssh && echo '{key}' > /root/.ssh/authorized_keys && chmod 700 /root/.ssh && chmod 600 /root/.ssh/authorized_keys; echo root:secret | chpasswd; systemctl start ssh")
    put("/root/loans/host.env", "TIMEZONE='Asia/Seoul'\nDOCKER='yes'\nOPEN='8082 8083@203.0.113.0/24'\nHOST_LANG='ko'\n")
    code, said = host("setup")
    expect("setup runs again, in Korean, with Docker", code == 0 and "SSH는 비밀번호 없이" in said and "Docker가 준비" in said and "8082" in said, said)
    code, said = run(f"ssh -o StrictHostKeyChecking=no -o BatchMode=yes root@{address('server')} hostname; ssh -v -o StrictHostKeyChecking=no -o PubkeyAuthentication=no -o BatchMode=yes root@{address('server')} true 2>&1 | grep 'can continue'", "visitor")
    expect("SSH takes the key and offers no password", "server" in said and "password" not in said, said)
    code, said = run("docker pull -q nginx:1.29-alpine >/dev/null; docker pull -q alpine:3 >/dev/null; for p in 8081 8082 8083; do docker run -d --name w$p --restart unless-stopped -p $p:80 nginx:1.29-alpine || exit 1; done; docker run --rm alpine:3 wget -qO- -T 8 http://example.com | grep -c 'Example Domain'; sleep 2; curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:8081/")
    expect("containers reach the internet and the server reaches them", code == 0 and said.strip().endswith("1\n200"), said)
    expect("a port Docker publishes is closed until OPEN names it", (reach(8081), reach(8082)) == ("000", "200"), (reach(8081), reach(8082)))
    expect("a port for one network is closed for another", reach(8083) == "000")
    put("/root/loans/host.env", f"DOCKER='yes'\nOPEN='8083@{address('visitor')}'\nWEB_FROM='203.0.113.0/24'\n")
    code, said = host("setup")
    expect("changed settings are taken over", code == 0 and (reach(8082), reach(8083), reach(443, "/healthz", "https", "loans.example.test")) == ("000", "200", "000"), said)
    put("/root/loans/host.env", "OPEN='eighty'\n")
    code, said = host("setup")
    expect("a wrong value changes nothing", code != 0 and "eighty" in said and reach(8083) == "200", said)
    put("/root/loans/host.env", "ADMIN_FROM='203.0.113.0/24'\n")
    docker("exec", "-d", "host-try-visitor", "bash", "-c", f"sleep 60 | nc {address('server')} 22")
    time.sleep(1)
    code, said = host("setup")
    expect("it never shuts out the person who is connected", code != 0 and "leaves out" in said, said)
    put("/root/loans/host.env", "OPEN='<port>'\n")
    expect("a value not filled in is named", "fill in" in host("setup")[1])
    run("rm /root/loans/host.env; docker rm -f w8082 w8083 >/dev/null")
    host("setup")

    # another program, a certificate from outside, and a name that is wrong
    run("openssl req -x509 -newkey rsa:2048 -nodes -days 30 -subj /CN=docs.example.test -addext subjectAltName=DNS:docs.example.test -keyout /root/k.pem -out /root/c.pem 2>/dev/null")
    code, said = host("site docs.example.test 8081 /root/c.pem /root/k.pem")
    expect("another program gets an address with its own certificate", code == 0 and reach(443, "/", "https", "docs.example.test", "--cacert /dev/null") == "200" and reach(443, "/healthz", "https", "loans.example.test") == "200", said)
    expect("a certificate for another name is refused", "not for" in host("site other.example.test 8081 /root/c.pem /root/k.pem")[1])
    expect("a bare IP address is explained", "http://" in host("app 10.1.2.3")[1])
    code, said = host("status")
    expect("status tells what runs, until when the certificates last and what is open", all(w in said for w in ("app-loans: active https://loans.example.test", "certificate until", "caddy: active", "docker: active", "443")), said)

    run("mkdir -p /opt/ops && cat > /opt/ops/ops.sh <<'END_OF_OPS'\n" + (BASE / "ops.sh").read_text(encoding="utf-8") + "END_OF_OPS\n")
    code, said = run(f"bash /opt/ops/ops.sh agent {address('visitor')}")
    again = host("setup")[0]
    expect("the agent of the monitoring opens its own port, also after the next setup", (code, again, reach(9100)) == (0, 0, "200") and address("visitor") in run("grep 9100 /etc/host/firewall.nft")[1], said)

    docker("restart", "host-try-server")
    until = time.monotonic() + 90
    while time.monotonic() < until and reach(443, "/healthz", "https", "loans.example.test") != "200":
        time.sleep(2)
    expect("everything is back after a restart, the firewall first", (reach(443, "/healthz", "https", "loans.example.test"), reach(8081), reach(8420)) == ("200", "000", "000"), run("systemctl --failed --no-pager; systemctl status host-firewall --no-pager | head -20")[1])
    code, said = host("key")
    expect("a lost organiser link is replaced", re.search(r"https://loans\.example\.test/#key=\S{20}", said), said)
    code, said = host("off")
    expect("the firewall can be taken away", code == 0 and reach(8081) == "200", said)


def inside():
    """The same app inside a network, without a name."""
    where = address("server")
    code, said = host(f"app http://{where}")
    expect("inside a network it runs at the server's own address", code == 0 and f"http://{where}/#key=" in said and reach(80, "/healthz") == "200" and reach(443) == "000", said)


def stop():
    for name in ("server", "visitor"):
        docker("rm", "-f", "-v", f"host-try-{name}", quiet=True)
    docker("network", "rm", "host-try", quiet=True)
    docker("image", "rm", "host-try", quiet=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--image", action="append", help="a system to try, such as debian:13; all four without it")
    parser.add_argument("--keep", action="store_true", help="leave the servers of the last system running")
    args = parser.parse_args()
    if docker("ps", "-aq", "--filter", "name=host-try-").stdout.strip():
        sys.exit("servers of an earlier trial are still there: docker rm -f -v host-try-server host-try-visitor; docker network rm host-try")
    images = args.image or IMAGES
    for image in images:
        print(f"== {image}", flush=True)
        try:
            start(image)
            trial()
            stop()
            start(image)
            inside()
        finally:
            if not (args.keep and image == images[-1]):
                stop()
    print(f"{len(failed)} failed" if failed else "all passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
