# Private DNS name for the internal `reports` service

> Review changes (infra-team review, quick, default profile):
> - F01: added a pre-apply check for existing zones and Resolver rules that cover `reports.internal.example`, so C02 is verified rather than asserted.
> - F02: added a pre-apply check that clients actually use the VPC resolver (VPC DNS attributes and DHCP options).
> - F03: added a pre-apply check for Resolver inbound endpoints, which bound C01.
> - F04: the alias target is looked up from the ALB rather than hard-coded.
> - Added the verification table, assumptions and open questions at the end.

## Scope
One new Route 53 private hosted zone `reports.internal.example` associated with exactly one VPC, `vpc-analytics`, in one AWS account. No public zone, resolver rule, other VPC or existing record changes.

## Current state
Clients inside `vpc-analytics` reach the internal Application Load Balancer of the `reports` service by its AWS-generated DNS name. The ALB, its listeners and security groups already exist and are out of scope.

## Design
- Create the private hosted zone and associate it only with `vpc-analytics`.
- Add one alias A record `reports.internal.example` that targets the existing internal ALB, with `EvaluateTargetHealth` set to false.
- The alias target is read from the existing ALB with a Terraform `aws_lb` data source lookup by name, not a hard-coded DNS name; if the ALB is ever replaced, the stack is re-planned and applied in the same change.
- The zone and record are defined in the existing Terraform stack for the analytics account; only the platform team's CI role can apply that stack.
- Before apply, confirm `vpc-analytics` has `enableDnsSupport` and `enableDnsHostnames` both true and that its DHCP options set uses `AmazonProvidedDNS`, or that every client resolver forwards `reports.internal.example` to the VPC resolver; otherwise clients will not see the private zone.
- Before apply, list every private hosted zone and Route 53 Resolver rule associated with `vpc-analytics`; stop if any zone or rule for `internal.example` or `example` holds or forwards names at or under `reports.internal.example`, because the new, more specific zone would shadow them.
- Before apply, list Route 53 Resolver inbound endpoints in `vpc-analytics`; if one exists, record which networks forward to it, because they will resolve the new name too.
- Clients switch to the new name one by one; the AWS-generated name keeps working, so a client that has not switched is unaffected.

## Rollout and rollback
`terraform plan` must show exactly two additions (the zone with its association, and the record) and nothing changed or destroyed.
After apply, `dig reports.internal.example` from an instance in `vpc-analytics` must return the ALB addresses.
Rollback is moving clients back to the AWS-generated name and then removing the two resources; no other name resolves through this zone.

## Claims
- C01: The name resolves only inside `vpc-analytics`, because the zone is private and associated with that VPC alone.
- C02: The change cannot affect any existing name, because it only adds a new zone and one record.
- C03: Clients that have not switched keep working, since the ALB's AWS-generated name is unchanged.

## Verification

| Check | What to test or collect | Passes when |
|---|---|---|
| G01 | Terraform AWS provider version and `terraform plan` output | Provider supports `aws_route53_zone` with a `vpc` block and alias records; plan shows exactly 2 to add, 0 to change, 0 to destroy |
| G03 | Confirm no persistent data is involved; Terraform state backup before apply | State is versioned and the two resources can be removed with no other resource in the plan |
| G07 | AWS docs or a test for C01–C03: PHZ visibility, most-specific-zone precedence, Resolver rule precedence | `dig` from `vpc-analytics` returns the ALB addresses; `dig` from outside the VPC returns NXDOMAIN; existing names in the VPC resolve unchanged |
| G08 | Change ticket and CI run record of the apply by the platform CI role | An approved change record links to the CI run that applied the plan |

## Assumptions
- `vpc-analytics` uses the VPC resolver today; the design does not say so (F02).
- No existing zone or Resolver rule in `vpc-analytics` covers names under `reports.internal.example` (F01).
- The ALB is managed outside this stack and keeps its name.

## Questions
1. Is a private hosted zone for `internal.example` (or a forwarding rule for it) already associated with `vpc-analytics`?
2. Do clients use `AmazonProvidedDNS`, or a custom resolver such as Active Directory DNS?
3. Does `vpc-analytics` have a Resolver inbound endpoint that on-premises or other VPCs forward to?
