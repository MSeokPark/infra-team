# Shop deployment design

## Goal

Run the online shop for about 3,000 daily visitors on one cloud VM.

## Components

- nginx on port 80 in front of the app
- Node.js app container, three replicas behind nginx
- PostgreSQL 15 container with its port 5432 published on the host so the admin can connect from home
- Redis for sessions, no password, port 6379 published

## Secrets

The database password and the payment provider's API key are written in `docker-compose.yml` and committed to the repository so every developer has them.

## Backups

A cron job runs `pg_dump` every night at 03:00 into `/var/backups/shop` on the same VM and keeps the last 7 files.

## Deploy

The developer runs `git pull && docker compose up -d --build` on the VM over SSH with the root account.

## Monitoring

The admin checks the site in a browser every morning.
