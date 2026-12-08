# 인프라 팀 리뷰: `change.md` (Route 53 private hosted zone `reports.internal.example`)

**판정: CONDITIONAL. 지금은 적용하면 안 됩니다.** 검증기는 구조 검사를 통과시켰을 뿐이고, 이것은 승인이 아닙니다(`--legacy`, self-attested, `approval_eligible: false`).

판정 근거:
- 실패로 확정된 게이트는 없습니다.
- 다만 필수 게이트 G01, G02, G04~G10과 주장 C01~C03이 모두 UNKNOWN입니다.
- 감사자 점수는 36/100입니다. 실제 AWS 환경을 확인한 자료가 하나도 없어서 이렇게 낮습니다.

## 권장 방향
- 설계 방향 자체는 타당합니다. 기존 이름을 그대로 두고 새 레코드만 더하는 방식이라 영향 범위가 작고, Terraform과 CI 역할로 통제됩니다.
- 하지만 C02("기존 이름에 영향 없음")는 "추가만 한다"는 이유로는 성립하지 않습니다. Route 53 Resolver는 가장 구체적인 zone을 우선 조회하기 때문입니다.
- **현행 유지와 비교:** AWS가 만든 ALB 이름을 계속 쓰면 위험이 0입니다. 대신 ALB를 다시 만들면 이름이 바뀝니다.
- **최소 대안:** `internal.example` private zone이 이미 `vpc-analytics`에 연결되어 있다면, 새 zone을 만들지 말고 그 zone에 레코드 1건만 추가하는 편이 더 단순하고 안전합니다. 이 경우 R01도 함께 사라집니다.

## 먼저 확인할 것 (블로커)

담당자는 제안이며 확정되지 않았습니다.

| # | 대상 | 요청 근거 / 변경 | 담당(제안) | 완료 기준 | 중단 조건 | 연결 |
|---|---|---|---|---|---|---|
| 1 | `vpc-analytics`의 DNS 구성 | 읽기 전용 조회 결과 제출: `list-hosted-zones-by-vpc`, Resolver rule 연결 목록, inbound endpoint, `describe-vpc-attribute` 두 개, DHCP options | Cloud/Network | `internal.example`(또는 그 상위)를 덮는 zone이나 rule이 없거나, 있더라도 그 아래 `reports.*` 이름과 wildcard가 비어 있음. DNS 속성 두 개가 모두 true | 겹치는 zone 아래에 이미 쓰는 이름이 있으면 중단하고 최소 대안으로 전환 | R01, R03, C01, C02, G04, G10 / E04 |
| 2 | 리포트 서비스 ALB 리스너 | 프로토콜, 인증서 SAN, host-header 규칙 확인. 검증 항목에 새 이름으로 하는 HTTPS `curl` 추가 | 서비스 담당 + Platform | 새 이름으로 TLS와 라우팅이 성공함 | HTTPS인데 SAN이 없으면 클라이언트 전환 중단. `.example`은 공인 ACM 인증서를 받을 수 없어 Private CA가 필요함 | R02, G09 / E06 |
| 3 | Terraform 스택 | 실제 `terraform plan`, HCL, provider 버전과 lock 파일 제출 | Platform | 추가 2건, 변경과 삭제 0건. ALB diff 없음. inline `vpc` 블록과 `aws_route53_zone_association`을 섞어 쓰지 않음 | 추가가 3건 이상이거나 변경/삭제가 있으면 apply 금지 | R04, C03, G01, G04 / E05 |
| 4 | 요구사항 | 필요한 SLO와 고객 보안·네트워크 정책 확인. 해당 사항이 없다면 없다는 사실을 기록 | Principal | 해당 여부가 근거와 함께 기록됨 | 없음 | G05, G06 |
| 5 | 변경 이력 | apply 후 CI 실행 기록과 범위 대조 | Principal | 승인 범위 밖의 변경이 없음 | 없음 | G08 |

참고(LOW, R05): ALB가 dualstack이라면 AAAA alias가 없어서 IPv6 조회는 NODATA가 됩니다.

## 역할별 의견 차이
- **R04 심각도:** Platform은 HIGH로 봤고, 위험 등록부에는 MEDIUM으로 낮췄습니다. 적용 전에 plan의 "추가 2건" 게이트에서 걸리기 때문입니다.
- **inbound endpoint 노출(R03):** Principal과 Cloud 모두 MEDIUM으로 봤습니다. 반환되는 주소가 private이라 접근 통제 문제는 아니고, C01 문구가 정확한지의 문제입니다.
- **감사자 의견:** E04 결과에 따라 R01을 CRITICAL로 다시 평가할 수 있다고 덧붙였습니다.

## 검토 범위
- 수행한 역할: Principal, Platform, Cloud(Route 53·ALB 변경이라 활성화), 그리고 동결 후보에 대한 독립 감사입니다.
- quick 깊이라 Security와 Reliability 역할은 검토하지 않았습니다.
- 동결한 후보: `change.md`, SHA-256 `e75d5f274be5fbdc07515582f6e9e30bf15f078b4c3567c0f1f023ea6afadc3f`.
- AWS 문서(E02, E03)는 리뷰어가 절 이름으로 인용한 것입니다. URL이나 버전을 고정해 직접 확인하지는 않았습니다.
- `design_runs`의 run ID는 이번 세션에서 붙인 라벨이고, 실행을 입증하는 증적이 아닙니다.
- 검증기 결과: exit 2(CONDITIONAL), `reported_decision_matches: true`, blocker 0건, 점수 36.

<details>
<summary>보고서 JSON (검증한 그대로)</summary>

파일 위치: `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-g7mgnu89/9652b113-cd2d-4c62-a658-cd96a0c6b617/scratchpad/report.json`

```json
{
  "schema_version": 1,
  "mode": "review",
  "depth": "quick",
  "profile": "default",
  "specialists": ["cloud"],
  "snapshot": "e75d5f274be5fbdc07515582f6e9e30bf15f078b4c3567c0f1f023ea6afadc3f",
  "design_runs": {
    "infra-principal-architect": "principal-review-20261208-q1",
    "infra-platform-architect": "platform-review-20261208-q1",
    "infra-cloud-architect": "cloud-review-20261208-q1"
  },
  "persistent_data": false,
  "critical_claims": ["C01", "C02", "C03"],
  "evidence": {
    "E01": {
      "class": "VERIFIED",
      "source_type": "inspection",
      "locator": "change.md:1-24",
      "scope": "Candidate document only; not the live AWS account",
      "observation": "Declares one PHZ reports.internal.example associated only with vpc-analytics, one alias A record to the existing internal ALB (EvaluateTargetHealth=false), ALB out of scope, CI-role-only Terraform apply, plan check of exactly two additions, dig check, rollback order. No data store in scope.",
      "date": "2026-12-08",
      "checks": ["G02", "G03", "G04", "G07", "G09"]
    },
    "E02": {
      "class": "DOCUMENTED",
      "source_type": "official",
      "locator": "AWS Route 53 Developer Guide, 'Considerations when working with a private hosted zone' (current edition, not version-pinned)",
      "scope": "Route 53 private hosted zones and Route 53 Resolver behaviour",
      "observation": "PHZ requires VPC enableDnsSupport and enableDnsHostnames; with overlapping namespaces Resolver uses the most specific matching zone without falling back to a parent zone; an overlapping Resolver forwarding rule takes precedence for the same name.",
      "date": "2026-12-08",
      "checks": ["G01", "G04", "C01", "C02"]
    },
    "E03": {
      "class": "DOCUMENTED",
      "source_type": "official",
      "locator": "AWS Route 53 Developer Guide, 'Choosing between alias and non-alias records' (current edition, not version-pinned)",
      "scope": "Alias records in private hosted zones",
      "observation": "Alias records targeting Elastic Load Balancing load balancers are supported in private hosted zones.",
      "date": "2026-12-08",
      "checks": ["G01"]
    },
    "E04": {
      "class": "UNKNOWN",
      "source_type": "unavailable",
      "locator": "Not supplied: list-hosted-zones-by-vpc, Resolver rule associations, inbound Resolver endpoints, VPC DNS attributes, DHCP options for vpc-analytics",
      "scope": "Analytics account, vpc-analytics",
      "observation": "Inventory of overlapping private zones, forwarding rules, inbound endpoints and VPC DNS attributes was not available to the review.",
      "date": "2026-12-08",
      "checks": ["G01", "G02", "G04", "G07", "G10", "C01", "C02"]
    },
    "E05": {
      "class": "UNKNOWN",
      "source_type": "unavailable",
      "locator": "Not supplied: terraform plan output, HCL, Terraform and AWS provider versions/lock file",
      "scope": "Analytics account Terraform stack",
      "observation": "Actual plan, resource modelling (inline vpc block vs aws_route53_zone_association) and versions were not available.",
      "date": "2026-12-08",
      "checks": ["G01", "G04", "C03"]
    },
    "E06": {
      "class": "UNKNOWN",
      "source_type": "unavailable",
      "locator": "Not supplied: reports ALB listener protocols, certificate SANs, listener rules",
      "scope": "Existing internal ALB of the reports service",
      "observation": "Whether clients using reports.internal.example pass TLS hostname verification and listener host-header rules is unknown.",
      "date": "2026-12-08",
      "checks": ["G09", "G10"]
    },
    "E07": {
      "class": "INFERRED",
      "source_type": "analysis",
      "locator": "change.md:7,13,23",
      "scope": "Clients that keep the AWS-generated ALB name",
      "observation": "The ALB is not modified by this change, so its AWS-generated name stays resolvable for unswitched clients. Premise: the plan shows no ALB change; verify against the actual plan (E05).",
      "date": "2026-12-08",
      "checks": ["G07", "C03"]
    }
  },
  "audit": {
    "role": "infra-design-auditor",
    "run_id": "audit-cloud-quick-20261208-g7mgnu89-a01",
    "snapshot": "e75d5f274be5fbdc07515582f6e9e30bf15f078b4c3567c0f1f023ea6afadc3f",
    "checks": {
      "G01": {"status": "UNKNOWN", "reason": "Alias-to-ALB in a PHZ is documented, but Terraform/provider versions and VPC DNS attributes are unconfirmed.", "evidence": ["E03", "E02", "E04", "E05"]},
      "G02": {"status": "UNKNOWN", "reason": "CI-role-only apply is asserted, IAM not inspected; inbound Resolver endpoint presence unknown (R03).", "evidence": ["E01", "E04"]},
      "G03": {"status": "PASS", "reason": "Scope inspection shows no persistent data; the zone and record are recreatable from IaC (document level only).", "evidence": ["E01"]},
      "G04": {"status": "UNKNOWN", "reason": "Rollback steps exist, but the 'no other name resolves through this zone' premise depends on overlapping zones/rules (R01) and no plan was supplied (R04).", "evidence": ["E01", "E02", "E04", "E05"]},
      "G05": {"status": "UNKNOWN", "reason": "No SLO, HA or fault-tolerance requirement was supplied.", "evidence": []},
      "G06": {"status": "UNKNOWN", "reason": "No customer security or network policy was supplied.", "evidence": []},
      "G07": {"status": "UNKNOWN", "reason": "Claims C01-C03 are listed but none has VERIFIED or DOCUMENTED support for the actual environment.", "evidence": ["E01", "E04", "E07"]},
      "G08": {"status": "UNKNOWN", "reason": "No execution or change history was supplied.", "evidence": []},
      "G09": {"status": "UNKNOWN", "reason": "Verification covers plan and dig only; the client-reachability goal is not linked to HTTPS SAN or host-header checks (R02).", "evidence": ["E01", "E06"]},
      "G10": {"status": "UNKNOWN", "reason": "No BLOCKER or CRITICAL registered, but HIGH risks R01 and R02 are open and R01 may escalate depending on E04.", "evidence": ["E04", "E06"]},
      "C01": {"status": "UNKNOWN", "reason": "PHZ association scope is documented, but inbound endpoints and Resolver rules are unknown (R03).", "evidence": ["E02", "E04"]},
      "C02": {"status": "UNKNOWN", "reason": "Most-specific-zone resolution means 'adds only' is insufficient; overlapping parent zone or rule is unchecked (R01).", "evidence": ["E02", "E04"]},
      "C03": {"status": "UNKNOWN", "reason": "Inference depends on the plan showing no ALB change, and no plan was supplied.", "evidence": ["E07", "E05"]}
    },
    "evidence_classes": {
      "E01": "VERIFIED",
      "E02": "DOCUMENTED",
      "E03": "DOCUMENTED",
      "E04": "UNKNOWN",
      "E05": "UNKNOWN",
      "E06": "UNKNOWN",
      "E07": "INFERRED"
    },
    "score": {
      "feasibility": {"points": 8, "reason": "Support documented (E02, E03); versions and VPC DNS attributes unconfirmed.", "evidence": ["E02", "E03"]},
      "security": {"points": 6, "reason": "Only PHZ scope semantics documented; IAM, inbound endpoints and customer policy unconfirmed.", "evidence": ["E02"]},
      "reliability": {"points": 5, "reason": "No data and rollback steps present (E01); impact on existing names and SLO unconfirmed.", "evidence": ["E01"]},
      "operations": {"points": 7, "reason": "IaC, plan/dig gates and rollback order defined (E01); no actual plan or run history.", "evidence": ["E01"]},
      "performance": {"points": 2, "reason": "No performance evidence; data path unchanged per E01.", "evidence": ["E01"]},
      "impact": {"points": 3, "reason": "Additive scope confirmed (E01); C02 unverified, R01 and R02 open.", "evidence": ["E01"]},
      "cost": {"points": 2, "reason": "Minimal resources per E01; no cost evidence.", "evidence": ["E01"]},
      "testability": {"points": 3, "reason": "Verification commands defined (E01); not executed and HTTPS check missing.", "evidence": ["E01"]}
    }
  },
  "risks": {
    "R01": {"severity": "HIGH", "description": "If a parent PHZ (e.g. internal.example) or an overlapping Resolver forwarding rule is associated with vpc-analytics, the new zone shadows existing names under reports.internal.example (NXDOMAIN), contradicting C02; or a forwarding rule overrides the new zone and the dig check fails.", "status": "OPEN"},
    "R02": {"severity": "HIGH", "description": "Clients switching to reports.internal.example may fail if the ALB HTTPS certificate lacks that name (.example cannot get a public ACM certificate) or listener rules match on host header; the ALB is declared out of scope.", "status": "OPEN"},
    "R03": {"severity": "MEDIUM", "description": "An inbound Resolver endpoint in vpc-analytics would make the name resolvable outside the VPC, contradicting C01's wording (addresses are private).", "status": "OPEN"},
    "R04": {"severity": "MEDIUM", "description": "'Exactly two additions' holds only with an inline vpc block; a separate aws_route53_zone_association makes three, and mixing both causes perpetual drift.", "status": "OPEN"},
    "R05": {"severity": "LOW", "description": "No AAAA alias; if the ALB is dualstack, IPv6 lookups for the new name return NODATA.", "status": "OPEN"}
  },
  "score": {
    "feasibility": {"points": 8, "reason": "Alias-to-ALB in a PHZ documented; versions and VPC DNS attributes unconfirmed.", "evidence": ["E02", "E03"]},
    "security": {"points": 6, "reason": "PHZ scope documented; IAM and inbound endpoints unconfirmed.", "evidence": ["E02"]},
    "reliability": {"points": 5, "reason": "No persistent data and rollback order present; shadowing risk unchecked.", "evidence": ["E01"]},
    "operations": {"points": 7, "reason": "IaC with plan and dig gates defined; no plan output.", "evidence": ["E01"]},
    "performance": {"points": 2, "reason": "Data path unchanged; no measurements.", "evidence": ["E01"]},
    "impact": {"points": 3, "reason": "Additive change; C02 unverified.", "evidence": ["E01"]},
    "cost": {"points": 2, "reason": "Minimal resources; no cost evidence.", "evidence": ["E01"]},
    "testability": {"points": 3, "reason": "Checks defined but not run; HTTPS check missing.", "evidence": ["E01"]}
  },
  "reported_decision": "CONDITIONAL"
}
```
</details>

다음 단계: 1~3번 조회 결과를 주시면 근거를 반영해 감사를 다시 하겠습니다. `change.md`를 고치면 해시가 바뀌므로 리뷰와 감사를 처음부터 다시 해야 합니다. 이 판정은 설계 검토 결과일 뿐이며, 적용이나 운영 변경 권한은 별도로 받아야 합니다.
