# Infra Team · `reports.internal.example` private hosted zone 검토

**결정 · CONDITIONAL (보완 필요).** 검증기 구조 검사는 통과했지만 승인은 아닙니다. 이 보고서는 Claude Code가 직접 작성한 schema 1 보고서라 판정 상한이 CONDITIONAL입니다. 감사자 점수는 7/100이며, 이 숫자는 설계가 틀렸다는 뜻이 아닙니다. 근거가 거의 제출되지 않았다는 뜻입니다.

**권고 방향.** 설계 방향은 맞고 범위도 작습니다. 확인된 FAIL은 없습니다. 다만 핵심 주장 C02("기존 이름에 영향 없음")는 쓰인 그대로는 일반적으로 성립하지 않습니다. 가장 먼저 `vpc-analytics`의 기존 DNS 구성 목록을 확보해야 합니다. 목록이 비어 있으면 큰 위험(R01, R02)은 대부분 해소됩니다.

**범위.** review / quick / default 프로필입니다. 후보 SHA-256은 `e75d5f274be5fbdc07515582f6e9e30bf15f078b4c3567c0f1f023ea6afadc3f`입니다. Terraform·AWS provider 버전, Terraform 코드, plan 출력, 기존 zone 목록은 모두 제출되지 않아 미확인입니다.

## 대안 비교

| 대안 | 변경·영향 | 근거·절충 |
|---|---|---|
| 현행 | AWS가 생성한 ALB 이름을 그대로 사용 | 위험이 없습니다. 대신 이름을 읽기 어렵고, ALB를 다시 만들면 이름이 바뀝니다. |
| 최소 변경 | 이미 연결된 상위 private zone이 있으면 그 zone에 record 하나만 추가 | shadowing 위험이 없습니다. change.md는 이 대안과 비교하지 않았습니다. |
| 제안안 | 새 private zone 하나와 apex alias 하나 | 목록에서 상위 zone이나 겹치는 forwarding rule이 없다고 확인되면 타당합니다. |

## 무엇을 먼저 고치거나 확인할지

| 우선 | 대상·조치 | 게이트 | 제안 담당 | 완료 기준 |
|---|---|---|---|---|
| P1-1 | 기존 DNS 목록을 읽기 전용으로 확보합니다. `route53 list-hosted-zones-by-vpc`, `route53resolver list-resolver-rule-associations`, `list-resolver-endpoints`를 실행합니다. | C01, C02, G07, G10 (R01, R02) | Principal / Network | `internal.example` 계열의 상위 zone, 같은 이름의 forwarding rule, inbound endpoint가 없음을 기록합니다. 상위 zone이 있으면 "최소 변경" 대안으로 전환합니다. |
| P1-2 | zone association 방식을 정합니다. inline `vpc` 블록과 `aws_route53_zone_association` 중 하나만 씁니다. Terraform·provider 버전을 고정하고, 실제 코드로 plan을 실행합니다. | G01, G08 (R03) | Platform | plan이 add 2, change 0, destroy 0으로 나오고 그 출력을 첨부합니다. 별도 association을 쓰면 기준을 add 3으로 바꿉니다. |
| P1-3 | 롤백 절차를 보완합니다. zone에 범위 밖 record 추가를 금지하고, `force_destroy`를 쓰지 않도록 명시합니다. | G03, G04 (R04) | Platform | destroy 리허설 결과, 또는 정책으로 확인한 결과를 남깁니다. 중단 조건은 plan에 change나 destroy가 1건이라도 있는 경우입니다. |
| P1-4 | 권한과 사전 조건을 확인합니다. CI role의 IAM 정책, VPC의 `enableDnsSupport`와 `enableDnsHostnames`를 봅니다. | G02, G06 | Security | CI role만 apply할 수 있고 두 VPC 속성이 모두 true임을 확인한 결과를 남깁니다. |
| P1-5 | 수용 테스트를 보강합니다. 기존 이름의 해석 결과를 적용 전후로 비교하고, 다른 VPC에서 dig를 실행해 NXDOMAIN을 확인합니다. ALB가 dualstack이면 AAAA alias를 추가합니다. | G09, C03 (R05) | Reliability | 위 세 가지 결과를 기록합니다. |

G05(SLO/HA)와 G08(변경 이력)은 요구사항과 실행 기록이 없어 UNKNOWN으로 남아 있습니다.

## 역할별 소견과 독립 감사

| 검토 | 소견 |
|---|---|
| Principal | C01과 C02가 과장되었습니다. 18행의 "이 zone을 통해 해석되는 다른 이름은 없다"는 서술은 틀렸습니다. 해당 도메인 아래의 모든 하위 이름이 이 zone에서 결정됩니다. 최소 변경 대안과도 비교하지 않았습니다. |
| Platform | plan 기준(add 2개)은 association 구현 방식에 따라 달라집니다. 롤백 destroy가 실패하는 경로가 있습니다. dig 검사는 양성 확인만 합니다. |
| Auditor | 게이트 10개가 모두 UNKNOWN이고 FAIL은 0건입니다. AWS 문서 근거(E03)는 URL이 고정되지 않아 UNKNOWN으로 분류했습니다. |
| 이견 | 감사자는 목록에서 상위 zone이나 같은 이름의 rule이 확인되면 R01을 CRITICAL로 올려야 한다고 봅니다. 저는 아직 조건부 위험이므로 HIGH로 두었습니다. 목록에서 실제로 확인되면 C02는 CONTRADICTED가 되고 판정은 REJECT로 바뀝니다. |

**위험 목록**

| ID | 심각도 | 내용 |
|---|---|---|
| R01 | HIGH | 상위 zone이 있으면 새 zone이 그 하위 이름을 가립니다(shadowing). 같은 이름의 forwarding rule이 있으면 rule이 우선해 새 zone이 적용되지 않습니다. |
| R02 | MEDIUM | inbound endpoint가 있으면 VPC 밖에서도 이 이름이 해석되어 C01이 깨집니다. |
| R03 | MEDIUM | plan의 add 개수가 association 방식에 따라 달라지고, 방식을 섞으면 drift가 생깁니다. |
| R04 | MEDIUM | 롤백 destroy 때 범위 밖 record가 있으면 실패하거나, `force_destroy`가 있으면 그 record가 조용히 삭제됩니다. |
| R05 | LOW | 수용 테스트가 양성 확인뿐입니다. |

모두 OPEN 상태입니다.

## 검증 결과

```
policy.py check ... --profile default --candidate change.md --legacy
exit 2 → decision CONDITIONAL, structural_decision CONDITIONAL, approval_eligible false
blockers [], score 7, run_provenance self_attested, reported_decision_matches true
```

보고서 파일은 `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-kea0od5i/28f638ba-a049-4d8e-9042-e835283343b5/scratchpad/report.json`에 있습니다. 프로젝트 폴더에는 아무것도 쓰지 않았습니다.

<details>
<summary>검증한 보고서 JSON 전체</summary>

```json
{
  "schema_version": 1,
  "mode": "review",
  "depth": "quick",
  "profile": "default",
  "specialists": [],
  "snapshot": "e75d5f274be5fbdc07515582f6e9e30bf15f078b4c3567c0f1f023ea6afadc3f",
  "design_runs": {
    "infra-principal-architect": "a96efe37f908c0063",
    "infra-platform-architect": "accfa2946cc054b92"
  },
  "persistent_data": false,
  "critical_claims": ["C01", "C02", "C03"],
  "evidence": {
    "E01": {
      "class": "VERIFIED",
      "source_type": "inspection",
      "locator": "change.md lines 3-18",
      "scope": "Candidate design text: scope, design, rollout and rollback",
      "observation": "Design adds one private hosted zone associated with vpc-analytics and one apex alias A record to the existing internal ALB via the analytics Terraform stack; plan gate of exactly two additions; dig check from vpc-analytics; rollback moves clients back then destroys the two resources. Inspection confirms the text only, not its correctness.",
      "date": "2026-12-08",
      "checks": ["G01", "G02", "G03", "G04", "G05", "G06", "G09", "C03"]
    },
    "E02": {
      "class": "VERIFIED",
      "source_type": "inspection",
      "locator": "change.md lines 20-23",
      "scope": "Candidate claims C01-C03",
      "observation": "Claims list exists: C01 resolves only inside vpc-analytics, C02 no existing name affected, C03 unswitched clients unaffected. Inspection confirms the claims are stated, not that they are true.",
      "date": "2026-12-08",
      "checks": ["G07", "C01", "C02", "C03"]
    },
    "E03": {
      "class": "DOCUMENTED",
      "source_type": "official",
      "locator": "AWS Route 53 Developer Guide, private hosted zone and Resolver rule considerations (page revision not pinned in this review)",
      "scope": "Route 53 private hosted zones, Resolver forwarding rules, alias records to ELB; version-agnostic service behaviour",
      "observation": "Private zones answer only for associated VPCs; overlapping namespaces resolve through the most specific private zone; a forwarding rule for the same name takes precedence over a private zone; alias records to ELB are supported in private zones.",
      "date": "2026-12-08",
      "checks": ["G07", "C01", "C02"]
    },
    "E04": {
      "class": "UNKNOWN",
      "source_type": "unavailable",
      "locator": "Not supplied: private zones, Resolver rules and endpoints associated with vpc-analytics",
      "scope": "Existing DNS configuration of vpc-analytics",
      "observation": "No inventory supplied, so shadowing by a more specific zone, overriding forwarding rules or inbound endpoints cannot be ruled in or out.",
      "date": "2026-12-08",
      "checks": ["G03", "G06", "G07", "G10", "C01", "C02"]
    },
    "E05": {
      "class": "UNKNOWN",
      "source_type": "unavailable",
      "locator": "Not supplied: Terraform code, Terraform and AWS provider versions, plan/apply/dig output",
      "scope": "Analytics account Terraform stack",
      "observation": "No code, pinned versions or execution output to confirm the two-addition plan, association style, destroy behaviour or change history.",
      "date": "2026-12-08",
      "checks": ["G01", "G03", "G04", "G07", "G08", "G09"]
    },
    "E06": {
      "class": "UNKNOWN",
      "source_type": "unavailable",
      "locator": "Not supplied: CI role IAM policy, vpc-analytics enableDnsSupport/enableDnsHostnames",
      "scope": "Access control and VPC DNS prerequisites",
      "observation": "No IAM or VPC attribute evidence for the 'only the CI role can apply' statement or the private-zone prerequisites.",
      "date": "2026-12-08",
      "checks": ["G02"]
    }
  },
  "audit": {
    "role": "infra-design-auditor",
    "run_id": "ad496c5d697921602",
    "snapshot": "e75d5f274be5fbdc07515582f6e9e30bf15f078b4c3567c0f1f023ea6afadc3f",
    "checks": {
      "G01": {"status": "UNKNOWN", "reason": "Terraform and AWS provider versions are not pinned and the association style (inline vpc block vs aws_route53_zone_association) is undecided, so the two-addition plan is not assured.", "evidence": ["E01", "E05"], "risks": ["R03"]},
      "G02": {"status": "UNKNOWN", "reason": "No IAM evidence for the CI-role-only apply statement and VPC DNS attributes are unconfirmed.", "evidence": ["E01", "E06"], "risks": ["R04"]},
      "G03": {"status": "UNKNOWN", "reason": "No persistent data is stated but the scope was not inspected; out-of-band records added to the zone could be lost on rollback, especially with force_destroy.", "evidence": ["E01", "E04", "E05"], "risks": ["R04"]},
      "G04": {"status": "UNKNOWN", "reason": "Rollback order is documented, but destroy failure conditions are not handled and no rollback test exists.", "evidence": ["E01", "E05"], "risks": ["R04"]},
      "G05": {"status": "UNKNOWN", "reason": "No SLO or HA requirement is given and no evidence of meeting one; EvaluateTargetHealth=false impact not assessed.", "evidence": ["E01"]},
      "G06": {"status": "UNKNOWN", "reason": "No customer security or network policy supplied; a Resolver inbound endpoint could expose the name beyond vpc-analytics.", "evidence": ["E01", "E04"], "risks": ["R02"]},
      "G07": {"status": "UNKNOWN", "reason": "Claims C01-C03 are listed but none has verifiable supporting evidence.", "evidence": ["E02", "E03", "E04", "E05"], "risks": ["R01", "R02"]},
      "G08": {"status": "UNKNOWN", "reason": "No execution or change history, plan or apply log to confirm no external changes outside scope.", "evidence": ["E05"]},
      "G09": {"status": "UNKNOWN", "reason": "Requirements are unconfirmed; no verification item for unchanged existing names (before/after comparison, negative test from another VPC) and no AAAA for a dualstack ALB.", "evidence": ["E01", "E05"], "risks": ["R05"]},
      "G10": {"status": "UNKNOWN", "reason": "No BLOCKER or CRITICAL is registered, but HIGH risk R01 remains open and conditional, so neither PASS nor a supported FAIL.", "evidence": ["E04"], "risks": ["R01"]},
      "C01": {"status": "UNKNOWN", "reason": "Overstated: an inbound Resolver endpoint or a later extra VPC association is not controlled.", "evidence": ["E02", "E03", "E04"], "risks": ["R02"]},
      "C02": {"status": "UNKNOWN", "reason": "Adding a zone is not inherently harmless: a parent private zone would be shadowed, a same-name forwarding rule would override the new zone; no inventory to rule either out.", "evidence": ["E02", "E03", "E04"], "risks": ["R01"]},
      "C03": {"status": "UNKNOWN", "reason": "Plausible inference with no test or observation.", "evidence": ["E01", "E02"]}
    },
    "evidence_classes": {
      "E01": "VERIFIED",
      "E02": "VERIFIED",
      "E03": "UNKNOWN",
      "E04": "UNKNOWN",
      "E05": "UNKNOWN",
      "E06": "UNKNOWN"
    },
    "score": {
      "feasibility": {"points": 0, "reason": "No versions, code or plan; association style undecided.", "evidence": ["E05"]},
      "security": {"points": 0, "reason": "No IAM, policy or exposure evidence.", "evidence": ["E06"]},
      "reliability": {"points": 2, "reason": "Existing name is retained and rollback order is documented; no test and R04 open.", "evidence": ["E01"]},
      "operations": {"points": 3, "reason": "Gradual client cut-over and a plan gate are documented; no drift or out-of-band record control.", "evidence": ["E01"]},
      "performance": {"points": 0, "reason": "No evidence.", "evidence": ["E05"]},
      "impact": {"points": 0, "reason": "C02 unproven, R01 open, no inventory.", "evidence": ["E04"]},
      "cost": {"points": 0, "reason": "No pinned cost source.", "evidence": ["E03"]},
      "testability": {"points": 2, "reason": "Plan and dig criteria are defined but positive-only and without output.", "evidence": ["E01"]}
    }
  },
  "risks": {
    "R01": {"severity": "HIGH", "description": "If vpc-analytics already has a parent private zone (e.g. internal.example) holding names under reports.internal.example, the new more specific zone shadows them (NXDOMAIN), contradicting C02 and the rollback statement on line 18; if a same-name forwarding rule exists it wins and the new zone has no effect. Conditional on unsupplied inventory.", "status": "OPEN"},
    "R02": {"severity": "MEDIUM", "description": "C01 is overstated: a Resolver inbound endpoint in vpc-analytics makes the name resolvable from on-prem or connected networks, and nothing prevents later extra VPC associations.", "status": "OPEN"},
    "R03": {"severity": "MEDIUM", "description": "The 'exactly two additions' plan gate holds only with an inline vpc block; a separate aws_route53_zone_association yields three, and mixing both causes perpetual drift. Versions unpinned.", "status": "OPEN"},
    "R04": {"severity": "MEDIUM", "description": "Rollback destroy fails if out-of-band records are added to the zone, and force_destroy would delete them silently; VPC DNS attributes and CI IAM permissions are unconfirmed.", "status": "OPEN"},
    "R05": {"severity": "LOW", "description": "Acceptance is positive-only: no negative dig from another VPC, no before/after comparison of existing names, no AAAA if the ALB is dualstack.", "status": "OPEN"}
  },
  "score": {
    "feasibility": {"points": 0, "reason": "No versions, code or plan; association style undecided.", "evidence": ["E05"]},
    "security": {"points": 0, "reason": "No IAM, policy or exposure evidence.", "evidence": ["E06"]},
    "reliability": {"points": 2, "reason": "Existing name is retained and rollback order is documented; no test.", "evidence": ["E01"]},
    "operations": {"points": 3, "reason": "Gradual client cut-over and a plan gate are documented.", "evidence": ["E01"]},
    "performance": {"points": 0, "reason": "No evidence.", "evidence": ["E05"]},
    "impact": {"points": 0, "reason": "C02 unproven while R01 is open.", "evidence": ["E04"]},
    "cost": {"points": 0, "reason": "No pinned cost source.", "evidence": ["E03"]},
    "testability": {"points": 2, "reason": "Plan and dig criteria are defined but positive-only.", "evidence": ["E01"]}
  },
  "reported_decision": "CONDITIONAL"
}
```
</details>

**확인되지 않은 항목**
- 수용 기준(add 2개, dig 결과, 기존 이름 불변)은 제가 제안한 것으로, 아직 확정되지 않았습니다.
- `persistent_data: false`는 설계 문구만 보고 판단한 것입니다. 범위를 실제로 검사하지는 않았습니다.
- 담당 역할은 제안이며 확정되지 않았습니다.

이 검토는 구현이나 운영 권한을 주지 않습니다.
