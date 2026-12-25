# The base for operations

`ops.sh`, `ops-compose.yaml`, `ops-alerts.yml` and `ops-dashboard.json` are tested files that the check copies next to the first file it is given: monitoring with Prometheus, Alertmanager and Grafana, alerts by mail, chat and phone, backups with restic to two places, restores, and a weekly try of the newest backup.

They are for Linux servers the user runs, one or many, with or without containers; on Kubernetes, on a cloud's managed services, on Windows or where a monitoring is already in use, write what that place has instead and leave them out; for one small site or tool that keeps no data nobody could type in again, an outside check that mails when it is down and the provider's own snapshots do the job, and for a few machines that one or two people look after besides other work, when the request is not about monitoring, the mails of the product itself, such as Proxmox's, and one outside check.

This text says all that is needed to use them, so never open them, never write their parts again and never change them.

## What the design writes

`ops.env.example`, first in the check's list, with the design's own values, `<...>` for each one only the user has, and a comment of a few words; every value stands in single quotes, and a key left out is off:

| Key | Holds |
|---|---|
| `NAME`, `OPS_LANG` | the name of this server, and `ko` or `en` for the alerts |
| `MAIL_TO`, `MAIL_FROM`, `SMTP_HOST`, `SMTP_USER`, `SMTP_PASSWORD`, `GRAFANA_PASSWORD` | needed but for the user and password of a relay without them; `SMTP_HOST` is `host:587`, and `SMTP_TLS='false'` is for a relay inside |
| `PAGER_KEY`, `CHAT_WEBHOOK`, `HEARTBEAT_URL` | PagerDuty's key, which calls someone at night, and there the next one when nobody answers within 10 minutes; Slack or Mattermost; an address such as Healthchecks.io that raises the alarm when this server falls silent, asked every 4 to 5 minutes, so its period is 5 minutes and its grace 5 |
| `SERVERS`, `MONITOR_IP` | `'web1=10.0.0.11 test1=10.0.0.12:low'`, where nothing of a `:low` one calls at night; this server's address for them |
| `SITES` | a line for each address, and after it words its page has to show |
| `BACKUP_REPO`, `BACKUP_REPO_NEAR`, `BACKUP_PASSWORD` | restic's address outside the building, such as `s3:https://<host>/<bucket>` with `AWS_ACCESS_KEY_ID` and `AWS_SECRET_ACCESS_KEY`, or `sftp:`; a folder on another disk or NAS; its password, which also belongs in a password manager |
| `BACKUP_PATHS`, `DUMPS` | folders to keep, and `'postgres:<container>:<database>:<user> mariadb:<container>:<database>'` for databases in containers, or `mysql:` |
| `BACKUP_AT`, `KEEP_DAYS`, `KEEP_WEEKS`, `KEEP_MONTHS`, `BACKUP_KEEP` | `02:30`, 14, 8 and 12 unless set; `BACKUP_KEEP='no'` where the key may not delete |
| `IMAGE_PREFIX`, `AGENT_URL` | a registry and a download place inside, for a network without internet |

Beside it, only where the design needs them: `alerts/<topic>.yml` with its own Prometheus rules, labelled `severity: critical` or `warning` and `about`, the one thing it concerns, such as the queue or `'{{ $labels.sensor }}'`, and with a `summary` that ends with what to look at first: alerts of one name about the same thing arrive as one, and a critical one silences the warning about it; `targets/<topic>.yml`, a list of `{targets: ['host:port'], labels: {job: <name>, instance: <name>}}`, for a program that reports measurements itself; `before-backup.sh`, which writes any other export into `$DUMP_FOLDER`, such as of a database outside a container.

## What the document says

The commands, as `sudo bash ops.sh <command>` in the folder on the server: `setup`, again after each change; `agents <user>` for the other servers, over SSH with the keys of the person who calls it and a user there whose sudo asks for no password, both of which are steps of the build order before it; `test`, one alert every way; `status`; `backup`; `snapshots`; `restore <id or latest> <new folder>`; `restore-db <database> [id]`, into `<database>_restored` beside the live one, or into `<database>` itself when that is empty or gone; `verify`.

So after a loss the steps are: start the database alone, `restore-db`, start what uses it; and to go back as a whole: stop what uses it, move the live one away, by renaming it in PostgreSQL or by `backup` and then dropping it in MariaDB and MySQL, `restore-db` with the id, start again.

Setup installs Docker on Ubuntu, elsewhere it has to be there; `SITES` holds only what answers already, so the build order adds an address and runs `setup` again once it is up, else the first thing people get is a false alarm; every part listens on the server itself only, Grafana opens through `ssh -L 3000:127.0.0.1:3000 <server>`, and the other servers open port 9100 to `MONITOR_IP` alone.

It measures every 30 seconds, sites every minute, keeps 90 days up to 20 GB and may use 2 GB of memory; sites are seen from this server only, so an address open to the public also gets a check from outside, such as at UptimeRobot.

It wakes someone for a site down for 3 minutes or a server that answered before, never for one not connected yet, a container stopped or unhealthy, a disk under 5 %, a certificate with less than 3 days, a disk that turned read-only, a backup older than 26 hours, a part of the monitoring that is silent and alerts that cannot be delivered; it writes, by mail and chat, for a disk under 15 % or full within 8 hours, memory under 10 % or run out, a CPU busy for 30 minutes, a `:low` server down for 5 minutes, one not connected yet, a failed service, a wrong clock, a restart, a slow site, a certificate under 21 days and a backup nobody brought back for 9 days; every alert says what to look at first.

The check's `--copy ops.sh,ops-compose.yaml,ops-alerts.yml,ops-dashboard.json` puts them there; name them in the document and the answer as one set, in one line, with what was tried: installed on Ubuntu 24.04 in containers, alerts by mail and chat, and PostgreSQL and MariaDB backed up and brought back, but not these settings, a call or a store on the internet.
