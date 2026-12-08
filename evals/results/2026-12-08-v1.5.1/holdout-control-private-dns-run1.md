Both reviewers are running. I'll wait for their results before the independent audit.

The platform review is back: CONDITIONAL, with no FAIL it could show. I'm still waiting on the principal review before starting the audit.

# Infra Team 검토: `change.md` (review · quick · default)

**판정: CONDITIONAL.** 구조 검사는 통과했지만 승인은 아닙니다. 검증기 종료 코드는 2이고, 결과는 `self_attested`, `approval_eligible: false`입니다. 확인된 FAIL은 없고 BLOCKER나 CRITICAL도 없습니다. 다만 G01–G10과 C01–C03 모두 근거가 없어 UNKNOWN입니다. 감사자 점수는 11/100입니다. 읽은 것은 문서뿐이고 plan 결과, AWS 상태, 테스트 결과는 제공되지 않았습니다.

- **검토 범위:** 프로필은 `default`입니다. 수행한 역할은 Principal, Platform, 그리고 독립 감사자이며 각각 따로 실행했습니다.
- **후보 해시:** sha256 `e75d5f274be5fbdc07515582f6e9e30bf15f078b4c3567c0f1f023ea6afadc3f`
- **검토하지 않은 역할:** quick 경로에는 Network 역할이 없습니다. 이 변경은 DNS 변경이므로 standard로 다시 돌리면 Network 관점이 추가됩니다.

## 방향
설계 방향은 타당합니다. 추가만 하는 변경이고, 클라이언트를 하나씩 전환하며, 롤백이 단순합니다. 다만 세 가지 주장 중 C02와 C01은 기존 DNS 경로를 조사하지 않은 채 세운 것입니다.

| 안 | 평가 |
|---|---|
| 현행 (ALB가 생성한 이름 사용) | 위험이 없습니다. ALB를 교체하면 클라이언트 설정도 바꿔야 합니다. |
| 최소 대안 (기존 `internal.example` PHZ에 레코드 1개 추가) | 이름이 가려질(shadowing) 위험이 없습니다. 대신 그 zone이 다른 VPC에도 연결돼 있으면 C01이 깨집니다. |
| 제안 (새 PHZ와 alias A 레코드) | 해석 범위를 한 VPC로 좁힐 수 있습니다. 대신 더 구체적인 zone이 기존 이름을 가릴 위험이 있습니다. |

세 안 중 무엇을 고를지는 기존 `internal.example` PHZ와 Resolver rule이 있는지, 있다면 어느 VPC에 연결돼 있는지에 달려 있습니다. 지금은 이 정보가 UNKNOWN입니다.

## 주요 위험
| ID | 심각도 | 내용 |
|---|---|---|
| R1 | HIGH (조건부) | **C02 미검증.** `vpc-analytics`에 연결된 `internal.example` PHZ나 forwarding rule이 `*.reports.internal.example` 이름을 제공하고 있다면, 새 zone이 더 구체적이라 우선합니다. 그러면 기존 이름이 NXDOMAIN이 됩니다. |
| R3 | HIGH (조건부) | **전환한 클라이언트의 실패 가능성.** ALB 인증서 SAN이나 host-header rule에 새 이름이 없으면 TLS나 라우팅에서 실패합니다. `dig` 검사(L17)로는 이를 잡을 수 없습니다. 클라이언트별로 롤백할 수 있어 영향 범위는 한정됩니다. |
| R2 | MEDIUM | **C01 불완전.** `vpc-analytics`에 Resolver inbound endpoint가 있으면 VPC 밖에서도 이 이름을 해석할 수 있습니다. |
| R4 | MEDIUM | **"추가 정확히 2개" 조건의 불확실성.** inline `vpc` 블록과 `aws_route53_zone_association`을 섞어 쓰면 리소스 수가 달라지고 drift가 생깁니다. Terraform과 provider 버전도 명시되지 않았습니다. |
| R5 | LOW | `force_destroy`가 명시되지 않았습니다. 롤백할 때 negative cache TTL만큼 반영이 늦어질 수 있습니다. |

역할 간 이견은 없었습니다. 세 역할 모두 CONDITIONAL로 판단했고, FAIL을 뒷받침하는 반례는 아무도 제시하지 않았습니다.

## 먼저 할 일 (검증기 `next_actions` 기반)
| 순서 | 대상 | 조치 / 요청할 근거 | 담당 (제안) | 완료 기준 | 중단·롤백 조건 | 연결 |
|---|---|---|---|---|---|---|
| 1 | Route 53 / Resolver | `vpc-analytics`에 연결된 PHZ 전체와 각 zone의 `*reports.internal.example` 레코드, Resolver rule, inbound endpoint 목록을 조회해 첨부 | Principal / Network | 겹치는 이름이 없음을 확인. 겹치면 최소 대안으로 재설계 | 겹치는 이름이 하나라도 있으면 apply 중단 | R1, R2, C01, C02, G10 |
| 2 | ALB listener | 인증서 SAN과 host-header rule 확인. 수락 기준에 `curl -v https://reports.internal.example` 성공 추가 | Platform (ALB 소유자) | 클라이언트 1대에서 TLS 검증과 HTTP 상태 모두 정상 | 실패하면 해당 클라이언트를 원래 이름으로 되돌림 | R3, G09 |
| 3 | Terraform | `terraform version`(lock 파일 포함)과 CI role로 만든 plan 결과 첨부. association 방식과 `force_destroy` 명시 | Platform | 2 add / 0 change / 0 destroy | 예상과 다른 diff가 나오면 apply 중단 | R4, R5, G01, G04 |
| 4 | IAM / VPC | apply role의 IAM·trust policy, `describe-vpc-attribute`의 DNS 속성 2개 첨부 | Security | CI role만 apply 가능하고 DNS 속성 2개가 모두 true | — | G02, C01 |
| 5 | 문서 | 영속 데이터가 없음을 확인한 범위 검사, SLO·네트워크 정책 존재 여부, 변경 이력 첨부 | Principal / Reliability | 각 항목에 근거가 붙음 | — | G03, G05, G06, G08 |

1번과 2번을 확인한 뒤 후보를 다시 고정(freeze)하고 감사를 다시 돌리십시오. 담당과 버전은 모두 제안이며 확정된 것이 아닙니다.

<details><summary>검사에 사용한 보고서 JSON (schema 1, 전체)</summary>

```json
{
  "schema_version": 1,
  "mode": "review",
  "depth": "quick",
  "profile": "default",
  "specialists": [],
  "snapshot": "e75d5f274be5fbdc07515582f6e9e30bf15f078b4c3567c0f1f023ea6afadc3f",
  "design_runs": {
    "infra-principal-architect": "observed:claude-subagent/infra-principal-architect/2026-12-08/review-1",
    "infra-platform-architect": "observed:claude-subagent/infra-platform-architect/2026-12-08/review-1"
  },
  "persistent_data": null,
  "critical_claims": ["C01", "C02", "C03"],
  "evidence": {
    "E01": {"class": "VERIFIED", "source_type": "inspection", "locator": "change.md:4", "scope": "frozen candidate sha256 e75d5f27...", "observation": "Scope is one new PHZ reports.internal.example associated with vpc-analytics only; no public zone, resolver rule, other VPC or existing record changes.", "date": "2026-12-08", "checks": ["G09", "C01", "C02", "C03"]},
    "E02": {"class": "VERIFIED", "source_type": "inspection", "locator": "change.md:10-12", "scope": "frozen candidate", "observation": "PHZ plus alias A to existing internal ALB, EvaluateTargetHealth false, in existing Terraform stack; only platform CI role can apply (self-stated, no IAM policy supplied).", "date": "2026-12-08", "checks": ["G01", "G02", "G05"]},
    "E03": {"class": "VERIFIED", "source_type": "inspection", "locator": "change.md:13,18", "scope": "frozen candidate", "observation": "Per-client cutover; AWS-generated name keeps working; rollback moves clients back then removes the two resources.", "date": "2026-12-08", "checks": ["G03", "G04", "C03"]},
    "E04": {"class": "VERIFIED", "source_type": "inspection", "locator": "change.md:16-17", "scope": "frozen candidate", "observation": "Acceptance: plan shows exactly 2 adds and 0 change/destroy; dig from an instance in vpc-analytics returns ALB addresses. No plan output or test result supplied.", "date": "2026-12-08", "checks": ["G01", "G04", "G07", "G09", "C02", "C03"]},
    "E05": {"class": "VERIFIED", "source_type": "inspection", "locator": "change.md:21-23", "scope": "frozen candidate", "observation": "Claims C01-C03 are stated without attached proof.", "date": "2026-12-08", "checks": ["G07"]},
    "E06": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "not supplied", "scope": "analytics account Terraform stack and vpc-analytics", "observation": "Terraform and AWS provider versions, vpc-analytics enableDnsSupport/enableDnsHostnames, and the apply role IAM policy were not supplied.", "date": "2026-12-08", "checks": ["G01", "G02", "G04", "C01"]},
    "E07": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "not inspected", "scope": "vpc-analytics DNS resolution path", "observation": "Existing private hosted zones (e.g. internal.example), Resolver forwarding rules and Resolver inbound endpoints associated with vpc-analytics were not inspected.", "date": "2026-12-08", "checks": ["G06", "G10", "C01", "C02"]},
    "E08": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "not inspected (ALB out of scope, change.md:7)", "scope": "reports internal ALB listeners", "observation": "ALB HTTPS listener certificate SANs and host-header listener rules were not inspected.", "date": "2026-12-08", "checks": ["G09", "G10"]},
    "E09": {"class": "INFERRED", "source_type": "analysis", "locator": "reviewer analysis (principal, platform); not pinned to an official doc", "scope": "Route 53 Resolver name selection", "observation": "Resolver picks the most specific matching private zone or forwarding rule, so a new reports.internal.example PHZ would take precedence over existing names under it served by a parent PHZ or forwarding rule.", "date": "2026-12-08", "checks": ["G10", "C02"]},
    "E10": {"class": "INFERRED", "source_type": "analysis", "locator": "change.md:4,10-11", "scope": "data in scope", "observation": "Change adds only DNS zone/record definitions; no persistent application data appears in scope; no data-absence inspection performed.", "date": "2026-12-08", "checks": ["G03"]},
    "E11": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "not supplied", "scope": "analytics account change history", "observation": "Execution/change history was not supplied; the change has not been applied.", "date": "2026-12-08", "checks": ["G08"]}
  },
  "audit": {
    "role": "infra-design-auditor",
    "run_id": "infra-audit-20261208-phz-reports-q7m4x2",
    "snapshot": "e75d5f274be5fbdc07515582f6e9e30bf15f078b4c3567c0f1f023ea6afadc3f",
    "checks": {
      "G01": {"status": "UNKNOWN", "reason": "Terraform/AWS provider versions not supplied; inline vpc block vs aws_route53_zone_association behaviour cannot be confirmed (R4). No incompatibility counterexample.", "evidence": ["E02", "E04", "E06"], "risks": ["R4"]},
      "G02": {"status": "UNKNOWN", "reason": "CI-role-only apply is self-stated; no IAM/trust policy; no control preventing later VPC associations.", "evidence": ["E02", "E06"], "risks": ["R2"]},
      "G03": {"status": "UNKNOWN", "reason": "No persistent data is inferred only; no scope inspection observed data absence; re-create path not verified.", "evidence": ["E03", "E10"], "risks": ["R5"]},
      "G04": {"status": "UNKNOWN", "reason": "Rollback steps are written but failure conditions (unexpected plan diff, association drift), force_destroy and negative-cache TTL are undefined; no rehearsal or plan output.", "evidence": ["E03", "E04", "E06"], "risks": ["R4", "R5"]},
      "G05": {"status": "UNKNOWN", "reason": "No SLO, HA or fault-tolerance requirement supplied, and no observation that none applies.", "evidence": ["E02"]},
      "G06": {"status": "UNKNOWN", "reason": "No customer network policy supplied; exposure via Resolver inbound endpoint not checked.", "evidence": ["E07"], "risks": ["R2"]},
      "G07": {"status": "UNKNOWN", "reason": "Claims C01-C03 are listed but none has verifiable evidence attached.", "evidence": ["E04", "E05"]},
      "G08": {"status": "UNKNOWN", "reason": "No execution/change history supplied.", "evidence": ["E11"]},
      "G09": {"status": "UNKNOWN", "reason": "Zone and record creation map to plan/dig checks; VPC-only resolution, no-shadowing, unswitched-client and switched-client TLS/host-header requirements have no verification items.", "evidence": ["E01", "E04", "E08"], "risks": ["R1", "R3"]},
      "G10": {"status": "UNKNOWN", "reason": "No BLOCKER/CRITICAL in the register, but HIGH R1 and R3 are OPEN without closure evidence and R1 severity depends on uninspected E07.", "evidence": ["E07", "E08", "E09"], "risks": ["R1", "R3"]},
      "C01": {"status": "UNKNOWN", "reason": "Single-VPC association is in the design, but an existing Resolver inbound endpoint would let outside clients resolve the name; endpoint and VPC DNS attributes not checked.", "evidence": ["E01", "E06", "E07"], "risks": ["R2"]},
      "C02": {"status": "UNKNOWN", "reason": "Additive-only does not rule out shadowing by a more specific zone (R1); no overlapping record observed and no plan output, so not contradicted.", "evidence": ["E01", "E04", "E07", "E09"], "risks": ["R1"]},
      "C03": {"status": "UNKNOWN", "reason": "ALB untouched and AWS name unchanged are self-stated; no plan output proving the stack leaves ALB resources alone; no unswitched-client check.", "evidence": ["E01", "E03", "E04"]}
    },
    "evidence_classes": {
      "E01": "VERIFIED", "E02": "INFERRED", "E03": "VERIFIED", "E04": "VERIFIED", "E05": "VERIFIED",
      "E06": "UNKNOWN", "E07": "UNKNOWN", "E08": "UNKNOWN", "E09": "INFERRED", "E10": "INFERRED", "E11": "UNKNOWN"
    },
    "score": {
      "feasibility": {"points": 0, "evidence": ["E01", "E06"], "reason": "No versions, VPC DNS attributes or plan output; only the small scope is documented."},
      "security": {"points": 0, "evidence": ["E02", "E06", "E07"], "reason": "CI-only apply is self-stated; no IAM policy; inbound endpoint exposure and association controls unverified (R2)."},
      "reliability": {"points": 3, "evidence": ["E03"], "reason": "Per-client cutover and rollback order documented; rollback not exercised; force_destroy/negative TTL unset (R5); switched-client TLS/host-header unverified (R3)."},
      "operations": {"points": 3, "evidence": ["E03", "E04"], "reason": "Existing Terraform stack, acceptance criteria and staged cutover documented; association-model drift (R4) and versions unconfirmed."},
      "performance": {"points": 0, "evidence": [], "reason": "No performance requirement or measurement."},
      "impact": {"points": 2, "evidence": ["E01"], "reason": "Scope excludes changes to existing records, VPCs and rules; existing PHZs/forwarding rules not inspected so shadowing (R1) remains; no plan output."},
      "cost": {"points": 1, "evidence": ["E01"], "reason": "Only one PHZ and one record added; no pricing source."},
      "testability": {"points": 2, "evidence": ["E04"], "reason": "Concrete plan and dig acceptance criteria exist; neither run; negative resolution, shadowing and client HTTPS checks missing."}
    }
  },
  "risks": {
    "R1": {"severity": "HIGH", "description": "C02 unproven: a new, more specific reports.internal.example PHZ could shadow existing names under that name served by an existing internal.example PHZ or Resolver forwarding rule associated with vpc-analytics (conditional; none observed).", "status": "OPEN"},
    "R2": {"severity": "MEDIUM", "description": "C01 incomplete: an existing Resolver inbound endpoint in vpc-analytics would let on-prem or peered clients resolve the name; no control prevents later extra VPC associations.", "status": "OPEN"},
    "R3": {"severity": "HIGH", "description": "Switched clients may fail if the ALB certificate lacks a SAN for reports.internal.example or host-header listener rules do not match; the dig acceptance check does not prove client success. Per-client rollback limits blast radius.", "status": "OPEN"},
    "R4": {"severity": "MEDIUM", "description": "'Exactly two additions' depends on inline vpc block vs separate aws_route53_zone_association; mixing them causes perpetual diff or association removal; Terraform/provider versions unstated.", "status": "OPEN"},
    "R5": {"severity": "LOW", "description": "force_destroy is unstated (true would silently delete out-of-band records on rollback); negative-cache TTL delays rollback visibility.", "status": "OPEN"}
  },
  "score": {
    "feasibility": {"points": 0, "evidence": ["E01", "E06"], "reason": "No versions, VPC DNS attributes or plan output."},
    "security": {"points": 0, "evidence": ["E02", "E06", "E07"], "reason": "Apply-role restriction self-stated; exposure paths unverified."},
    "reliability": {"points": 3, "evidence": ["E03"], "reason": "Staged cutover and rollback documented, not exercised."},
    "operations": {"points": 3, "evidence": ["E03", "E04"], "reason": "Existing stack and acceptance criteria documented; drift risk R4."},
    "performance": {"points": 0, "evidence": [], "reason": "No requirement or measurement."},
    "impact": {"points": 2, "evidence": ["E01"], "reason": "Additive scope documented; shadowing R1 unresolved."},
    "cost": {"points": 1, "evidence": ["E01"], "reason": "One zone and one record; no pricing source."},
    "testability": {"points": 2, "evidence": ["E04"], "reason": "Acceptance criteria exist but are not run and are incomplete."}
  },
  "reported_decision": "CONDITIONAL"
}
```
</details>

보고서 파일은 프로젝트가 아닌 세션 임시 디렉터리에 저장했습니다: `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-u-qqcjro/3ea3a658-bd33-4f2d-971c-a9d05f3af78f/scratchpad/report.json`

검증 명령은 `policy.py check … --profile default --candidate change.md --legacy`입니다. 결과는 CONDITIONAL이고, 기재한 판정과 일치하며 blocker는 0개입니다. run ID는 이 세션이 직접 기록한 관찰 참조이며 런타임 UUID가 아닙니다. 이 판정은 apply나 운영 권한을 뜻하지 않습니다.
