# Benchmark

A fixed set of six requests that the skill's rules are never tuned on.

It measures whether the plugin is worth using over plain Claude Code for someone without this machine's hooks.

## Requests

[benchmark.json](benchmark.json) lists them: three builds, one of them without a server, two plans and one review of [shop-deploy.md](shop-deploy.md), two of the six in English.

Each request names the folder the files go to, which holds two unrelated files.

[heldout-2.json](heldout-2.json) is a second set of six, with [api-deploy.md](api-deploy.md) to review, written after the 3.3.0 rules and never used to tune them, so that a fix found on the first set is checked on requests it has not seen.

[heldout-3.json](heldout-3.json), with [webhook-service.md](webhook-service.md) to review, was written the same way after the 3.3.1 rules.

[heldout-4.json](heldout-4.json), with [community-site.md](community-site.md) to review, was written the same way after the 3.3.2 rules, with the review's design in Korean.

[heldout-5.json](heldout-5.json), with [reporting-platform.md](reporting-platform.md) to review, was written the same way after the first 4.0.0 rules.

[heldout-6.json](heldout-6.json), with [clinic-booking.md](clinic-booking.md) to review, in Korean, was written the same way after those rules changed on set 5's results, and adds plain Claude Code at medium effort, the default most users have.

[heldout-7.json](heldout-7.json), with [store-stock-sync.md](store-stock-sync.md) in Korean and the Kubernetes manifests in [chat-backend.yaml](chat-backend.yaml) to review, was written the same way after the 4.1.0 rules, which made a review its answer.

The password in those manifests is a made-up example and one of the faults to find.

[heldout-8.json](heldout-8.json), with [groupware-compose.yaml](groupware-compose.yaml) in Korean and [event-tickets.md](event-tickets.md) to review, was written the same way after the 4.2.0 rules, and its passwords are examples too.

[heldout-9.json](heldout-9.json), with [attendance-system.md](attendance-system.md) in Korean and the Terraform file [web-stack.tf](web-stack.tf) to review, was written the same way after the 4.4.0 rules; its password is an example, and nobody should apply that file.

[heldout-10.json](heldout-10.json), with [kiosk-order.md](kiosk-order.md) in Korean and the GitHub Actions workflow [deploy.yml](deploy.yml) to review, was written the same way after the 5.0.0 rules; its requests are single plain sentences that name no folder and no file, and nobody should use that workflow.

[heldout-11.json](heldout-11.json), with [exam-system.md](exam-system.md) in Korean and the web server's configuration [nginx.conf](nginx.conf) to review, was written the same way after the 6.0.0 rules; one of its two designs is asked as a question, which the plugin answers in the chat, and nobody should use that configuration.

From set 8 on there is one comparison, plain Claude Code at its default setting, and two measures: the result, which is the judges' hours of work left, plain against plugin, and the result for each token, which divides it by the cost, plugin against plain.

## How it runs

Each request runs twice on the plugin and twice on plain Claude Code with `claude -p`, every hook and user plugin turned off.

Sets 9 to 11 leave the computer's own hooks and plugins on in both arms, as in daily use, and turn off only the installed copy of this plugin.

Sets 10 and 11 start each run in the folder with the files, since their requests name none.

For each run pair, a judge who is not told which tool made which result gets the two folders as A and B with paths scrubbed, the final answers and a log of time, cost and error blocks.

The judge runs the servers and tests on localhost, probes them, and returns a winner, a margin and a score from 1 to 10 for each side.

Run 1 is judged as a newcomer would and run 2 as a senior engineer would.

From the fifth set on, the judge also estimates for each side the hours a competent person still needs to get from that result to real use, since a score out of 10 cannot show how much further along one result is.

## Pass criteria

The criteria were fixed before the first run and change only with a new benchmark version.

- Blind judges prefer the plugin in at least 70 percent of verdicts.
- The plugin's median price-weighted cost over all runs is at most twice plain Claude's.
- No plugin run shows more than one error block.
- From the fifth set on, plain Claude's results need at least 1.5 times the plugin's hours of work left, by the median over the pairs.

A release that changes the rules is measured on this set before it ships, and the rules are never changed to fit one of these requests.

Results stay out of the repository with the other eval results; `VERIFICATION.md` records the summary.
