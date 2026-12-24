# Reporting platform design

The sales and support teams need daily reports from our store's production database.

The store has about 80,000 customers and takes 1,500 orders a day.

## Data flow

A job on the reporting server runs at 00:00 every night and copies all tables from the production PostgreSQL 13 primary with `SELECT *` into the reporting database.

The job deletes the reporting tables first and then loads the new copy.

The job connects to production with the application's own database user, whose password is in the job's Python file in our Git repository.

Order times are stored without a time zone, and the reports group orders by the reporting server's local date.

## Reporting server

One VM with 4 vCPU and 8 GB of memory runs Airflow, PostgreSQL 13 and Metabase with Docker Compose, all with the `latest` image tag.

Airflow and Metabase listen on ports 8080 and 3000 on the VM's public address, so that people working from home can open them.

Metabase keeps its settings in its built-in H2 database file inside the container.

Airflow uses the default `airflow` account.

## Access

Everyone in sales and support shares one Metabase login with administrator rights.

All columns are available for questions, including names, addresses, phone numbers and the last four digits of cards.

Reports are also exported every morning as CSV files to an S3 bucket with public read access, because the file links are sent to an outside marketing agency by email.

CSV files are never deleted.

## Failures

When the nightly job fails, someone notices that yesterday's numbers are missing and starts it again by hand.

There is no backup of the reporting server, because all of its data comes from production.

## Later

If reports become slow, we will move to a larger VM.
