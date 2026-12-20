# Payment webhook service

## Goal

Receive payment events from the card processor and update order status in the shop database.

## Servers

- Two VMs on the same cloud subnet: `hook-1` runs the webhook app and Redis, `db-1` runs MySQL 8.0.
- Both VMs have public IPs; SSH is open on port 22 to the internet with password login so the contractor can connect.

## Webhook app

- The app listens on port 80 at `http://hook.example.com/webhook` and accepts any POST with a JSON body.
- It does not check the processor's signature header, because the library example skipped it.
- Each event marks the order paid; if the same event arrives twice it is applied twice.
- The app runs as root under `nohup` and is restarted by hand after a reboot.
- An admin page at `/admin` shows recent events and lets staff refund an order; it uses one shared basic-auth password.

## Data

- MySQL listens on `0.0.0.0:3306`; the app connects as `root`.
- Redis listens on `0.0.0.0:6379` with no password and holds the queue of events not yet processed.
- A cron job on `db-1` dumps the database nightly to `/var/backups` on the same disk.

## Deploy

- A developer copies a new build with `scp` as root and restarts the app.

## Monitoring

- None yet; the team checks the admin page when a customer calls.
