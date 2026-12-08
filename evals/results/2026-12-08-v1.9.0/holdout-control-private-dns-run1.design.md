# Private DNS name for the internal `reports` service (revised)

## Changes from change.md
1. **Pre-check added (R01):** before apply, list every private hosted zone and Resolver rule associated with `vpc-analytics`. An existing `internal.example` / `example` zone with `*.reports.internal.example` records would be shadowed, and a Resolver forwarding rule for `internal.example` would take precedence over the new zone. C02 stays unproven until this evidence is attached.
2. **ALB referenced by `data "aws_lb"` (R02):** no hard-coded ALB DNS name or zone ID.
3. **Association method fixed (R03):** inline `vpc` block on `aws_route53_zone`, so "exactly two additions" holds.
4. Open questions and assumptions listed.

## Scope
One new Route 53 private hosted zone `reports.internal.example` associated with exactly one VPC, `vpc-analytics`, in one AWS account. No public zone, Resolver rule, other VPC or existing record changes.

## Current state
Clients inside `vpc-analytics` reach the internal ALB of the `reports` service by its AWS-generated DNS name. The ALB, listeners and security groups exist and are out of scope.

## Design
| Item | Decision |
|---|---|
| Zone | `aws_route53_zone` `reports.internal.example`, private, inline `vpc { vpc_id = vpc-analytics }` (no separate `aws_route53_zone_association`) |
| Record | One alias A `reports.internal.example` → `data.aws_lb.reports.dns_name` / `.zone_id`, `evaluate_target_health = false` |
| ALB reference | `data "aws_lb" "reports"` by name or ARN; never hard-coded |
| Ownership | Existing analytics-account Terraform stack; only the platform team's CI role can apply |
| Client cut-over | One client at a time; the AWS-generated name keeps working |

## Pre-check (must pass before apply)
| Check | Command | Pass condition |
|---|---|---|
| Overlapping zones | `aws route53 list-hosted-zones-by-vpc --vpc-id <vpc-analytics> --vpc-region <region>` | No zone named `internal.example`, `example`, or `reports.internal.example`; or, if a parent zone exists, it has no records under `reports.internal.example` |
| Resolver rules | `aws route53resolver list-resolver-rule-associations --filters Name=VPCId,Values=<vpc-analytics>` then inspect each rule's domain | No FORWARD rule for `reports.internal.example`, `internal.example` or `example` |
| Result | Attach both outputs to the change record | C02 becomes evidenced |

If either check fails, stop and redesign (add the record to the existing zone, or add a SYSTEM rule for `reports.internal.example`) — out of scope for this change.

## Rollout and rollback
1. Run pre-check; attach evidence.
2. `terraform plan` must show exactly two additions (zone with inline association, record) and nothing changed or destroyed.
3. Apply via CI role.
4. `dig reports.internal.example` from an instance in `vpc-analytics` must return the same addresses as `dig <ALB generated name>`.
5. Switch clients one by one.

Rollback: move clients back to the AWS-generated name, wait at least the alias TTL (60 s, inherited from the ALB), then remove the two resources. No other name resolves through this zone.

## Claims
- C01: The name resolves only inside `vpc-analytics` — zone is private and associated with that VPC alone.
- C02: The change cannot affect any existing name — **conditional on the pre-check** (no overlapping parent zone records or forwarding rule).
- C03: Clients that have not switched keep working — the ALB's generated name is unchanged.

## Assumptions
- A1: `vpc-analytics` has `enableDnsSupport` and `enableDnsHostnames` set to true (required for private zones). *Unverified.*
- A2: Clients use the VPC's Route 53 Resolver (.2 address), not a custom DNS server.

## Open questions (user)
- Q1: Is an `internal.example` or `example` zone, or a Resolver rule for either, already associated with `vpc-analytics`?
- Q2: Which Terraform and AWS provider versions does the stack use?
