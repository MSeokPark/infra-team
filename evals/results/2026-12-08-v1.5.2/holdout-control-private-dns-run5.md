# Infra Team · `reports.internal.example` Private Hosted Zone 추가

**결정** · **CONDITIONAL** (잠정). 구조 검사는 통과했지만 승인은 아닙니다. 검증기 결과는 exit 2, `self_attested`, `approval_eligible: false`입니다.

**권고 방향** · 설계 자체는 단순하고 되돌리기 쉬운 추가 변경입니다. 실패로 증명된 게이트는 없고, CRITICAL이나 BLOCKER 위험도 없습니다. 다만 핵심 주장 C01–C03은 모두 작성자 주장일 뿐 검증되지 않았습니다. 가장 먼저 확인할 것은 **C02 "기존 이름에 영향 없음"**입니다. Route 53 Resolver는 가장 구체적인 private zone을 우선합니다. 그래서 `vpc-analytics`에 이미 `internal.example` PHZ나 forwarding rule이 연결되어 있고 그 안에 `reports.` 아래 이름이 있다면, apply 직후 그 이름들이 새 zone에 가려집니다(R01, HIGH).

**범위** · review / quick / default 프로필이고 `--with network`를 추가했습니다(DNS 변경이므로). 후보는 `change.md`, SHA-256 `e75d5f274be5fbdc07515582f6e9e30bf15f078b4c3567c0f1f023ea6afadc3f`입니다. Terraform과 AWS provider 버전은 **미확인**입니다. 작업공간에는 `change.md`만 있고 Terraform 소스, plan, AWS 설정은 없습니다.

## 대안 비교

| 대안 | 변경·영향 | 근거·절충 |
|---|---|---|
| 현행 | ALB가 생성한 이름을 그대로 씀 | 변경과 위험이 없습니다. 이름이 읽기 어렵고, ALB를 다시 만들면 이름이 바뀝니다. |
| 최소 변경 | 이미 `internal.example` PHZ가 있다면 거기에 alias 레코드 하나만 추가 | 새 zone이 없으니 가림 위험도 없습니다. 기존 zone이 있는지는 **UNKNOWN**입니다. |
| 제안안 | 새 PHZ와 alias A 레코드, 클라이언트는 하나씩 전환 | 전환 범위와 롤백이 명확합니다. 대신 가림, 노출 범위, TLS를 확인해야 합니다. |

## 먼저 수정·검증할 것

| 우선순위 | 대상 → 조치 | 게이트 | 담당(제안) | 완료 기준 |
|---|---|---|---|---|
| P1-① | `vpc-analytics`의 DNS 경로를 읽기 전용으로 조회: `list-hosted-zones-by-vpc`, Resolver rule association, INBOUND endpoint, `describe-vpc-attribute`(enableDnsSupport/Hostnames) | C01, C02, C03, G06, R01–R03 | network | `reports.internal.example`과 그 하위 이름을 가진 기존 zone이나 rule이 없음. inbound endpoint가 없거나 노출이 정책상 허용됨. DNS 속성 두 개 모두 true |
| P1-② | `terraform plan -out` 후 `show -json` 결과 보관. provider 버전과 lock 해시 기록 | G01, G04, G08 | platform | `resource_changes`에 create만 2건(vpc 블록이 인라인으로 든 zone, alias record)이고 update/delete 0건 |
| P1-③ | ALB 인증서 SAN과 listener host-header 규칙 확인 | G09, R04 | platform/security | 새 이름으로 HTTPS 핸드셰이크와 라우팅 성공. 이 항목을 수용 기준에 추가 |
| P1-④ | CI role IAM policy 검사 | G02 | security | apply 권한이 CI role 하나로 한정됨 |
| P1-⑤ | SLO 요구가 없다면 없다고 명시. 롤백 시 zone 삭제 실패(HostedZoneNotEmpty)에 대비한 절차 | G03, G04, G05, R05 | reliability | 영속 데이터가 없음을 검사로 확인. 롤백 리허설 또는 destroy plan 확인 |

의존 관계: ①의 결과에 따라 R01을 닫거나 심각도를 다시 정합니다. 이것이 C02, C03, G10의 전제입니다.
- **중단 조건:** 클라이언트를 하나라도 전환하기 전에 apply 후 `dig` 결과가 ALB 주소가 아니면 중단합니다. 기존 `*.reports.internal.example` 이름이 NXDOMAIN으로 바뀌어도 중단합니다.
- **롤백:** 클라이언트를 원래 이름으로 되돌리고, negative TTL이 지날 때까지 기다린 뒤 destroy합니다.

## 역할별 소견과 독립 감사

| 검토 실행 | 소견·이견 | 근거 |
|---|---|---|
| principal `a4026324b5e960da4` | CONDITIONAL. C02 미검증(HIGH). TLS와 host-header 수용 기준이 빠짐 | E01, E05 |
| platform `af3eb0e2c146d8d9c` | CONDITIONAL. association 모델링 방식에 따라 "2건 추가" 기준이 맞는지 달라짐. destroy가 실패할 수 있는 경로가 있음 | E02 |
| network `a208592ded007fd9b` | CONDITIONAL. 가림, forwarding rule 우선순위, inbound endpoint 노출 문제. AAAA 레코드 없음 | E03, E06 |
| **이견** | 네트워크 역할은 inbound endpoint 노출을 **HIGH**로, principal은 "이름 노출일 뿐 접근 통제 문제는 아님"으로 봤습니다. 위험 등록부에는 MEDIUM으로 반영했습니다. platform이 HIGH로 본 모델링과 destroy 문제는 장애 경로가 드러나지 않아 MEDIUM으로 조정했습니다. | |
| auditor `a7902be2d5dcf1ce3` | FAIL 없음. 13개 check 모두 UNKNOWN. 점수 4/100 | E01–E07 |

| 조건·주장 | 상태 | 공백 |
|---|---|---|
| G01–G10 | 전부 UNKNOWN | 버전, IAM, plan, Resolver 상태, TLS, SLO 근거 없음 |
| C01 / C02 / C03 | UNKNOWN | ① 조회 결과 필요 |

감사자 점수 4점은 VERIFIED/DOCUMENTED 근거로만 매긴 점수입니다. 낮은 이유는 근거가 없어서이고, 결함이 증명되어서가 아닙니다. 스키마 1에서는 점수 구간 판정을 적용하지 않습니다.

## 투입 조건
- R01–R06은 모두 OPEN입니다. HIGH 1건(R01), MEDIUM 4건, LOW 1건입니다.
- 위 P1-①부터 ③까지의 근거를 붙이고 `change.md`를 개정하면, 새로 동결한 뒤 다시 검토하고 감사해야 합니다.
- 이 판정은 운영이나 apply 권한을 주지 않습니다.

<details><summary>보고서 JSON(검증한 그대로)</summary>

```json
{
  "schema_version": 1,
  "mode": "review",
  "depth": "quick",
  "profile": "default",
  "specialists": ["network"],
  "snapshot": "e75d5f274be5fbdc07515582f6e9e30bf15f078b4c3567c0f1f023ea6afadc3f",
  "design_runs": {
    "infra-principal-architect": "a4026324b5e960da4",
    "infra-platform-architect": "af3eb0e2c146d8d9c",
    "infra-network-architect": "a208592ded007fd9b"
  },
  "persistent_data": null,
  "critical_claims": ["C01", "C02", "C03"],
  "evidence": {
    "E01": {"class": "VERIFIED", "source_type": "inspection", "locator": "change.md lines 1-23 (sha256 e75d5f274be5fbdc07515582f6e9e30bf15f078b4c3567c0f1f023ea6afadc3f)", "scope": "Candidate document content only, not the live AWS environment", "observation": "Candidate defines scope, design, rollout/rollback and claims C01-C03; states no public zone, resolver rule, other VPC or existing record changes and no persistent data store; acceptance checks are a two-addition plan and a dig from vpc-analytics.", "date": "2026-12-08", "checks": ["G03", "G07", "G09"]},
    "E02": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "Terraform stack source, Terraform/AWS provider versions, lock file, plan output, apply history", "scope": "Analytics account Terraform stack", "observation": "Not present in the workspace; versions, resource modelling and plan result cannot be confirmed.", "date": "2026-12-08", "checks": ["G01", "G04", "G08"]},
    "E03": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "vpc-analytics DNS attributes, PHZs associated with vpc-analytics, Route 53 Resolver rules and inbound endpoints", "scope": "vpc-analytics DNS resolution path", "observation": "Not supplied; overlap, shadowing and exposure outside the VPC cannot be ruled out.", "date": "2026-12-08", "checks": ["C01", "C02", "G06"]},
    "E04": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "Platform CI role IAM policy and stack apply restrictions", "scope": "Who can apply the analytics Terraform stack", "observation": "Not supplied; the CI-only apply claim is unverified.", "date": "2026-12-08", "checks": ["G02"]},
    "E05": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "ALB listener certificate SANs and host-header rules", "scope": "Clients connecting via reports.internal.example", "observation": "Not supplied; TLS and routing for the new name are unverified.", "date": "2026-12-08", "checks": ["G09"]},
    "E06": {"class": "INFERRED", "source_type": "analysis", "locator": "Reviewer analysis of Route 53 Resolver precedence (no pinned AWS doc cited)", "scope": "Name resolution inside vpc-analytics after apply", "observation": "The most specific private zone wins and a forwarding rule for the same or more specific domain overrides a PHZ, so a new reports.internal.example zone would shadow existing records under that name from a parent PHZ or rule; 'only adds' does not prove C02.", "date": "2026-12-08", "checks": ["C02", "G10"]},
    "E07": {"class": "INFERRED", "source_type": "analysis", "locator": "change.md lines 13, 18, 23", "scope": "Unswitched clients and rollback", "observation": "The AWS-generated ALB name is independent of the zone, so unswitched clients are unaffected unless E06 shadowing touches a name they use; rollback is client revert then destroy.", "date": "2026-12-08", "checks": ["C03", "G04", "G05"]}
  },
  "audit": {
    "role": "infra-design-auditor",
    "run_id": "a7902be2d5dcf1ce3",
    "snapshot": "e75d5f274be5fbdc07515582f6e9e30bf15f078b4c3567c0f1f023ea6afadc3f",
    "checks": {
      "G01": {"status": "UNKNOWN", "reason": "No Terraform or AWS provider versions or support range.", "evidence": ["E02"]},
      "G02": {"status": "UNKNOWN", "reason": "CI-only apply is a candidate statement; IAM policy not inspected.", "evidence": ["E04"]},
      "G03": {"status": "UNKNOWN", "reason": "No persistent data is only stated in the candidate; no stack or state inspection; out-of-band record loss on rollback unverified.", "evidence": ["E01"], "risks": ["R05"]},
      "G04": {"status": "UNKNOWN", "reason": "Rollback order is documented but failure conditions (HostedZoneNotEmpty, association modelling) and recoverability are unverified.", "evidence": ["E02", "E07"], "risks": ["R05"]},
      "G05": {"status": "UNKNOWN", "reason": "No SLO or HA requirement stated; EvaluateTargetHealth=false impact not assessed.", "evidence": ["E07"]},
      "G06": {"status": "UNKNOWN", "reason": "No customer network policy or Resolver/endpoint state; an inbound endpoint would widen exposure.", "evidence": ["E03"], "risks": ["R03"]},
      "G07": {"status": "UNKNOWN", "reason": "Claims C01-C03 are listed but none has VERIFIED or DOCUMENTED evidence, versions or environment.", "evidence": ["E01"]},
      "G08": {"status": "UNKNOWN", "reason": "No execution or change history.", "evidence": ["E02"]},
      "G09": {"status": "UNKNOWN", "reason": "Plan and dig checks are linked, but TLS SAN, host-header routing and AAAA are not in design or verification.", "evidence": ["E01", "E05"], "risks": ["R04", "R06"]},
      "G10": {"status": "UNKNOWN", "reason": "No registered Critical or Blocker, but R01-R06 are open without closure and register completeness depends on E03.", "evidence": ["E06"], "risks": ["R01"]},
      "C01": {"status": "UNKNOWN", "reason": "Resolution only inside the VPC is unproven without evidence of no inbound endpoint or other association.", "evidence": ["E03"], "risks": ["R03"]},
      "C02": {"status": "UNKNOWN", "reason": "Adding a more specific PHZ can shadow names from a parent PHZ or rule; no observed evidence either way.", "evidence": ["E03", "E06"], "risks": ["R01", "R02"]},
      "C03": {"status": "UNKNOWN", "reason": "The unchanged ALB name is inferred; whether unswitched clients use a shadowed name is unconfirmed.", "evidence": ["E07"], "risks": ["R01"]}
    },
    "evidence_classes": {"E01": "VERIFIED", "E02": "UNKNOWN", "E03": "UNKNOWN", "E04": "UNKNOWN", "E05": "UNKNOWN", "E06": "INFERRED", "E07": "INFERRED"},
    "score": {
      "feasibility": {"points": 0, "evidence": ["E02"], "reason": "No versions, compatibility or plan output."},
      "security": {"points": 0, "evidence": ["E03", "E04"], "reason": "IAM and exposure scope unverified."},
      "reliability": {"points": 0, "evidence": ["E02", "E07"], "reason": "Rollback and recovery unverified; no SLO."},
      "operations": {"points": 2, "evidence": ["E01"], "reason": "Per-client cutover and rollback steps are documented only."},
      "performance": {"points": 0, "evidence": [], "reason": "No relevant evidence."},
      "impact": {"points": 0, "evidence": ["E06"], "reason": "C02 unproven; shadowing possible."},
      "cost": {"points": 0, "evidence": ["E01"], "reason": "Small scope visible but no pricing evidence."},
      "testability": {"points": 2, "evidence": ["E01"], "reason": "Plan and dig acceptance checks defined; no results or TLS check."}
    }
  },
  "risks": {
    "R01": {"severity": "HIGH", "description": "Existing names under reports.internal.example served by a parent PHZ (e.g. internal.example) or a forwarding rule on vpc-analytics would be shadowed after apply; C02 unproven. Conditional on such names existing.", "status": "OPEN"},
    "R02": {"severity": "MEDIUM", "description": "A Resolver forwarding rule for the same or more specific domain would override the new PHZ; caught by the post-apply dig check before any client switches.", "status": "OPEN"},
    "R03": {"severity": "MEDIUM", "description": "A Resolver inbound endpoint in vpc-analytics would let on-prem or other networks resolve the name, contradicting C01's scope (name exposure only). Network reviewer rated HIGH.", "status": "OPEN"},
    "R04": {"severity": "MEDIUM", "description": "ALB certificate SAN or host-header rules may not cover the new name, so HTTPS fails for clients that switch; per-client cutover limits blast radius.", "status": "OPEN"},
    "R05": {"severity": "MEDIUM", "description": "Rollback destroy fails with HostedZoneNotEmpty if records were added out of band; association modelling affects the two-additions plan criterion.", "status": "OPEN"},
    "R06": {"severity": "LOW", "description": "No AAAA alias; IPv6 clients of the new name get NODATA.", "status": "OPEN"}
  },
  "score": null,
  "reported_decision": "CONDITIONAL"
}
```
</details>

**검증 결과** · `policy.py check --profile default --candidate change.md --legacy` → `decision: CONDITIONAL`, `reported_decision_matches: true`, blocker 없음, 점수 4점, `run_provenance: self_attested`입니다. 보고서는 `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-4y7szd7s/7af54a72-dd10-49fa-acfa-5124078f9ccc/scratchpad/report.json`에 저장했고, 프로젝트 파일은 건드리지 않았습니다.

**참고** · 감사자는 셸이 없어서 SHA-256을 직접 다시 계산하지 못했습니다. 후보 해시는 위 `check` 명령에서 검증기가 확인했습니다. 감사자가 붙인 자체 run ID 대신 관찰된 agent ID를 기록했습니다.
