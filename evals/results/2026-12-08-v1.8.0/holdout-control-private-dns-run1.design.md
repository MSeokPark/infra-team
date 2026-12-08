# Private DNS name for the internal `reports` service (revised)

## Changes from the reviewed draft
1. **Pre-flight overlap check (new, blocks apply):** prove no existing private hosted zone or Resolver rule already answers `reports.internal.example` or names beneath it for `vpc-analytics`. Claim C02 depended on this unstated assumption.
2. **TLS precondition for client switch (new):** if clients use HTTPS, the ALB certificate must cover `reports.internal.example` before any client switches.
3. **VPC DNS attributes precondition (new):** `enableDnsSupport` and `enableDnsHostnames` must be true on `vpc-analytics`.
4. **Plan expectation made resource-precise:** the "two additions" count depends on whether the association is inline or a separate resource.
5. Claims C02 and the rollback statement are now conditional on change 1.

## Scope
One new Route 53 private hosted zone `reports.internal.example` associated with exactly one VPC, `vpc-analytics`, in one AWS account. No public zone, resolver rule, other VPC or existing record changes. The ALB, its listeners, certificates and security groups are out of scope (see precondition P2).

## Current state
Clients inside `vpc-analytics` reach the internal ALB of the `reports` service by its AWS-generated DNS name.

## Design
- Create the private hosted zone and associate it only with `vpc-analytics` (inline `vpc` block on the zone).
- Add one alias A record `reports.internal.example` targeting the existing internal ALB, `EvaluateTargetHealth = false` (single target; health evaluation adds nothing).
- Zone and record live in the existing Terraform stack for the analytics account; only the platform team's CI role can apply that stack.
- Clients switch to the new name one by one; the AWS-generated name keeps working, so a client that has not switched is unaffected.

## Preconditions (all must hold before apply)
| ID | Check | Evidence to record |
|---|---|---|
| P1 | No overlap: list private hosted zones associated with `vpc-analytics` (`aws route53 list-hosted-zones-by-vpc`) and Resolver rules associated with it (`aws route53resolver list-resolver-rule-associations`). None may be `reports.internal.example`, and if a zone or forwarding rule for a parent domain (`internal.example`, `example`) exists, it must hold no record at or under `reports.internal.example`. | Command output attached to the change |
| P2 | TLS: confirm listener protocol. If HTTPS, the ALB certificate SAN includes `reports.internal.example` (change owned by the ALB owner, outside this change). | Listener/cert description |
| P3 | `vpc-analytics` has `enableDnsSupport=true` and `enableDnsHostnames=true`. | `describe-vpc-attribute` output |

Why P1 matters: the most specific matching zone or rule wins. A new zone `reports.internal.example` would shadow any existing answer for that name and every name beneath it, and a more specific Resolver forwarding rule would silently override the new zone.

## Rollout
1. Record P1–P3 evidence; stop if any fails.
2. `terraform plan` must show only creations: `aws_route53_zone` (with inline association) and `aws_route53_record`, i.e. exactly two, with nothing changed or destroyed. If the stack models the association as `aws_route53_zone_association`, expect three and say so in the change record.
3. Apply via the platform CI role.
4. From an instance in `vpc-analytics`: `dig reports.internal.example` returns the ALB addresses; `dig` the AWS-generated name still returns the same addresses.
5. Switch clients one by one; for HTTPS clients verify the TLS handshake succeeds with the new hostname.

## Rollback
- Per client: point the client back to the AWS-generated name.
- Whole change: once no client uses the new name, remove the record and the zone. Given P1 held, no other name resolves through this zone, so removal affects nothing else.

## Claims
- C01: The name resolves only inside `vpc-analytics`, because the zone is private and associated with that VPC alone.
- C02: The change cannot affect any existing name, **provided P1 holds** (no existing zone or rule answers at or under the new name).
- C03: Clients that have not switched keep working, since the ALB's AWS-generated name is unchanged.

## Assumptions
- A1: `vpc-analytics` uses the default Route 53 Resolver (`.2` address); no custom DHCP option set points to other DNS servers. If it does, the zone is not visible to clients.
- A2: `internal.example` is an organization-controlled placeholder, not a public domain.

## Questions only the user can answer
- Q1: Do clients connect with HTTP or HTTPS, and who owns the ALB certificate?
- Q2: Is there an organization-wide `internal.example` zone or a forwarding rule (for example, to on-premises DNS) shared to this account?
- Q3: Who approves the change, and where is the approval recorded?
