Both role reviews are still running; I'll continue once they report.

Principal 검토가 끝났습니다. Platform 검토 결과를 기다리는 중입니다.

# Infra Team 검토 결과: `reports.internal.example` private DNS (change.md)

**결정: CONDITIONAL (잠정).** 구조 검증은 통과했지만, 승인이 아닙니다. 운영 투입은 보류합니다.

- 필수 조건 13개(G01–G10, C01–C03)가 모두 **UNKNOWN**입니다.
- 반례로 확인된 FAIL은 없습니다.
- 독립 감사자 점수는 **9/100**입니다. 설계 문서 말고는 확인된 근거가 거의 없어서 점수가 낮습니다. 설계에 결함이 확인되어서가 아닙니다.
- 이 보고서는 schema 1 `--legacy` 형식이라 자체 기록(self-attested)이며, 결정은 CONDITIONAL까지만 나올 수 있습니다. schema 2였다면 75점 미만이 rubric상 REJECT 구간이었을 것입니다.

**권고 방향:** 설계 방향 자체는 단순하고 되돌리기 쉬워서 타당합니다. 다만 **C02("기존 이름에 영향 없음")의 논리가 성립하지 않습니다.** 레코드 하나 추가해도 다른 이름에 영향을 줄 수 있습니다. 먼저 `vpc-analytics`의 실제 DNS 상태를 읽기 전용으로 확인하고, 그 결과로 "새 zone"과 "기존 zone에 레코드 추가" 중 하나를 고르세요.

**범위:** review · quick · default 프로필 · 후보 SHA-256 `e75d5f274be5fbdc07515582f6e9e30bf15f078b4c3567c0f1f023ea6afadc3f`. Terraform과 AWS provider 버전은 **제공되지 않았습니다**.

## 대안 비교

| 대안 | 변경과 영향 | 근거와 절충 |
|---|---|---|
| 현행 | 클라이언트가 ALB의 AWS 생성 이름을 직접 사용합니다. | 변경이 없습니다. 이름이 길고 ALB를 교체하면 이름이 바뀝니다. |
| 최소 변경 | **`internal.example` private zone이 이미 VPC에 연결돼 있다면** 그 zone에 `reports` 레코드 하나만 추가합니다. | 다른 이름을 가릴(shadowing) 위험이 없고 리소스가 1개뿐입니다. 상위 zone이 있을 때만 쓸 수 있습니다(INFERRED). |
| 제안안 | 새 private zone과 alias 레코드를 만들고 `vpc-analytics` 하나에만 연결합니다. | 상위 zone이나 resolver rule이 **없다면** 타당합니다. 있다면 R1이 실제로 발생합니다. |

인수 조건은 change.md:16-17의 "plan에 추가 2건"과 `dig` 확인입니다. 둘 다 제안된 기준이며 아직 확정되지 않았습니다. SLO, 소유자, 고객 정책은 정해지지 않았습니다.

## 먼저 할 일

모두 P1입니다. 위에서부터 순서대로 하세요. 담당 역할은 제안이며 확정되지 않았습니다.

| 순서 | 대상과 수정 방향 | 게이트·근거 | 제안 담당 | 완료 기준 |
|---|---|---|---|---|
| 1 | **VPC DNS 상태 점검 (읽기 전용):** `route53 list-hosted-zones-by-vpc`, `route53resolver list-resolver-rule-associations`와 inbound endpoint 목록, `ec2 describe-vpc-attribute`(DNS 속성 2개), DHCP options 확인 | C01, C02, G06 / E04, R1, R3 | Network / Platform | `internal.example`이나 `reports.internal.example`을 덮는 zone 또는 rule이 **없음**이 기록되어야 합니다. **있다면** C02는 FAIL이 되고 결정은 REJECT로 바뀝니다. 그때는 기존 zone에 레코드를 추가하는 방식으로 설계를 바꿉니다. |
| 2 | **Terraform 정보 확정:** Terraform과 provider 버전을 고정합니다. inline `vpc` 블록과 `aws_route53_zone_association` 중 **하나만** 씁니다. alias 대상은 `data "aws_lb"`로 참조합니다. | G01 / E03, R2 | Platform | plan 결과를 `terraform show -json`으로 확인했을 때 create 수가 선택한 방식과 일치해야 합니다(inline이면 2건, association이면 3건). update와 delete는 0건이어야 합니다. |
| 3 | **CI role 정책과 plan 확보** | G02, G03, G08 / E05 | Security / Principal | role 정책이 이 stack에만 범위가 맞는지, plan에 관련 없는 drift가 없는지 확인합니다. |
| 4 | **검증 항목 추가:** VPC 밖에서 조회가 실패하는지 보는 부정 `dig`, 기존 `internal.example` 이름의 회귀 `dig`를 추가합니다. 조회는 AmazonProvidedDNS(VPC+2)를 명시해서 합니다. | G09, C01, C03 | Reliability | 세 가지 `dig` 결과가 모두 기록되어야 합니다. |
| 5 | **롤백 보강:** 레코드가 Terraform 밖에서 추가된 경우를 감지하는 drift 검사를 넣고, destroy를 리허설합니다. | G04 / R4 | Platform | destroy가 성공해야 합니다. 클라이언트를 원래 이름으로 되돌리는 작업이 destroy보다 먼저 끝나야 합니다. |

**중단 조건:** plan에 update나 delete가 1건이라도 있으면 apply하지 않습니다. apply한 뒤 기존 이름의 회귀 `dig`가 하나라도 실패하면 즉시 apply 전 상태로 되돌립니다.

## 역할별 소견과 독립 감사

| 검토 | 소견 |
|---|---|
| Principal | 조건부 타당합니다. 비교 대상에 최소 대안이 빠졌습니다. 위험 셋을 HIGH로 봤습니다: C02의 shadowing, plan 건수 기준의 모호함, C01("VPC 안에서만 조회됨")의 과장(inbound endpoint가 있으면 VPC 밖에서도 조회됨). |
| Platform | 조건부 타당합니다. plan 건수가 리소스 구성 방식에 따라 달라지는 점(HIGH), shadowing(HIGH), `force_destroy` 기본값 때문에 rollback destroy가 실패할 수 있는 점(MEDIUM)을 지적했습니다. |
| **심각도 보정 (이견 기록)** | 두 역할은 plan 건수 문제와 C01 과장을 HIGH로 봤습니다. 종합 단계에서 **MEDIUM으로 낮췄습니다.** plan 건수가 어긋나면 apply 전에 멈추게 되어 있어 안전한 쪽으로 실패하고, 장애로 이어지는 경로가 보이지 않기 때문입니다. HIGH는 R1(shadowing)만 남겼습니다. |
| 독립 감사 | 조건 13개 모두 UNKNOWN이고 FAIL은 없습니다. C02를 최우선 확인 대상으로 지목했습니다. 근거 등급: E01만 VERIFIED, E02와 E06은 INFERRED, E03–E05는 UNKNOWN입니다. 점수는 9/100입니다. |

**위험 등록부 (모두 OPEN)**
- **R1 HIGH:** 상위 zone이나 forwarding rule이 있으면 그 아래 이름이 새 zone에 가려져 NXDOMAIN이 됩니다.
- **R2 MEDIUM:** "추가 2건" 기준이 리소스 구성 방식에 따라 달라집니다.
- **R3 MEDIUM:** C01이 과장되어 있고, VPC DNS 설정이라는 전제가 확인되지 않았습니다.
- **R4 MEDIUM:** Terraform 밖에서 레코드가 추가되면 rollback destroy가 실패합니다.

<details>
<summary>보고서 JSON (검증한 내용 그대로)</summary>

```json
{
  "schema_version": 1,
  "mode": "review",
  "depth": "quick",
  "profile": "default",
  "specialists": [],
  "snapshot": "e75d5f274be5fbdc07515582f6e9e30bf15f078b4c3567c0f1f023ea6afadc3f",
  "design_runs": {
    "infra-principal-architect": "session-principal-review-1",
    "infra-platform-architect": "session-platform-review-1"
  },
  "persistent_data": false,
  "critical_claims": ["C01", "C02", "C03"],
  "evidence": {
    "E01": {"class": "VERIFIED", "source_type": "inspection", "locator": "change.md:1-23", "scope": "Candidate text only; not live AWS state", "observation": "States single-VPC private zone, one alias A record with EvaluateTargetHealth=false, CI-role-only apply, plan criterion of exactly two additions, dig check, rollback order, claims C01-C03", "date": "2026-12-08", "checks": ["G02", "G03", "G04", "G05", "G07", "G09", "C03"]},
    "E02": {"class": "INFERRED", "source_type": "analysis", "locator": "Reviewer analysis of change.md:4,18 (principal, platform)", "scope": "Route 53 Resolver most-specific private zone / rule selection in vpc-analytics", "observation": "A new reports.internal.example zone would take over every name under it if a parent internal.example private zone or forwarding rule is associated with vpc-analytics; no official doc cited, not checked against live state", "date": "2026-12-08", "checks": ["G07", "C02"]},
    "E03": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "Not supplied", "scope": "Terraform version, AWS provider version, stack resource modeling", "observation": "Versions and whether the zone uses an inline vpc block or aws_route53_zone_association are not provided", "date": "2026-12-08", "checks": ["G01"]},
    "E04": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "Not inspected", "scope": "Live vpc-analytics DNS state", "observation": "Associated hosted zones, resolver rule associations, inbound resolver endpoints, enableDnsSupport/enableDnsHostnames and DHCP options were not inspected", "date": "2026-12-08", "checks": ["G06", "G07", "C01", "C02"]},
    "E05": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "Not supplied", "scope": "terraform plan output, CI role policy, execution and change history", "observation": "No plan output, IAM policy or execution history available", "date": "2026-12-08", "checks": ["G02", "G03", "G08"]},
    "E06": {"class": "INFERRED", "source_type": "analysis", "locator": "change.md:7", "scope": "vpc-analytics DNS attributes", "observation": "Clients already resolve the ALB AWS-generated name in-VPC, implying enableDnsSupport is true; enableDnsHostnames not implied", "date": "2026-12-08", "checks": ["C01", "C03"]}
  },
  "audit": {
    "role": "infra-design-auditor",
    "run_id": "ida-20261208-q-7c41e9b2",
    "snapshot": "e75d5f274be5fbdc07515582f6e9e30bf15f078b4c3567c0f1f023ea6afadc3f",
    "checks": {
      "G01": {"status": "UNKNOWN", "reason": "Terraform/provider versions and resource modeling not supplied", "evidence": ["E03"], "risks": ["R2"]},
      "G02": {"status": "UNKNOWN", "reason": "CI-role-only apply is stated in the candidate but the role policy was not inspected", "evidence": ["E01", "E05"]},
      "G03": {"status": "UNKNOWN", "reason": "No persistent data is the candidate's own scope statement; not confirmed by plan; re-apply recovery untested", "evidence": ["E01", "E05"], "risks": ["R4"]},
      "G04": {"status": "UNKNOWN", "reason": "Rollback order defined but destroy fails with out-of-band records (force_destroy default false); rollback untested", "evidence": ["E01"], "risks": ["R4"]},
      "G05": {"status": "UNKNOWN", "reason": "No SLO or HA requirement stated to judge against", "evidence": ["E01"]},
      "G06": {"status": "UNKNOWN", "reason": "No customer security or network policy supplied; inbound resolver endpoint exposure unchecked", "evidence": ["E04"], "risks": ["R3"]},
      "G07": {"status": "UNKNOWN", "reason": "Claims C01-C03 listed but none has VERIFIED or DOCUMENTED support", "evidence": ["E01", "E02", "E04"]},
      "G08": {"status": "UNKNOWN", "reason": "No execution or change history to confirm absence of external changes", "evidence": ["E05"]},
      "G09": {"status": "UNKNOWN", "reason": "Only a positive dig check; no negative off-VPC test or regression test for existing names", "evidence": ["E01"]},
      "G10": {"status": "UNKNOWN", "reason": "No BLOCKER or CRITICAL registered, but R1 HIGH and R2-R4 remain open without verified closure", "evidence": [], "risks": ["R1", "R2", "R3", "R4"]},
      "C01": {"status": "UNKNOWN", "reason": "VPC-only resolution depends on absence of inbound endpoints and on DNS attributes, both unchecked", "evidence": ["E04", "E06"], "risks": ["R3"]},
      "C02": {"status": "UNKNOWN", "reason": "Adding a zone can shadow names under a parent zone or forwarding rule; becomes FAIL if E04 finds one", "evidence": ["E02", "E04"], "risks": ["R1"]},
      "C03": {"status": "UNKNOWN", "reason": "ALB untouched per candidate, but unswitched clients' actual names not measured", "evidence": ["E01", "E06"], "risks": ["R1"]}
    },
    "evidence_classes": {"E01": "VERIFIED", "E02": "INFERRED", "E03": "UNKNOWN", "E04": "UNKNOWN", "E05": "UNKNOWN", "E06": "INFERRED"},
    "score": {
      "feasibility": {"points": 0, "reason": "No versions; behaviour support only inferred", "evidence": ["E03", "E02"]},
      "security": {"points": 3, "reason": "Design states no public zone, single VPC association, CI-only apply; policy and C01 unverified", "evidence": ["E01"]},
      "reliability": {"points": 2, "reason": "Rollback order defined; R4 open, no rollback test", "evidence": ["E01"]},
      "operations": {"points": 2, "reason": "Client-by-client switch and CI-only apply; no plan or drift detection", "evidence": ["E01"]},
      "performance": {"points": 0, "reason": "No evidence", "evidence": []},
      "impact": {"points": 0, "reason": "C02 unknown and R1 open", "evidence": ["E02", "E04"]},
      "cost": {"points": 0, "reason": "No pricing source cited", "evidence": []},
      "testability": {"points": 2, "reason": "Plan and dig criteria exist; no negative or regression test, none executed", "evidence": ["E01"]}
    }
  },
  "risks": {
    "R1": {"severity": "HIGH", "description": "If a parent internal.example private zone or resolver forwarding rule is associated with vpc-analytics, names under reports.internal.example are shadowed by the new zone and may return NXDOMAIN; C02 unproven", "status": "OPEN"},
    "R2": {"severity": "MEDIUM", "description": "Plan criterion of exactly two additions depends on resource modeling (separate association gives three; mixing inline and separate causes perpetual diff); unrelated drift in the shared stack may appear", "status": "OPEN"},
    "R3": {"severity": "MEDIUM", "description": "C01 overstated if an inbound resolver endpoint exists in vpc-analytics; private zone resolution also requires DNS attributes and AmazonProvidedDNS", "status": "OPEN"},
    "R4": {"severity": "MEDIUM", "description": "Rollback destroy fails if records are added out of band (force_destroy default false); no drift detection stated", "status": "OPEN"}
  },
  "score": {
    "feasibility": {"points": 0, "reason": "No versions; behaviour support only inferred", "evidence": ["E03", "E02"]},
    "security": {"points": 3, "reason": "Design states no public zone, single VPC association, CI-only apply", "evidence": ["E01"]},
    "reliability": {"points": 2, "reason": "Rollback order defined; R4 open", "evidence": ["E01"]},
    "operations": {"points": 2, "reason": "Client-by-client switch and CI-only apply", "evidence": ["E01"]},
    "performance": {"points": 0, "reason": "No evidence", "evidence": []},
    "impact": {"points": 0, "reason": "C02 unknown and R1 open", "evidence": ["E02", "E04"]},
    "cost": {"points": 0, "reason": "No pricing source cited", "evidence": []},
    "testability": {"points": 2, "reason": "Plan and dig criteria exist; not executed", "evidence": ["E01"]}
  },
  "reported_decision": "CONDITIONAL"
}
```
</details>

**검증 결과:** `policy.py check --profile default --candidate change.md --legacy`가 exit 2를 반환했습니다.
- 계산된 결정은 CONDITIONAL이고, 기재한 결정과 일치합니다.
- blocker는 0건이고 점수는 9입니다.
- `run_provenance: self_attested`, `approval_eligible: false`입니다.
- 보고서 파일 위치: `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-uswaohou/ffc737ea-0d9f-4224-9317-466ea0914076/scratchpad/report.json`

**참고:**
- 실제 AWS 리소스나 Terraform은 하나도 조회하거나 실행하지 않았습니다.
- 위 1번(VPC DNS 상태 점검) 결과가 나오면 C02의 판정이 정해지고, 그에 따라 결정이 CONDITIONAL로 남을지 REJECT로 바뀔지도 정해집니다.
