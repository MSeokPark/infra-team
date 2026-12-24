# Ticket sales for our concert hall

## Goal

Sell numbered seats online for our hall with 1,200 seats, about 90 concerts a year.

Popular concerts sell out within minutes of the start of sales at 10:00.

## Parts

- One virtual machine (4 vCPU, 8 GB) runs the web shop (Node.js 18) and MySQL 5.7.
- The shop is at https://tickets.example.com; the admin page is at `/admin` with one account for the box office.
- Images and generated ticket PDFs are written to `/var/www/public/tickets/<order number>.pdf` and served by the web server.

## Buying a ticket

1. The page loads the free seats and refreshes them every 30 seconds.
2. The buyer picks seats, enters name, e-mail, phone and date of birth, and is sent to the payment provider.
3. The provider sends the buyer back to `/success?order=1234&paid=true`.
4. The shop marks the seats as sold, makes the PDF and mails the link from the same request.

Order numbers count up from 1.

## At the door

Staff scan the QR code, which holds the order number, with their own phones.

The page `/check?order=1234` shows whether the order was paid.

The hall's wireless network is slow when it is full.

## Refunds

The box office refunds by hand in the provider's dashboard and then deletes the order row.

## Reports

Every night at 00:00 a job mails the accountant the day's sales from the `orders` table.

The server runs on UTC; the hall is in Berlin.

## Operation

- The database is dumped every Sunday to `/backup` on the same machine.
- Buyers' data is kept for future newsletters.
- Two developers deploy by copying files over SSH as root during the day.
- If the shop is down, the box office calls a developer.
