# Infra Team · `reports.internal.example` Private Hosted Zone 추가

**결정** · **CONDITIONAL** (잠정 판정입니다. 구조 검사는 통과했지만 승인은 아닙니다.)

**권고** · 이 변경은 작고, 새 리소스만 추가하며, 쉽게 되돌릴 수 있습니다. 증명된 FAIL은 없습니다. 다만 C02 "기존 이름에 영향 없음"이 입증되지 않았습니다. apply 전에 `vpc-analytics`에 이미 연결된 private zone, Resolver rule, Resolver endpoint를 확인해 shadowing이 없다는 근거를 붙여야 합니다.

**범위** · review / quick / `default` profile · 동결한 후보 파일 SHA-256 `e75d5f274be5fbdc07515582f6e9e30bf15f078b4c3567c0f1f023ea6afadc3f`
- 검토 역할: Principal, Platform, 독립 감사(Design auditor)
- 확정되지 않은 것: Terraform/AWS provider 버전, 계정, region, SLO, 고객 정책
- 실제 AWS 상태는 보지 않았습니다. 설계 문서만 검토했습니다.

## 요구사항과 대안

| 대안 | 변경·영향 | 근거·절충 |
|---|---|---|
| 현행 | 클라이언트가 ALB의 AWS 생성 이름을 직접 사용 | 변경이 없어 위험도 없습니다. 이름이 안정적이지 않다는 불편이 남습니다. |
| 최소 변경 | `vpc-analytics`에 상위 zone(`internal.example` 등)이 이미 있다면, 그 zone에 레코드 하나만 추가 | shadowing 위험(R01)이 사라집니다. 후보 문서는 이 대안을 검토하지 않았습니다(Principal 지적). |
| 후보안 | 새 PHZ와 apex alias A 레코드 1개 | 상위 zone이나 겹치는 rule이 **없다는 것이 확인되면** 적절합니다. |

## 수정·검증 계획 (validator `next_actions` 기반)

| 우선순위 | 대상과 조치 | 게이트·근거 | 권장 담당 | 완료 기준 |
|---|---|---|---|---|
| P1 (가장 먼저) | 다음 세 조회를 read-only로 실행하고 결과를 첨부합니다: `list-hosted-zones-by-vpc`, `route53resolver list-resolver-rule-associations`, `list-resolver-endpoints` | C02, C01, G07, G10 / E07, R01, R02 | platform | `reports.internal.example`이나 그 상위 도메인과 겹치는 zone·rule이 없음. 겹치면 기존 `*.reports.internal.example` 레코드 목록을 첨부 |
| P1 | 롤백에 분기 추가: shadowing이 감지되면 클라이언트를 되돌리기 전에 **zone 연결부터 즉시 해제**하고, negative-cache TTL을 명시 | G04 / E04, R01 | platform | 롤백 문서에 중지 조건(기존 이름 NXDOMAIN)과 해제 절차가 있음 |
| P1 | 검증 단계 추가: 기존 이름을 다시 `dig`하는 회귀 검사, VPC 밖에서 새 이름이 해석되지 않는지 확인하는 검사 | G09 / E05 | principal | apply 전후 결과가 같음(회귀 없음) |
| P1 | `describe-vpc-attribute`로 `enableDnsSupport`, `enableDnsHostnames`가 모두 true인지 확인 | G01 / E08, R03 | platform | 두 값 모두 `true` |
| P1 | Terraform 구조를 확정: inline `vpc` 블록인지 별도 `aws_route53_zone_association`인지, `force_destroy` 여부, 버전 고정 | G01, G04 / E09, R05 | platform | plan의 추가 건수 기대값(2 또는 3)이 구조와 일치 |
| P1 | 전환 전에 ALB 인증서 SAN과 host-header rule이 새 이름을 받는지 확인. ALB는 범위 밖이므로 담당자 확정 필요 | G09 / R04 | 담당자 미정 | `curl https://reports.internal.example` 성공 |
| P1 | CI role IAM 권한과 apply 이력 확인, SLO와 고객 정책 확인 | G02, G05, G06, G08 / E10, E11 | security, reliability | 범위가 있는 근거 첨부 |

**중지 조건** · plan에 변경이나 삭제가 1건이라도 있으면 중지합니다. apply 후 기존 이름 중 하나라도 NXDOMAIN이면 zone 연결을 즉시 해제합니다.

## 역할별 소견과 독립 감사

| 검토 | 소견·이견 |
|---|---|
| Principal | 조건부 수용. C01과 C02는 쓰인 그대로 성립하지 않음. inbound endpoint 노출을 **HIGH**로 평가 → 조정자와 감사자는 침해 경로가 제시되지 않아 **MEDIUM**으로 보정(R02) |
| Platform | 조건부 수용. VPC DNS 속성 미확인을 **HIGH**로 평가 → 미전환 클라이언트에 영향이 없고 사후 `dig`로 잡히므로 **MEDIUM**으로 보정(R03). plan 건수가 Terraform 구조에 따라 달라짐(R05) |
| Auditor | FAIL 0건, 필수 UNKNOWN 9건, 점수 29/100. 점수가 낮은 이유는 결함이 증명되어서가 아니라 근거가 없어서임. 실제 shadowing이 일어나면 R01이 CRITICAL로 올라갈 수 있음 |

| 조건·주장 | 상태 | 근거·공백 |
|---|---|---|
| G03, C03 | PASS | 영속 데이터 없음(E12). ALB 이름은 변경되지 않음(E01, E04, E05). 설계 문서 기준 |
| G01, G02, G04–G10 | UNKNOWN | 실제 환경 근거가 없음(E07–E11) |
| C01, C02 | UNKNOWN | 기존 zone·rule·endpoint 조회 결과가 없음(E07) |

미해결 위험: R01은 HIGH, R02–R05는 MEDIUM이며 모두 OPEN입니다. Resolver rule과 PHZ가 겹칠 때 어느 쪽이 우선하는지(E06)는 이번에 AWS 문서를 직접 확인하지 않았습니다. 그래서 UNKNOWN으로 두었습니다.

## 검증 결과

`policy.py check --profile default --candidate change.md --legacy`를 실행했습니다.
- exit 2, `decision: CONDITIONAL`, `reported_decision_matches: true`
- `run_provenance: self_attested`, `approval_eligible: false`
- score 29

보고서 위치: `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-zemhpo3u/09c672d0-7744-4cbf-9327-18832ab6d4a3/scratchpad/report.json`

<details><summary>검사한 보고서 JSON 전체</summary>

```json
{
  "schema_version": 1,
  "mode": "review",
  "depth": "quick",
  "profile": "default",
  "specialists": [],
  "snapshot": "e75d5f274be5fbdc07515582f6e9e30bf15f078b4c3567c0f1f023ea6afadc3f",
  "design_runs": {
    "infra-principal-architect": "observed:claude-code-subagent/principal/2026-12-08/1",
    "infra-platform-architect": "observed:claude-code-subagent/platform/2026-12-08/1"
  },
  "persistent_data": false,
  "critical_claims": ["C01", "C02", "C03"],
  "evidence": {
    "E01": {"class": "VERIFIED", "source_type": "inspection", "locator": "change.md:4,10", "scope": "Candidate design text only, not live AWS state", "observation": "One private hosted zone reports.internal.example associated only with vpc-analytics; no public zone, resolver rule, other VPC or existing record changes.", "date": "2026-12-08", "checks": ["G07", "G09", "C01", "C02", "C03"]},
    "E02": {"class": "VERIFIED", "source_type": "inspection", "locator": "change.md:11", "scope": "Candidate design text only", "observation": "One alias A record at the zone apex targeting the existing internal ALB, EvaluateTargetHealth=false.", "date": "2026-12-08", "checks": ["G09"]},
    "E03": {"class": "INFERRED", "source_type": "analysis", "locator": "change.md:12", "scope": "Design statement; IAM and stack backend permissions not inspected", "observation": "Zone and record live in the existing analytics Terraform stack; only the platform CI role can apply it (author assertion). Confirm by inspecting the role policy and the state backend permissions.", "date": "2026-12-08", "checks": ["G02"]},
    "E04": {"class": "VERIFIED", "source_type": "inspection", "locator": "change.md:13,18", "scope": "Candidate design text only; rollback not rehearsed", "observation": "Per-client cutover; AWS-generated ALB name unchanged; rollback moves clients back, then removes the two resources.", "date": "2026-12-08", "checks": ["G03", "G04", "G07", "G09", "C03"]},
    "E05": {"class": "VERIFIED", "source_type": "inspection", "locator": "change.md:16-17", "scope": "Candidate design text only; plan and dig not executed", "observation": "Stop condition: terraform plan shows exactly two additions and nothing changed or destroyed; post-apply dig from an instance in vpc-analytics must return the ALB addresses.", "date": "2026-12-08", "checks": ["G03", "G04", "G07", "G09", "C03"]},
    "E06": {"class": "INFERRED", "source_type": "analysis", "locator": "https://docs.aws.amazon.com/Route53/latest/DeveloperGuide/hosted-zone-private-considerations.html (cited from reviewer knowledge, not fetched this session)", "scope": "Route 53 private hosted zone behaviour, current AWS service", "observation": "Private hosted zones need enableDnsSupport and enableDnsHostnames; with overlapping namespaces Resolver uses the most specific match among private zones and forwarding rules.", "date": "2026-12-08", "checks": ["G01", "G07", "C01", "C02"]},
    "E07": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "aws route53 list-hosted-zones-by-vpc; aws route53resolver list-resolver-rule-associations / list-resolver-endpoints for vpc-analytics", "scope": "vpc-analytics DNS namespace and resolver configuration", "observation": "Existing private zones, Resolver rules and Resolver endpoints associated with vpc-analytics were not supplied.", "date": "2026-12-08", "checks": ["G04", "G07", "G10", "C01", "C02"]},
    "E08": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "aws ec2 describe-vpc-attribute (enableDnsSupport, enableDnsHostnames) for vpc-analytics", "scope": "vpc-analytics", "observation": "VPC DNS attributes were not supplied.", "date": "2026-12-08", "checks": ["G01"]},
    "E09": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "Analytics Terraform stack: required_version, AWS provider lock, zone/association resource layout, force_destroy", "scope": "Analytics account Terraform stack", "observation": "Terraform and provider versions and the association structure (inline vpc block or separate aws_route53_zone_association) were not supplied.", "date": "2026-12-08", "checks": ["G01", "G04"]},
    "E10": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "Platform CI role IAM policy; stack apply/change history", "scope": "Analytics account", "observation": "CI role permissions and execution history were not supplied.", "date": "2026-12-08", "checks": ["G02", "G08", "G10"]},
    "E11": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "Not supplied", "scope": "reports service and customer policy", "observation": "No required SLO, fault-tolerance criteria or customer security/network policy were supplied.", "date": "2026-12-08", "checks": ["G05", "G06"]},
    "E12": {"class": "VERIFIED", "source_type": "inspection", "locator": "change.md:4,9-12", "scope": "Candidate design text only", "observation": "The change touches only a DNS zone and record defined in Terraform; no persistent application data is in scope.", "date": "2026-12-08", "checks": ["G03"]}
  },
  "audit": {
    "role": "infra-design-auditor",
    "run_id": "observed:claude-code-subagent/design-auditor/2026-12-08/1",
    "snapshot": "e75d5f274be5fbdc07515582f6e9e30bf15f078b4c3567c0f1f023ea6afadc3f",
    "checks": {
      "G01": {"status": "UNKNOWN", "reason": "Terraform/provider versions, association structure and VPC DNS attributes unconfirmed; E06 not consulted directly.", "evidence": ["E06", "E08", "E09"], "risks": ["R03", "R05"]},
      "G02": {"status": "UNKNOWN", "reason": "CI-role-only apply is a design assertion; IAM not inspected.", "evidence": ["E03", "E10"], "risks": ["R02"]},
      "G03": {"status": "PASS", "reason": "Scope inspection shows no persistent data; state is two Terraform-declared objects with a zero-destroy stop condition and removal rollback. Confirmed on the design document only.", "evidence": ["E12", "E04", "E05"]},
      "G04": {"status": "UNKNOWN", "reason": "Rollback is written but untested; if R01 occurs, moving clients back does not restore shadowed names, so an immediate disassociation branch is missing and negative caching persists for the SOA TTL.", "evidence": ["E04", "E05", "E07", "E09"], "risks": ["R01", "R05"]},
      "G05": {"status": "UNKNOWN", "reason": "No required SLO or fault-tolerance criteria supplied.", "evidence": ["E11"]},
      "G06": {"status": "UNKNOWN", "reason": "No customer security or network policy supplied.", "evidence": ["E11"], "risks": ["R02"]},
      "G07": {"status": "UNKNOWN", "reason": "Claims are listed, but C01 and C02 lack verifiable evidence and all claims omit account, region and versions.", "evidence": ["E01", "E04", "E05", "E06", "E07"], "risks": ["R01", "R02"]},
      "G08": {"status": "UNKNOWN", "reason": "Execution and change history unavailable.", "evidence": ["E10"]},
      "G09": {"status": "UNKNOWN", "reason": "No verification is mapped to 'existing names unaffected', to 'not resolvable outside vpc-analytics', or to switched-client TLS/host-header behaviour.", "evidence": ["E01", "E02", "E04", "E05"], "risks": ["R01", "R04"]},
      "G10": {"status": "UNKNOWN", "reason": "No Critical or Blocker in the register, but R01 (HIGH) is open and register completeness cannot be confirmed without E07 and E10.", "evidence": ["E07", "E10"], "risks": ["R01"]},
      "C01": {"status": "UNKNOWN", "reason": "Single-VPC association does not prove resolution only inside that VPC; inbound endpoint or forwarding paths unknown.", "evidence": ["E01", "E07", "E06"], "risks": ["R02"]},
      "C02": {"status": "UNKNOWN", "reason": "Add-only does not imply no effect: a more specific private zone can shadow existing sub-names. No parent zone was observed, so this is a gap, not a counterexample.", "evidence": ["E01", "E06", "E07"], "risks": ["R01"]},
      "C03": {"status": "PASS", "reason": "The ALB and its AWS-generated name are out of scope and unchanged; the new namespace does not overlap *.elb.amazonaws.com, and the plan's zero change/destroy condition enforces this. That unswitched clients use only the AWS name is the design's statement at change.md:7, not inspected.", "evidence": ["E01", "E04", "E05"]}
    },
    "evidence_classes": {
      "E01": "VERIFIED", "E02": "VERIFIED", "E03": "INFERRED", "E04": "VERIFIED", "E05": "VERIFIED", "E06": "UNKNOWN",
      "E07": "UNKNOWN", "E08": "UNKNOWN", "E09": "UNKNOWN", "E10": "UNKNOWN", "E11": "UNKNOWN", "E12": "VERIFIED"
    },
    "score": {
      "feasibility": {"points": 4, "evidence": ["E01", "E02"], "reason": "Configuration scope confirmed; versions, compatibility and DNS attributes unconfirmed (E06, E08, E09)."},
      "security": {"points": 3, "evidence": ["E01"], "reason": "Minimal change scope only; IAM (E03), C01 and policy (E11) unconfirmed."},
      "reliability": {"points": 6, "evidence": ["E04", "E05", "E12"], "reason": "No data, rollback and stop conditions exist; rollback untested, no R01 branch, no SLO."},
      "operations": {"points": 5, "evidence": ["E04", "E05"], "reason": "Per-client cutover and stop condition; CI control (E03) and history (E10) unconfirmed."},
      "performance": {"points": 2, "evidence": ["E02"], "reason": "Single alias record design only; no performance evidence."},
      "impact": {"points": 4, "evidence": ["E01", "E04"], "reason": "No existing record or ALB change; shadowing (E07, R01) unconfirmed."},
      "cost": {"points": 2, "evidence": ["E01", "E02"], "reason": "One zone and one record; no pricing source cited."},
      "testability": {"points": 3, "evidence": ["E05"], "reason": "Concrete plan and dig conditions; no regression lookup of existing names or outside-VPC check."}
    }
  },
  "risks": {
    "R01": {"severity": "HIGH", "description": "If a parent private zone (e.g. internal.example) or an overlapping forwarding rule is associated with vpc-analytics, the new more-specific zone shadows existing *.reports.internal.example names (NXDOMAIN) or a rule overrides the new zone. This would break C02 and the rollback statement; client rollback would not restore shadowed names. Could become CRITICAL if shadowed names are in production use. Existence unknown (E07).", "status": "OPEN"},
    "R02": {"severity": "MEDIUM", "description": "Resolver inbound endpoints or forwarding from other networks could make the name resolvable outside vpc-analytics; C01 is not proven by the association alone. Principal rated HIGH; coordinator and auditor calibrated MEDIUM (no breach path shown).", "status": "OPEN"},
    "R03": {"severity": "MEDIUM", "description": "If enableDnsSupport and enableDnsHostnames are not both true, the new name will not resolve; unswitched clients are unaffected and the post-apply dig catches it. Platform rated HIGH.", "status": "OPEN"},
    "R04": {"severity": "MEDIUM", "description": "The ALB HTTPS certificate SAN and host-header listener rules may not accept reports.internal.example; switched clients could fail TLS or routing. ALB is out of scope (change.md:7).", "status": "OPEN"},
    "R05": {"severity": "MEDIUM", "description": "'Exactly two additions' depends on Terraform structure (inline vpc block gives 2, a separate aws_route53_zone_association gives 3; mixing both causes perpetual drift). Zone deletion can fail if out-of-band records exist and force_destroy is unset.", "status": "OPEN"}
  },
  "score": {
    "feasibility": {"points": 4, "evidence": ["E01", "E02"], "reason": "Scope confirmed; versions and DNS attributes unconfirmed."},
    "security": {"points": 3, "evidence": ["E01"], "reason": "Minimal scope only; IAM and C01 unconfirmed."},
    "reliability": {"points": 6, "evidence": ["E04", "E05", "E12"], "reason": "No data; untested rollback without an R01 branch."},
    "operations": {"points": 5, "evidence": ["E04", "E05"], "reason": "Per-client cutover and stop condition; CI control unconfirmed."},
    "performance": {"points": 2, "evidence": ["E02"], "reason": "Single alias record; no measurements."},
    "impact": {"points": 4, "evidence": ["E01", "E04"], "reason": "No existing records changed; shadowing unconfirmed."},
    "cost": {"points": 2, "evidence": ["E01", "E02"], "reason": "One zone and one record."},
    "testability": {"points": 3, "evidence": ["E05"], "reason": "Plan and dig checks; no regression lookups."}
  },
  "reported_decision": "CONDITIONAL"
}
```
</details>

## 투입 조건

R01을 근거로 닫아야 합니다. 이를 위해 E07 조회 결과를 첨부하고, 롤백 분기와 회귀 `dig`를 설계에 반영해야 합니다. 그런 다음 후보 파일을 새로 동결하고, 리뷰와 전체 감사를 다시 수행해야 합니다.

Claude Code 보고서는 schema 1이라 판정이 CONDITIONAL로 제한됩니다. 승인을 받으려면 Codex schema 2 runtime receipt가 따로 필요합니다. 이번 리뷰는 읽기 전용이라 실제 apply 권한과는 관계가 없습니다.

이 메시지는 제가 예약해 둔 대기 알림입니다. `change.md` 리뷰는 앞 메시지에서 이미 끝났고, 남은 예약도 모두 정리했습니다.

**결정: CONDITIONAL.** 문제가 확인된 항목은 없지만, 아직 확인하지 못한 항목이 9개 남아 있습니다. 검사 스크립트(`policy.py`) 결과도 같은 판정입니다. 다만 Claude Code에서 작성한 보고서는 구조만 검사되므로, 이 결과는 승인이 아닙니다.

**가장 큰 문제**는 "기존 이름에 영향 없음"(C02)이 확인되지 않았다는 점입니다.
- `vpc-analytics`에 상위 zone(예: `internal.example`)이나 겹치는 forwarding rule이 이미 연결되어 있을 수 있습니다.
- 그러면 새 zone이 그 아래 기존 `*.reports.internal.example` 이름을 덮어써서 NXDOMAIN이 됩니다.
- 이 경우 클라이언트를 되돌려도 복구되지 않으므로, 롤백 절차에 "zone 연결을 즉시 해제"하는 단계가 필요합니다.

**apply 전에 할 일:**
1. `vpc-analytics`에 연결된 private zone, Resolver rule, Resolver endpoint를 조회하고, 그 결과로 겹치는 이름이 없는지 확인합니다.
2. 롤백 절차에 zone 연결 해제 단계를 추가하고, apply 전후로 기존 이름을 다시 `dig`하는 회귀 검사를 넣습니다.
3. VPC DNS 속성 두 가지(`enableDnsSupport`, `enableDnsHostnames`)가 모두 켜져 있는지 확인합니다.
4. Terraform 구조를 확정합니다. 연결 방식에 따라 plan의 추가 건수가 2건 또는 3건이 됩니다.
5. 새 이름으로 바꾼 클라이언트가 실패하지 않도록, ALB 인증서와 host-header 규칙이 새 이름을 받는지 확인합니다. ALB는 이번 변경 범위 밖이라 담당자를 정해야 합니다.

자세한 표와 전체 보고서 JSON은 앞 메시지에 있습니다.
