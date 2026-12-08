# Private DNS name for the internal `reports` service (revised)

> Revision of `change.md` after a platform / network / security / reliability review.
> Review verdict on the original: **CONDITIONAL**. This revision adds the missing preconditions, gates, and controls.

## Scope
One new Route 53 private hosted zone `reports.internal.example`, associated with exactly one VPC (`vpc-analytics`) in one AWS account. There is no public zone, no Resolver rule, no other VPC, and no change to existing records.

**Dependency (in a separate change, owned by the `reports` ALB owner, which must merge first):** the ALB's HTTPS listener gets a certificate whose SAN covers `reports.internal.example`. It comes from the private CA (ACM PCA) that clients already trust, or that CA's trust is rolled out to clients. Any host-header listener rule also accepts `reports.internal.example`. This change does not edit the ALB, but no client may switch until that dependency is live.

## Current state
Clients inside `vpc-analytics` reach the `reports` service's internal ALB through its AWS-generated DNS name. The ALB, its listeners, and its security groups already exist. The ALB security groups, not DNS privacy, are what controls who can reach the service.

## Preconditions (checked and recorded in the change ticket before `terraform plan`)
1. **No shadowing (backs up C02).**
   - List every private hosted zone associated with `vpc-analytics`.
   - List every Route 53 Resolver rule associated with `vpc-analytics` for `example`, `internal.example`, `reports.internal.example`, and any subdomain of them.
   - Confirm nothing answers today at or under `reports.internal.example`. That includes a wildcard `*.internal.example`. Record `dig` output for a sample of existing `internal.example` names.
   - Confirm no Resolver forwarding rule exists for exactly `reports.internal.example`. A forwarding rule for the same name takes precedence over the private zone.
2. **VPC DNS works.** `vpc-analytics` has `enableDnsSupport = true` and `enableDnsHostnames = true`, and its DHCP options use `AmazonProvidedDNS`. A Terraform `precondition` on the VPC data source enforces this.
3. **No outside resolution path (backs up C01).** No Route 53 Resolver inbound endpoint exists in `vpc-analytics`, and no other network forwards queries into one. If one does exist, C01's wording changes to include those resolvers.
4. **TLS dependency is live.** From an instance in `vpc-analytics`, run `curl -v --resolve reports.internal.example:443:<ALB IP> https://reports.internal.example/<health>`. It returns 200 with certificate verification on.

## Design
- Define the zone as an `aws_route53_zone` with an **inline `vpc { vpc_id = vpc-analytics }` block**. Do not use `aws_route53_zone_association` for this zone. Mixing the two causes endless drift, and the inline block makes Terraform undo any association added outside it.
- Add one alias A record at the zone apex, `reports.internal.example`. It targets the ALB, found with `data "aws_lb"` by name or tag, not a hardcoded DNS name and zone ID. Set `EvaluateTargetHealth = false`. There is only one target, so nothing would take over if it were marked unhealthy.
  - If the ALB is dual-stack, also add an alias AAAA record. The plan count below then becomes three.
- Put `lifecycle { prevent_destroy = true }` on the zone and the record. This blocks an accidental `terraform destroy` or replacement. Rollback still works, because it deletes the resource blocks themselves (see below).
- The zone and record live in the analytics account's existing Terraform stack. Only the platform team's CI role applies that stack.
- **Zone guardrail:** an SCP or permission boundary denies the following on this zone's ARN to every principal except the platform CI role:
  - `route53:AssociateVPCWithHostedZone`
  - `route53:CreateVPCAssociationAuthorization`
  - `route53:ChangeResourceRecordSets`
  - `route53:DeleteHostedZone`
- **ALB ownership:** the `reports` ALB owner must tell the platform team before replacing the ALB, and the platform team re-applies this stack afterwards. Drift detection (below) catches a missed re-apply.
- Clients switch to the new name one at a time. The AWS-generated name keeps working, so clients that have not switched are unaffected. Clients that cache DNS forever, such as a JVM with `networkaddress.cache.ttl=-1`, must set a finite TTL or restart when they switch.

## Observability
- Turn on Route 53 Resolver query logging for `vpc-analytics`, covering at least queries for `reports.internal.example`.
- Run a synthetic HTTPS check against `https://reports.internal.example/<health>` from inside `vpc-analytics`, with an alarm.
- Send an EventBridge alert on any of the Route 53 API calls listed under the zone guardrail when the caller is not the CI role. Route 53 CloudTrail events land in `us-east-1`.
- Run `terraform plan` on a schedule for drift detection. Any diff alerts the platform team.

## Rollout
1. Complete Preconditions 1–4 and attach the evidence to the change ticket.
2. `terraform plan` shows exactly **two additions**: the zone with its inline association, and the A record. It shows three if an AAAA record is included. Nothing is changed or destroyed.
3. Apply through CI.
4. Verify:
   - From an instance in `vpc-analytics`, `dig reports.internal.example` returns the ALB addresses.
   - `curl -fv https://reports.internal.example/<health>` returns 200 with certificate verification on.
   - The `dig` results for the sample of existing `internal.example` names match the records from Precondition 1.
   - From an instance outside `vpc-analytics`, the name returns NXDOMAIN or does not resolve.
   - A follow-up `terraform plan` shows no changes.
5. Turn on the synthetic check and alarm. Clients may then start switching.

## Rollback
1. Move clients back to the AWS-generated name.
2. **Gate:** Resolver query logs show zero queries for `reports.internal.example` for an agreed period (e.g. 7 days). The synthetic check counts as a known querier: exclude its queries from the count, and turn it off when the period ends.
3. Revert the change through CI by removing the resource blocks. Removing the blocks also removes `prevent_destroy`, so the destroy goes ahead. The plan must show exactly two destroys (three with AAAA) and nothing else. No other name resolves through this zone.

## Claims
- **C01:** The name resolves only through the Route 53 Resolver of `vpc-analytics`. The zone is private and associated with that VPC alone, and Precondition 3 rules out other resolution paths. The inline association, the zone guardrail, and alerting keep it that way. Resolving the name does not grant access: the ALB security groups control who can reach the service.
- **C02:** The change does not affect any existing name. It adds one zone and one record (two with AAAA), and Precondition 1 shows no existing zone or Resolver rule serves any name at or under `reports.internal.example` in `vpc-analytics`.
- **C03:** Clients that have not switched keep working, because the ALB's AWS-generated name is unchanged.
- **C04 (new):** A client that switches gets a working, certificate-verified HTTPS connection. The TLS and host-routing dependency must be live and pass Precondition 4 and the Rollout `curl` check before any client switches.
