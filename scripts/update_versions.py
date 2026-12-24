#!/usr/bin/env python3
"""Write skills/infra-team/references/versions.md: the supported versions of common infrastructure software.

python3 scripts/update_versions.py          # fetch the public lists and write the table
python3 scripts/update_versions.py --check  # exit 1 when the table is older than MOST_DAYS, before a release

The dates come from endoflife.date (MIT licence) and the releases of projects it does not list from GitHub.
Only this script uses the network, and only when a maintainer runs it; the plugin reads the file.
"""

import argparse
import json
import re
import sys
import urllib.request
from datetime import date
from pathlib import Path

TABLE = Path(__file__).resolve().parents[1] / "skills" / "infra-team" / "references" / "versions.md"
MOST_DAYS = 60
EOL = "https://endoflife.date/api/v1/products/full/"
GITHUB = "https://api.github.com/repos/{0}/releases/latest"
GROUPS = {
    "Systems": "ubuntu debian rhel rocky-linux almalinux windows-server proxmox-ve",
    "Languages": "nodejs python eclipse-temurin go dotnet php spring-boot django",
    "Data": "postgresql mysql mariadb mongodb redis valkey elasticsearch opensearch mssqlserver clickhouse influxdb",
    "Queues": "apache-kafka rabbitmq",
    "Containers": "kubernetes docker-engine containerd argo-cd cilium calico istio cert-manager harbor",
    "Web": "nginx traefik haproxy apache-http-server tomcat",
    "Operations": "terraform opentofu ansible-core prometheus grafana zabbix gitlab jenkins keycloak nextcloud ceph telegraf",
}
NAMES = {"apache-http-server": "Apache httpd", "eclipse-temurin": "Java", "mssqlserver": "SQL Server", "rhel": "RHEL", "windows-server": "Windows Server",
         "dotnet": ".NET", "terraform": "Terraform", "mongodb": "MongoDB", "apache-kafka": "Kafka", "tomcat": "Tomcat", "rocky-linux": "Rocky"}
RELEASES = {
    "Containers": {"k3s": "k3s-io/k3s", "Helm": "helm/helm"},
    "Web": {"Caddy": "caddyserver/caddy"},
    "Operations": {"Alertmanager": "prometheus/alertmanager", "node_exporter": "prometheus/node_exporter",
                   "blackbox_exporter": "prometheus/blackbox_exporter", "postgres_exporter": "prometheus-community/postgres_exporter",
                   "mysqld_exporter": "prometheus/mysqld_exporter", "cAdvisor": "google/cadvisor", "Loki": "grafana/loki",
                   "Grafana Alloy": "grafana/alloy", "Vault": "hashicorp/vault", "restic": "restic/restic"},
    "Data": {"TimescaleDB": "timescale/timescaledb"},
}


def fetch(url):
    request = urllib.request.Request(url, headers={"User-Agent": "versions-table", "Accept": "application/json"})
    with urllib.request.urlopen(request, timeout=60) as answer:
        return json.load(answer)


def version(release):
    latest = (release.get("latest") or {}).get("name") or ""
    return re.split(r"[+ ]", latest)[0] if re.match(re.escape(release["name"]) + r"\b", latest) else release["name"]


def line(product, today):
    """`PostgreSQL 19.0 to 2031, 18.7 to 2030, not 14`: the long-term releases where there are any."""
    releases = [r for r in product["releases"] if r["releaseDate"] and r["releaseDate"] <= today]
    good = [r for r in releases if r["isMaintained"] and not r["isEol"]]
    lasting = [r for r in good if r["isLts"]]
    kept = (lasting or good)[:2]
    ended = next((r for r in releases if r["isEol"] and r["eolFrom"] and (not lasting or r["isLts"])), None)
    said = ", ".join(version(r) + (f" to {r['eolFrom'][:4]}" if r["eolFrom"] else "") for r in kept)
    return NAMES.get(product["name"], product["label"]) + " " + said + (f", not {ended['name']}" if ended else "")


def table(products, latest, today):
    out = ["# Supported versions", "",
           f"Checked on {today} against endoflife.date and the projects' own releases: the newest patches, the year support ends, and after \"not\" the newest line that is no longer supported, like every older one.", "",
           "Use these without a web search and pin them in full; for a product that is not here, or when this is more than six months old, name the version as one to confirm.", ""]
    for group, names in GROUPS.items():
        lines = [line(products[name], today) for name in names.split()]
        lines += [f"{name} {latest[repo]}" for name, repo in RELEASES.get(group, {}).items()]
        out += [f"- **{group}**: " + "; ".join(lines) + "."]
    return "\n".join(out) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--check", action="store_true", help="only say whether the table is recent enough for a release")
    if parser.parse_args().check:
        checked = date.fromisoformat(re.search(r"Checked on (\S+)", TABLE.read_text(encoding="utf-8")).group(1))
        age = (date.today() - checked).days
        print(f"The versions were checked {age} days ago.")
        sys.exit(age > MOST_DAYS)
    products = {product["name"]: product for product in fetch(EOL)["result"]}
    repos = [repo for group in RELEASES.values() for repo in group.values()]
    latest = {repo: re.search(r"\d[\d.]*", fetch(GITHUB.format(repo))["tag_name"]).group() for repo in repos}
    TABLE.write_text(table(products, latest, date.today().isoformat()), encoding="utf-8")
    print(f"{TABLE.name}: {len(TABLE.read_text(encoding='utf-8'))} characters")


if __name__ == "__main__":
    main()
