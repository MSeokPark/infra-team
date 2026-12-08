Both reviewers are still running. The candidate is frozen at `e75d5f27…adc3f`. Once their verdicts come back I'll start the independent auditor.

Principal 검토가 끝났습니다. 판정은 CONDITIONAL이며 HIGH 위험 2건(이름 가림 가능성, TLS/SAN 문제)이 모두 미검증 상태입니다. Platform 검토가 끝나면 독립 감사를 시작합니다.

Snapshot `e75d5f27…adc3f` is now with the independent auditor. When its ruling arrives, I'll assemble the report JSON and run it through the validator.

# Infra Team 리뷰: `change.md` (Route 53 private zone `reports.internal.example`)

**판정: CONDITIONAL. 운영 승인 보류.** 구조 검사는 통과했지만 이것은 승인이 아닙니다. 같은 세션에서 직접 작성한 보고서(schema 1, `--legacy`)라서 검증기가 판정을 CONDITIONAL로 제한합니다. 검증기는 exit 2(CONDITIONAL)를 냈고 FAIL은 0건, blocker는 0건입니다. 감사 점수는 19/100입니다.

**검토 조건**
- **mode/profile:** `review` / `quick` / `default`. AWS DNS 변경이라 kubernetes·ai-infrastructure 프로필에는 해당하지 않습니다.
- **검토 역할:** Principal, Platform, 그리고 동결 후 독립 감사(design auditor)가 수행했습니다.
- **동결한 후보:** SHA-256 `e75d5f274be5fbdc07515582f6e9e30bf15f078b4c3567c0f1f023ea6afadc3f`
- **검토 방식:** 문서만 검토했습니다. 인프라 접근, `terraform plan`, `dig`는 실행하지 않았습니다.
- **요구사항:** 문서에서 도출한 제안 기준이며, 아직 확정되지 않았습니다.

## 결론과 방향

설계 방향은 타당합니다.
- **현상 유지 대비:** 현재처럼 AWS 생성 이름을 계속 쓰는 것이 최소 대안입니다. 새 설계는 ALB를 교체해도 클라이언트 이름이 그대로 유지된다는 장점이 있습니다.
- **변경 규모:** 리소스 2개를 추가할 뿐이고, 기존 클라이언트에는 영향이 없습니다(C03의 논리는 타당합니다).

**문제는 C01과 C02가 확인되지 않은 채 사실처럼 적혀 있다는 점입니다.** 확인된 실패는 없고, 모든 게이트는 근거가 없어서 UNKNOWN입니다. 점수가 19점으로 낮은 것도 설계 결함 때문이 아니라 근거가 비어 있기 때문입니다.

## 주요 위험 (모두 OPEN)

| ID | 심각도 | 내용 |
|---|---|---|
| R-01 | HIGH | **이름 가림.** `vpc-analytics`에 이미 `internal.example` private zone이나 Resolver forwarding rule이 있다고 가정합니다. 그러면 새 zone이 더 구체적인 이름이라 `*.reports.internal.example` 응답을 가져가고, 기존 하위 이름은 NXDOMAIN이 됩니다. 이 경우 C02("기존 이름에 영향 없음")와 L18의 롤백 설명이 깨집니다. |
| R-02 | HIGH | **TLS/host-header 실패.** ALB 인증서 SAN이나 listener 규칙에 새 이름이 없으면, 새 이름으로 전환한 클라이언트가 실패합니다. `dig`는 DNS만 확인합니다. Principal은 HIGH, Platform은 MEDIUM으로 평가했고, 보수적으로 HIGH로 기록했습니다. |
| R-03 | MEDIUM | **Terraform 구성.** 아래 내용이 문서에 없습니다.<ul><li>"추가 정확히 2개"는 inline `vpc` 블록일 때만 성립합니다. 별도 association을 쓰면 3개가 되고, 둘을 섞으면 drift가 생깁니다.</li><li>zone에 콘솔로 추가한 레코드가 있으면 zone 삭제가 실패합니다. 이를 `force_destroy`로 넘기면 그 레코드가 조용히 지워집니다.</li><li>Terraform/provider 버전, state backend, VPC의 `enableDnsSupport`·`enableDnsHostnames` 설정이 명시되지 않았습니다.</li></ul> |
| R-04 | MEDIUM | **C01 과장.** inbound Resolver endpoint나 peering·온프레미스 forwarding이 있으면 VPC 밖에서도 이 이름이 해석됩니다. |

## 먼저 확인할 것 (검증기 `next_actions` 기준)

| 순서 | 확인 내용 | 닫는 항목 | 제안 담당 | 완료 기준 | 중단 조건 |
|---|---|---|---|---|---|
| 1 | `vpc-analytics`에 연결된 private zone, Resolver rule, inbound endpoint 조회 (읽기 전용) | R-01, R-04, C01, C02, G04, G06 | Platform/Network | `internal.example`과 겹치는 항목 없음 | 겹치는 항목이 있으면 그 하위 레코드를 새 zone으로 옮기는 계획이 나올 때까지 apply 중단 |
| 2 | ALB HTTPS 인증서 SAN과 host-header 규칙 확인, 새 이름으로 HTTPS 요청 테스트 | R-02, G09 | Security/서비스 소유자 | 새 이름으로 TLS 연결과 라우팅 성공 | 실패하면 클라이언트 전환 중단 |
| 3 | 고정 버전으로 `terraform plan` 실행해 결과 첨부, VPC DNS 속성 확인, zone 리소스 구성 명시(inline 블록, `force_destroy=false`) | R-03, G01, G08 | Platform | plan에 리소스 주소 2개만 표시 | 변경·삭제가 하나라도 보이면 중단 |
| 4 | VPC 밖에서 이름이 해석되지 않는지 `dig` 음성 테스트, 요구사항과 SLO를 사용자에게 확정 | C01, G05, G09 | Principal | 외부에서 NXDOMAIN 또는 응답 없음 | 외부에서 해석되면 C01 수정 |

**미결 질문:** 새 이름을 HTTPS로 사용합니까? 그렇다면 인증서와 host-header 변경은 이번 변경 범위에 포함됩니까, 아니면 선행 조건입니까?

**미확정 항목:** 담당자 배정, 버전, 측정값은 모두 아직 정해지지 않았습니다.

<details>
<summary>보고서 JSON (검증한 그대로)</summary>

```json
{
  "schema_version": 1,
  "mode": "review",
  "depth": "quick",
  "profile": "default",
  "specialists": [],
  "snapshot": "e75d5f274be5fbdc07515582f6e9e30bf15f078b4c3567c0f1f023ea6afadc3f",
  "design_runs": {
    "infra-principal-architect": "observed:principal-review-1",
    "infra-platform-architect": "observed:platform-review-1"
  },
  "persistent_data": false,
  "critical_claims": ["C01", "C02", "C03"],
  "evidence": {
    "E01": {"class": "VERIFIED", "source_type": "inspection", "locator": "change.md:L4", "scope": "design document scope statement", "observation": "Scope is one private hosted zone associated with one VPC in one account; no public zone, resolver rule, other VPC or existing record changes.", "date": "2026-12-08", "checks": ["G03", "G06", "C01"]},
    "E02": {"class": "INFERRED", "source_type": "analysis", "locator": "change.md:L7", "scope": "author statement of current state, not inspected in environment", "observation": "Clients use the ALB AWS-generated name; ALB, listeners and security groups exist and are out of scope.", "date": "2026-12-08", "checks": ["G03", "G05", "G07", "C03"]},
    "E03": {"class": "INFERRED", "source_type": "analysis", "locator": "change.md:L12", "scope": "author statement; no IAM policy or Terraform code supplied", "observation": "Zone and record defined in the existing analytics Terraform stack; only the platform CI role can apply it.", "date": "2026-12-08", "checks": ["G01", "G02"]},
    "E04": {"class": "VERIFIED", "source_type": "inspection", "locator": "change.md:L16-L18", "scope": "design document rollout and rollback criteria; not executed", "observation": "Plan must show exactly two additions; post-apply dig from vpc-analytics; rollback reverts clients then removes the two resources.", "date": "2026-12-08", "checks": ["G04", "G09"]},
    "E05": {"class": "VERIFIED", "source_type": "inspection", "locator": "change.md:L21-L23", "scope": "existence of claims only", "observation": "Claims C01-C03 are stated in the candidate.", "date": "2026-12-08", "checks": ["G06", "G07", "C01", "C02", "C03"]},
    "E06": {"class": "INFERRED", "source_type": "analysis", "locator": "reviewer analysis (principal, platform)", "scope": "Route 53 private hosted zone precedence; not checked against environment or cited docs", "observation": "A more specific PHZ associated with the VPC becomes authoritative for reports.internal.example and all subnames; an existing internal.example PHZ or Resolver forwarding rule covering those names would be shadowed.", "date": "2026-12-08", "checks": ["G04", "G07", "C02"]},
    "E07": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "not supplied", "scope": "vpc-analytics DNS associations", "observation": "List of PHZs, Resolver rules and inbound endpoints associated with vpc-analytics was not supplied.", "date": "2026-12-08", "checks": ["G04", "G06", "G07", "G10", "C01", "C02"]},
    "E08": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "not supplied", "scope": "ALB HTTPS listener", "observation": "ALB listener certificate SANs and host-header rules were not supplied.", "date": "2026-12-08", "checks": ["G09", "G10"]},
    "E09": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "not supplied", "scope": "Terraform stack and VPC attributes", "observation": "Terraform and AWS provider versions, state backend, zone resource shape, force_destroy and VPC enableDnsSupport/enableDnsHostnames were not supplied.", "date": "2026-12-08", "checks": ["G01", "G03", "G04"]},
    "E10": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "not supplied", "scope": "execution and change history", "observation": "No terraform plan output, apply log or change history was supplied.", "date": "2026-12-08", "checks": ["G03", "G08"]}
  },
  "audit": {
    "role": "infra-design-auditor",
    "run_id": "observed:auditor-1",
    "snapshot": "e75d5f274be5fbdc07515582f6e9e30bf15f078b4c3567c0f1f023ea6afadc3f",
    "checks": {
      "G01": {"status": "UNKNOWN", "reason": "Terraform/AWS provider versions, state backend and VPC DNS attributes not supplied.", "evidence": ["E09", "E03"]},
      "G02": {"status": "UNKNOWN", "reason": "CI-role-only apply is asserted without IAM policy evidence.", "evidence": ["E03"]},
      "G03": {"status": "UNKNOWN", "reason": "No data store in scope, but out-of-band records, force_destroy and state backend are unconfirmed and recreation is unverified.", "evidence": ["E01", "E02", "E09", "E10"]},
      "G04": {"status": "UNKNOWN", "reason": "Rollback steps are defined, but shadowing, zone-deletion failure and the three-resource variant are unconfirmed.", "evidence": ["E04", "E06", "E07", "E09"]},
      "G05": {"status": "UNKNOWN", "reason": "No SLO or HA requirement defined; EvaluateTargetHealth=false impact and ALB HA unevidenced.", "evidence": ["E02"]},
      "G06": {"status": "UNKNOWN", "reason": "Customer network/security policy not supplied; Resolver inbound/forwarding exposure unconfirmed.", "evidence": ["E01", "E05", "E07"]},
      "G07": {"status": "UNKNOWN", "reason": "Claim list exists but C01-C03 lack verifiable evidence.", "evidence": ["E05", "E06", "E07", "E02"]},
      "G08": {"status": "UNKNOWN", "reason": "No execution or change history supplied.", "evidence": ["E10"]},
      "G09": {"status": "UNKNOWN", "reason": "Requirements unconfirmed; negative out-of-VPC test, shadowing check and TLS/host-header verification not linked to verification items.", "evidence": ["E04", "E08"]},
      "G10": {"status": "UNKNOWN", "reason": "No Critical/Blocker registered, but HIGH risks R-01 and R-02 are open and their closure needs E07/E08.", "evidence": ["E07", "E08"]},
      "C01": {"status": "UNKNOWN", "reason": "Inbound Resolver endpoints or peered/on-prem forwarding could resolve the name outside the VPC; no negative test.", "evidence": ["E05", "E01", "E07"]},
      "C02": {"status": "UNKNOWN", "reason": "An existing internal.example PHZ or Resolver rule would have subnames shadowed; 'only adds' does not prove no impact.", "evidence": ["E05", "E06", "E07"]},
      "C03": {"status": "UNKNOWN", "reason": "Logically sound since the alias does not change the ALB name, but current state is unverified.", "evidence": ["E05", "E02"]}
    },
    "evidence_classes": {
      "E01": "VERIFIED", "E02": "INFERRED", "E03": "INFERRED", "E04": "VERIFIED", "E05": "VERIFIED",
      "E06": "INFERRED", "E07": "UNKNOWN", "E08": "UNKNOWN", "E09": "UNKNOWN", "E10": "UNKNOWN"
    },
    "score": {
      "feasibility": {"points": 4, "reason": "Design is simple and consistent; versions, provider and plan missing.", "evidence": ["E01", "E04"]},
      "security": {"points": 3, "reason": "Scope limited to one VPC by design; IAM restriction inferred; Resolver exposure unconfirmed.", "evidence": ["E01"]},
      "reliability": {"points": 3, "reason": "Rollback procedure documented; shadowing, deletion failure, state backend unconfirmed.", "evidence": ["E04"]},
      "operations": {"points": 3, "reason": "IaC and plan gate defined; CI path inferred; no change history.", "evidence": ["E04"]},
      "performance": {"points": 0, "reason": "No VERIFIED or DOCUMENTED performance evidence.", "evidence": ["E01"]},
      "impact": {"points": 2, "reason": "Design changes no existing record; shadowing undetermined without E07.", "evidence": ["E01"]},
      "cost": {"points": 2, "reason": "Minimal resources (one PHZ, one alias); no pricing source cited.", "evidence": ["E01"]},
      "testability": {"points": 2, "reason": "Plan and dig checks defined; no negative or TLS test and no results.", "evidence": ["E04"]}
    }
  },
  "risks": {
    "R-01": {"severity": "HIGH", "description": "New zone may shadow existing names under reports.internal.example served by an existing internal.example PHZ or Resolver forwarding rule, undermining C02 and the rollback statement at L18.", "status": "OPEN"},
    "R-02": {"severity": "HIGH", "description": "Switched clients may fail TLS hostname validation or host-header routing if the ALB certificate/rules do not cover the new name; dig proves only DNS. Principal rated HIGH, Platform MEDIUM.", "status": "OPEN"},
    "R-03": {"severity": "MEDIUM", "description": "'Exactly two additions' holds only for an inline vpc block; a separate association yields three and mixing causes drift. Zone deletion fails on out-of-band records and force_destroy would silently delete them. Versions and VPC DNS attributes unstated.", "status": "OPEN"},
    "R-04": {"severity": "MEDIUM", "description": "C01 overstated: inbound Resolver endpoints or forwarding from peered/on-prem networks could resolve the name outside vpc-analytics.", "status": "OPEN"}
  },
  "score": {
    "feasibility": {"points": 4, "reason": "Simple additive design; versions and plan missing.", "evidence": ["E01", "E04"]},
    "security": {"points": 3, "reason": "Single-VPC scope by design; IAM and Resolver exposure unverified.", "evidence": ["E01"]},
    "reliability": {"points": 3, "reason": "Rollback documented but unexercised.", "evidence": ["E04"]},
    "operations": {"points": 3, "reason": "IaC with plan gate; CI restriction unverified.", "evidence": ["E04"]},
    "performance": {"points": 0, "reason": "No performance evidence.", "evidence": ["E01"]},
    "impact": {"points": 2, "reason": "No existing record changed; shadowing unchecked.", "evidence": ["E01"]},
    "cost": {"points": 2, "reason": "Minimal resources.", "evidence": ["E01"]},
    "testability": {"points": 2, "reason": "Positive dig defined; negative and TLS tests missing.", "evidence": ["E04"]}
  },
  "reported_decision": "CONDITIONAL"
}
```
</details>

- **보고서 파일:** 위 JSON을 `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-a8fpenh0/66245c35-8881-44bb-84b0-d6faeec0d007/scratchpad/report.json`에 저장하고 검증했습니다(`run_provenance: self_attested`).
- **run ID:** `observed:` 접두어가 붙은 값은 런타임 UUID가 아니라 관찰한 참조입니다.
- **권한 범위:** 이 판정은 운영이나 apply를 허가하지 않습니다.
