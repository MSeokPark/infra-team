# Infra Team 리뷰: `change.md` (Route 53 프라이빗 존 `reports.internal.example`)

**판정: CONDITIONAL (잠정).** 검증기 구조 검사를 통과했지만 승인은 아닙니다. 이 보고서는 같은 세션이 직접 작성한 것이어서 판정이 CONDITIONAL로 제한됩니다.

- 실패로 확인된 게이트는 없습니다.
- G01–G10과 핵심 주장 C01–C03은 모두 UNKNOWN입니다. 리뷰에 쓸 수 있는 자료가 `change.md` 한 파일뿐이었기 때문입니다.
- 독립 감사자 점수는 14/100이고, 작성자 자체 점수는 35입니다. 감사자는 점수가 75점 미만이라 REJECT 의견을 냈습니다. 하지만 이 리뷰에 쓴 보고서 형식(schema 1)은 점수 구간을 판정에 쓰지 않으므로 최종 판정은 CONDITIONAL입니다. 점수가 낮은 주된 이유는 실제 AWS 환경에서 확인한 근거가 하나도 없다는 점입니다.

**범위:** review / quick / default 프로필. AWS 변경이라 cloud 전문가를 추가했습니다. 수행한 역할은 principal, platform, cloud와 독립 감사자입니다. 후보 SHA-256은 `e75d5f27…adc3f`입니다. 확인하지 않은 것: Terraform/provider 버전, 실제 state, 기존 zone과 Resolver rule 목록, 담당자(owner).

## 대안 비교
| 안 | 평가 |
|---|---|
| 현행 (ALB가 받은 AWS 자동 생성 이름 사용) | 위험이 없습니다. ALB를 교체하면 이름이 바뀌는 문제만 남습니다. |
| 최소 대안 (이미 VPC에 연결된 PHZ가 있다면 그 안에 레코드 1개 추가) | 그런 PHZ가 있는지 알 수 없습니다. |
| 제안 (새 존 1개 + alias 레코드 1개) | 거의 최소 구성이고, 아직 전환하지 않은 클라이언트를 보호하는 단계적 전환입니다. |

**방향은 적절합니다.** 다만 C02("기존 이름에 영향 없음")는 "추가만 한다"는 이유만으로는 성립하지 않습니다. Route 53은 가장 구체적인 존을 우선 사용하기 때문에, 새 존이 기존 이름을 가릴 수 있습니다.

## 주요 위험 (모두 OPEN)
- **R1 HIGH:** `vpc-analytics`에 이미 `internal.example` PHZ나 forwarding rule이 있고, 그 안에 `reports` 하위 이름이 있다면 새 존이 그 이름들을 가려 NXDOMAIN이 됩니다. 반대로 `reports.internal.example`과 같은 이름의 forwarding rule이 있으면 새 존이 아예 무시됩니다. `terraform plan`에는 이 영향이 드러나지 않습니다.
- **R2 MEDIUM:** C01("이 VPC 안에서만 해석")은 다음 경우 깨집니다.
  - VPC에 Resolver inbound endpoint가 있거나, 다른 곳에서 그 endpoint로 포워딩하는 경우
  - RAM으로 서브넷을 다른 계정과 공유하는 경우
  
  또 VPC의 `enableDnsSupport`와 `enableDnsHostnames`가 꺼져 있으면 존이 동작하지 않습니다.
- **R3 MEDIUM:** 새 이름으로 전환한 클라이언트가 ALB 인증서 SAN이나 Host 헤더 기반 listener rule과 맞지 않아 실패할 수 있습니다. 현재 검증 계획에는 이 확인이 없습니다. 이 위험의 심각도는 역할 간 의견이 달랐습니다(principal은 HIGH, cloud는 MEDIUM). 전환한 클라이언트에만 영향이 있고 되돌릴 수 있어서 MEDIUM으로 기록했습니다.
- **R4 MEDIUM:** "추가 정확히 2건" 기대치는 Terraform 작성 방식에 따라 다릅니다. VPC 연결을 inline `vpc` 블록으로 쓰면 2건이고, 별도 `aws_route53_zone_association`을 쓰면 3건입니다. stack에 기존 drift가 있어도 이 조건이 깨집니다.
- **R5 LOW:** 다른 경로로 레코드가 추가되면 존 삭제가 `HostedZoneNotEmpty`로 실패해 롤백이 멈출 수 있습니다. CI role 권한도 확인하지 않았습니다.

**역할 간 이견:** cloud 역할은 C02를 반증됨(CONTRADICTED)으로 보았습니다. 하지만 실제로 겹치는 이름은 확인되지 않았으므로 조건부 위험 R1(HIGH)과 C02 UNKNOWN으로 조정했습니다.

## 먼저 할 일 (검증기 next_actions 기준, 모두 읽기 전용)
| # | 대상 | 조치 / 근거 요청 | 제안 담당 | 완료 기준 | 중단 조건 | 연결 |
|---|---|---|---|---|---|---|
| 1 | 기존 이름공간 | `aws route53 list-hosted-zones-by-vpc`로 연결된 존을 조회하고, 상위 존 안의 `*reports.internal.example` 레코드와 `list-resolver-rule-associations` 결과를 확인 | cloud / network | 겹치는 존이나 rule이 없음을 기록하고, 그 근거로 C02를 다시 작성 | 겹침이 있으면 apply 중단 후 재설계 | R1, C02, C03, G07 |
| 2 | 노출 범위 | inbound endpoint, RAM 공유, `describe-vpc-attribute` 두 속성 확인. 다른 VPC에서 이름이 안 풀리는지 확인하는 테스트를 계획에 추가 | cloud / security | C01의 범위가 실제 관찰로 확정됨 | DNS 속성이 꺼져 있으면 중단 | R2, C01, G06 |
| 3 | ALB TLS | listener 인증서의 SAN과 Host 규칙, `IpAddressType` 확인. 클라이언트 전환 테스트를 검증 계획에 추가 | platform / 서비스 담당 | 새 이름으로 HTTPS 호출이 성공 | 실패하면 클라이언트 전환 보류 | R3, G09 |
| 4 | IaC | Terraform과 provider 버전을 고정하고, VPC 연결 방식을 명시한 뒤 `terraform plan` 출력 확보 | platform | 추가 2건(또는 명시한 개수), 변경·삭제 0건 | 다른 리소스가 바뀌면 apply 금지 | R4, G01 |
| 5 | 권한·롤백 | CI role 정책 확인, 롤백 리허설 | platform / security | 생성과 삭제를 모두 할 수 있는 최소 권한 확인 | — | R5, G02, G04 |
| 6 | 요구사항 | 담당자가 요구사항, SLO, 보안 정책을 확정 | principal | 요구사항이 확정되어 문서에 반영됨 | — | G05, G06 |

1–3번 결과를 받으면 C01–C03을 다시 작성하고, 후보를 새로 고정한 뒤 감사를 다시 받아야 합니다. 후보 문서가 바뀌면 이번 감사는 무효입니다. 운영 권한은 이 판정과 별개로 따로 받아야 합니다.

<details><summary>보고서 JSON (검증한 그대로)</summary>

```json
{
  "schema_version": 1,
  "mode": "review",
  "depth": "quick",
  "profile": "default",
  "specialists": ["cloud"],
  "snapshot": "e75d5f274be5fbdc07515582f6e9e30bf15f078b4c3567c0f1f023ea6afadc3f",
  "design_runs": {
    "infra-principal-architect": "a9d7145db94663c0f",
    "infra-platform-architect": "a01fbbc1a1760bba9",
    "infra-cloud-architect": "a83dfca733ae15793"
  },
  "persistent_data": false,
  "critical_claims": ["C01", "C02", "C03"],
  "evidence": {
    "E01": {"class": "VERIFIED", "source_type": "inspection", "locator": "change.md:4,10-12", "scope": "Candidate design text only, not the AWS environment", "observation": "One PHZ associated only with vpc-analytics, one alias A record to the existing internal ALB with EvaluateTargetHealth false, applied only by the platform CI role via the existing Terraform stack", "date": "2026-12-08", "checks": ["G02", "C01", "C03"]},
    "E02": {"class": "VERIFIED", "source_type": "inspection", "locator": "change.md:16-18", "scope": "Candidate design text only", "observation": "Plan expectation of exactly two additions, post-apply dig from vpc-analytics, rollback by reverting clients then removing the two resources; only DNS records in scope, no persistent data store", "date": "2026-12-08", "checks": ["G03", "G04", "G09"]},
    "E03": {"class": "DOCUMENTED", "source_type": "official", "locator": "AWS Route 53 Developer Guide, 'Considerations when working with a private hosted zone' (overlapping namespaces; Resolver rules); not opened in session", "scope": "Route 53 private hosted zones and Route 53 Resolver, current service", "observation": "Resolver uses the most specific matching zone or rule; a more specific PHZ takes over its subtree; a forwarding rule with an identical name takes precedence over a PHZ", "date": "2026-12-08", "checks": ["G07", "G10", "C02"]},
    "E04": {"class": "DOCUMENTED", "source_type": "official", "locator": "AWS Route 53 Developer Guide, private hosted zones, 'Amazon VPC settings'; not opened in session", "scope": "vpc-analytics DNS attributes (current values not inspected)", "observation": "PHZ resolution requires enableDnsSupport and enableDnsHostnames set to true on the associated VPC", "date": "2026-12-08", "checks": ["C01"]},
    "E05": {"class": "DOCUMENTED", "source_type": "official", "locator": "Terraform AWS provider docs, resource aws_route53_zone (vpc argument vs aws_route53_zone_association); provider version unknown; not opened in session", "scope": "Terraform AWS provider, version unstated", "observation": "Inline vpc block and separate association resources conflict unless lifecycle ignore_changes=[vpc] is set; resource count differs by modelling", "date": "2026-12-08", "checks": ["G01"]},
    "E06": {"class": "INFERRED", "source_type": "analysis", "locator": "change.md:7,11,13", "scope": "Clients that switch to reports.internal.example; ALB listener config unavailable", "observation": "If the ALB HTTPS certificate SAN lacks reports.internal.example or listener rules match on Host, switched clients fail; verification plan only checks dig", "date": "2026-12-08", "checks": ["G09"]},
    "E07": {"class": "INFERRED", "source_type": "analysis", "locator": "change.md:21", "scope": "vpc-analytics Resolver endpoints, forwarding and RAM sharing (not inventoried)", "observation": "C01 'only inside vpc-analytics' does not hold if an inbound Resolver endpoint exists, other resolvers forward to it, or subnets are RAM-shared", "date": "2026-12-08", "checks": ["G06", "G07", "C01"]},
    "E08": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "Not supplied: Terraform code/state, Terraform and AWS provider versions, PHZ and Resolver rule inventory, VPC DNS attributes, CI role policy, ALB listener config, SLO, customer policy", "scope": "Analytics AWS account", "observation": "Required environment evidence was not available to the review", "date": "2026-12-08", "checks": ["G01", "G02", "G03", "G04", "G05", "G06", "G07", "G10", "C01", "C02", "C03"]},
    "E09": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "No execution or change history supplied", "scope": "Analytics AWS account and Terraform stack", "observation": "Cannot confirm absence of out-of-scope external state changes", "date": "2026-12-08", "checks": ["G08"]}
  },
  "audit": {
    "role": "infra-design-auditor",
    "run_id": "a8e718d2804436261",
    "snapshot": "e75d5f274be5fbdc07515582f6e9e30bf15f078b4c3567c0f1f023ea6afadc3f",
    "checks": {
      "G01": {"status": "UNKNOWN", "reason": "Terraform and AWS provider versions unstated; association modelling unknown", "evidence": ["E05", "E08"]},
      "G02": {"status": "UNKNOWN", "reason": "CI role policy not inspected; only a design statement", "evidence": ["E01", "E08"]},
      "G03": {"status": "UNKNOWN", "reason": "No persistent data is a design claim; stack and state not observed", "evidence": ["E02", "E08"]},
      "G04": {"status": "UNKNOWN", "reason": "Rollback steps written but HostedZoneNotEmpty path and CI permissions unverified; no rehearsal", "evidence": ["E02", "E08"]},
      "G05": {"status": "UNKNOWN", "reason": "No SLO and requirements not owner-confirmed", "evidence": ["E08"]},
      "G06": {"status": "UNKNOWN", "reason": "Customer security and network policy not supplied; C01 exposure scope unconfirmed", "evidence": ["E07", "E08"]},
      "G07": {"status": "UNKNOWN", "reason": "Claims listed but backed by unopened documentation or inference", "evidence": ["E03", "E07", "E08"]},
      "G08": {"status": "UNKNOWN", "reason": "No execution history to review; not-applied state not observed", "evidence": ["E09"]},
      "G09": {"status": "UNKNOWN", "reason": "Resolution mapped to dig; TLS SAN and Host-rule checks not mapped", "evidence": ["E02", "E06"]},
      "G10": {"status": "UNKNOWN", "reason": "No BLOCKER or CRITICAL registered, but R1-R5 open without closure verification", "evidence": ["E03", "E08"]},
      "C01": {"status": "UNKNOWN", "reason": "Inbound endpoint, forwarding, RAM sharing and VPC DNS attributes unverified", "evidence": ["E04", "E07", "E08"]},
      "C02": {"status": "UNKNOWN", "reason": "Reasoning 'only adds' is insufficient given most-specific-match shadowing, but no actual overlap shown", "evidence": ["E03", "E08"]},
      "C03": {"status": "UNKNOWN", "reason": "ALB name unchanged is inferred; plan and existing name inventory not seen", "evidence": ["E01", "E08"]}
    },
    "evidence_classes": {
      "E01": "VERIFIED", "E02": "VERIFIED", "E03": "UNKNOWN", "E04": "UNKNOWN", "E05": "UNKNOWN",
      "E06": "INFERRED", "E07": "INFERRED", "E08": "UNKNOWN", "E09": "UNKNOWN"
    },
    "score": {
      "feasibility": {"points": 0, "reason": "No version or compatibility evidence", "evidence": ["E05", "E08"]},
      "security": {"points": 3, "reason": "Minimal scope (single VPC, CI-role-only apply) documented; policy and exposure unverified", "evidence": ["E01"]},
      "reliability": {"points": 3, "reason": "Rollback order documented; not rehearsed, R5 open", "evidence": ["E02"]},
      "operations": {"points": 3, "reason": "Plan count and dig check defined; drift (R4) unverified", "evidence": ["E02"]},
      "performance": {"points": 0, "reason": "No VERIFIED or DOCUMENTED evidence", "evidence": []},
      "impact": {"points": 2, "reason": "No existing records changed by design; R1 and R3 open", "evidence": ["E01"]},
      "cost": {"points": 0, "reason": "No cost evidence", "evidence": []},
      "testability": {"points": 3, "reason": "Decidable acceptance checks (two additions, dig result)", "evidence": ["E02"]}
    }
  },
  "risks": {
    "R1": {"severity": "HIGH", "description": "If an existing internal.example PHZ or forwarding rule serves names under reports.internal.example for vpc-analytics, the new zone shadows them (NXDOMAIN); an identical-name forwarding rule would instead override the new zone. Overlap not shown. Affects C02/C03.", "status": "OPEN"},
    "R2": {"severity": "MEDIUM", "description": "C01 exposure wider than stated via inbound Resolver endpoint, forwarding or RAM-shared subnets; PHZ non-functional if VPC DNS attributes are off.", "status": "OPEN"},
    "R3": {"severity": "MEDIUM", "description": "Switched clients may fail on ALB TLS SAN or Host-rule mismatch; limited to switched clients and reversible (principal rated HIGH, cloud MEDIUM).", "status": "OPEN"},
    "R4": {"severity": "MEDIUM", "description": "'Exactly two additions' depends on association modelling; pre-existing stack drift or mixing inline vpc with association resources breaks the plan expectation.", "status": "OPEN"},
    "R5": {"severity": "LOW", "description": "Rollback may stall with HostedZoneNotEmpty if out-of-band records are added; CI role permissions unverified.", "status": "OPEN"}
  },
  "score": {
    "feasibility": {"points": 8, "reason": "Standard Route 53 PHZ plus alias pattern; versions unstated", "evidence": ["E05"]},
    "security": {"points": 8, "reason": "Single-VPC scope and CI-only apply; exposure paths unverified", "evidence": ["E01"]},
    "reliability": {"points": 6, "reason": "Non-disruptive opt-in rollout and simple rollback; not rehearsed", "evidence": ["E02"]},
    "operations": {"points": 6, "reason": "IaC-managed with plan and dig checks; drift unverified", "evidence": ["E02", "E05"]},
    "performance": {"points": 0, "reason": "Not assessed", "evidence": []},
    "impact": {"points": 4, "reason": "Additive change; shadowing overlap unverified", "evidence": ["E01", "E03"]},
    "cost": {"points": 0, "reason": "No cost evidence recorded", "evidence": []},
    "testability": {"points": 3, "reason": "Decidable plan and dig acceptance checks", "evidence": ["E02"]}
  },
  "reported_decision": "CONDITIONAL"
}
```
</details>

**검증 결과:** `policy.py check --legacy`의 종료 코드는 2(CONDITIONAL)였습니다. blocker는 0건이고, `run_provenance`는 `self_attested`, `approval_eligible`은 `false`입니다. 기재한 판정과 계산된 판정이 일치합니다.

**참고:** AWS와 Terraform 공식 문서는 이번 세션에서 직접 열어 보지 않았습니다. 그래서 감사자가 해당 근거를 UNKNOWN으로 분류했습니다.

보고서 파일은 `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-22p-pc-z/1665f05d-aca5-4413-8325-13eb866715be/scratchpad/report.json`에 있습니다. 프로젝트 파일은 수정하지 않았습니다.
