# The base for one Linux server

`host.sh` is a tested file that the check copies with `--copy host.sh`: it makes a new Ubuntu or Debian server safe, gives what runs there a web address with HTTPS, and keeps an app made on `app_base.py` running as a service.

Use it wherever the user runs a server of their own, one or several, and never write a setup script, a firewall script, a systemd unit for such an app or a web server's configuration again; leave it out on Kubernetes, on a cloud's managed services, on Windows, on a hypervisor such as Proxmox, on Rocky or RHEL, and on a server whose firewall is already looked after another way.

This text says all that is needed to use it, so never open it and never change it.

## Its commands

As `sudo bash host.sh <command>`, in the folder on the server, each safe to run twice:

- `setup`: security updates that install themselves and restart at night only when one needs it, the clock, swap on a small server, SSH with keys and no passwords as soon as a key is there, a firewall that lets in SSH and what is named, and Docker when asked for; `app` and `site` run it by themselves the first time.
- `app <address>`: runs the one app on `app_base.py` of this folder as a service of a user of its own, with HTTPS, takes the data of the folder along the first time and prints the organiser's link; run again with newer files it copies the data, updates the app and goes back to the version before when the new one does not start.
- `key`: a new organiser's link for that app.
- `site <address> <port>`: the same HTTPS address for any other program that listens on this server, such as a container published as `127.0.0.1:3000:3000`.
- `status`: what runs, what is open, until when each certificate lasts and what waits for a restart.
- `off`: takes the firewall away.

An address is a name whose DNS record points to the server, and its certificate comes and renews by itself when ports 80 and 443 are open to the internet, also in the provider's security group; `http://<the server's IP address>` serves the app inside a network without a name and without encryption; `own` after the address makes a certificate of the server's own, which browsers warn of until they are told to trust it, and `<certificate> <key>` uses two files a company already has.

## Its settings

`host.env.example`, only when a value differs from what is there without it; it is copied to `host.env`, and every value stands in single quotes:

| Key | Holds |
|---|---|
| `OPEN` | ports open to all or to one network, `'25 443@10.0.0.0/8 51820/udp'`; 80 and 443 open by themselves with the first address, and a port that Docker publishes stays closed until it is here |
| `ADMIN_FROM`, `WEB_FROM` | the networks SSH and the web addresses may be reached from, all when empty |
| `DOCKER` | `'yes'` installs Docker with a limit on its logs |
| `TIMEZONE` | such as `'Asia/Seoul'`, else as the server has it |
| `REBOOT_AT` | `'04:30'`, or empty for no restart by itself |

It works together with `base-ops.md`, whose agent opens its own port here to the monitoring server alone, and a small app is backed up elsewhere with `BACKUP_PATHS='/var/lib/app-<name>/backups'`, since the app writes a whole copy there every day.

## What an app on `app_base.py` does by itself

So never open that file, which is long, to find out: the organiser downloads a copy of the data in the page, or goes back there to one of the last 14 days, makes another person an organiser too, switches a person off, which ends all their devices, replaces the invitation address, and lets a known person in on a new phone; `confirm=True` in the server file makes each new name wait for the organiser; the `.db` file of a copy is put in place on any computer with `python3 <app>_server.py --restore <file>`, so a server that is gone comes back by doing that in the folder at home and running `app` from it on a new one; closing times and daily messages go by the time zone of the app, Korea's with `lang="ko"`, whatever the server's is.

After a break-in or when an organiser leaves, `host.sh key` makes the old link useless, and each app sends its messages to the chat room the organiser connects in the page.

## What the document says

The way to the server is a step of its own: `scp -r <folder> <user>@<server>:` from the user's computer, `ssh <user>@<server>`, then the commands; before `setup`, `ssh-copy-id <user>@<server>`, or it says that passwords stay on.

What was tried: installed on Ubuntu 24.04 and 26.04 and Debian 12 and 13 in containers, with an update that fails, a restart and ports tried from a second computer, but not with a public certificate or on this server.
