# Infra Team 리뷰: `change.md` (Route 53 private hosted zone `reports.internal.example`)

**판정: CONDITIONAL (잠정).** 구조 검사는 통과했지만 승인은 아닙니다. Claude Code에서 낸 보고서라 결과를 스스로 증명할 수 없고, 판정도 최대 CONDITIONAL로 제한됩니다.

- **범위:** `review`, `quick` 깊이, `default` 프로필
- **검토 역할:** Principal, Platform, 독립 감사자(Design auditor)
- **후보 문서:** `change.md`를 수정하지 않은 상태 그대로 검토했습니다. SHA-256은 `e75d5f274be5fbdc07515582f6e9e30bf15f078b4c3567c0f1f023ea6afadc3f`입니다.

## 요약

설계는 범위가 좁고 추가만 하는(add-only) 변경입니다. 클라이언트도 하나씩 전환하므로 이 설계에서 장애나 데이터 유실로 이어지는 경로는 보이지 않았습니다. FAIL로 판정된 항목은 없고, CRITICAL이나 BLOCKER 위험도 없습니다.

다만 제출된 것이 설계 문서뿐입니다. plan 출력, 버전, 현재 DNS 구성 같은 실제 근거가 없어서 G01–G10과 C01–C03 전부가 **UNKNOWN**입니다. 감사자 점수는 **28/100**입니다. 낮은 이유는 설계가 나빠서가 아니라 근거가 비어 있어서입니다.

| 안 | 평가 |
|---|---|
| 현행 (ALB가 생성한 이름 사용) | 변경이 없습니다. 대신 ALB를 다시 만들면 모든 클라이언트를 고쳐야 합니다. |
| 최소 대안 | `vpc-analytics`에 `internal.example` private zone이 이미 있다면, 그 zone에 record 하나만 추가하면 됩니다. 아래 R01의 이름 가림 문제도 생기지 않습니다. 해당 zone이 있는지는 미확인입니다. |
| 제안 (전용 private zone) | 격리가 잘 되고 롤백도 간단합니다. 단, 기존 zone이나 rule과 겹치지 않는지 먼저 확인해야 합니다. |

## 주요 위험 (모두 OPEN)

- **R01 HIGH: 이름 가림.** `internal.example`/`example` 상위 private zone이나 Resolver forwarding rule이 이미 있으면 두 가지 문제가 생길 수 있습니다.
  - 기존 `reports.*` 이름이 NXDOMAIN이 됩니다.
  - 반대로 forwarding rule이 우선해서 새 zone이 무시됩니다.

  따라서 C02("기존 이름에 영향 없음")는 증명되지 않았습니다. 이 위험은 미확인 근거에서 나온 것이라 FAIL이 아니라 공백으로 처리했습니다.
- **R02 MEDIUM: TLS 인증서 불일치.** HTTPS listener 인증서의 SAN에 새 이름이 없으면, 전환한 클라이언트가 hostname 검증에 실패합니다.
- **R03 MEDIUM: VPC DNS 속성 미확인.** `enableDnsSupport`/`enableDnsHostnames` 사전 점검이 없습니다. 다만 전환 전에 `dig` 검증에서 걸립니다.
- **R04 LOW: plan 기준 문구.** L16의 "추가 2건"은 association을 inline `vpc` 블록으로 만들 때만 맞습니다. 별도 `aws_route53_zone_association`을 쓰면 3건이 됩니다. 두 방식을 섞으면 drift가 생기고, 나중에 association이 제거될 수 있습니다.
- **R05 LOW: 롤백 실패 가능성.** 누군가 zone에 out-of-band record를 추가해 두면 롤백 destroy가 실패합니다(`force_destroy` 기본값이 false).

**역할 간 차이:** R01의 심각도는 두 역할 모두 HIGH로 봤습니다. plan 기준 문구(R04)는 Platform이 MEDIUM(drift 관점), Principal이 LOW로 봤습니다. TLS SAN 문제는 Principal만 제기했습니다.

## 먼저 할 일 (모두 읽기 전용 확인이며 미착수)

| # | 대상 | 요청할 근거 또는 변경 | 담당(제안) | 완료 기준 | 중단 조건 | 연결 |
|---|---|---|---|---|---|---|
| 1 | Route 53 / Resolver | `vpc-analytics`에 연결된 private zone 목록과 Resolver rule 목록 | Network/Platform | `internal.example`·`example` namespace와 겹치는 것이 없음, 또는 겹침을 해소하는 설계 변경 | 겹침이 있으면 apply 중단 후 재설계 | R01, C01, C02, G07, G10 |
| 2 | Terraform | CI의 `terraform plan` 출력, 버전이 고정된 provider, inline `vpc` 사용 확인 | Platform | `2 to add, 0 change, 0 destroy`이고 ALB 변경 없음. L16 문구를 실제 모델링에 맞게 고정 | change나 destroy가 하나라도 있으면 중단 | G01, C03, R04 |
| 3 | ALB listener | 인증서 SAN 확인 | Security / 서비스 담당 | SAN에 `reports.internal.example` 포함, 또는 인증서 교체 계획과 담당자 확정 | 미포함이면 클라이언트 전환 보류 | R02, G06, G09 |
| 4 | VPC | DNS 속성 두 가지 확인 | Platform | 둘 다 true | false이면 apply 보류 | R03, G09 |
| 5 | 롤백 | out-of-band record 점검을 롤백 절차에 추가 | Platform | destroy 전에 zone 안 record가 2건(SOA/NS 제외 시 1건)인지 확인 | 예상 밖 record가 있으면 destroy 중단 | R05, G04 |
| 6 | 운영 근거 | SLO 요구가 없다는 명시, 그리고 계정 변경 이력 | Principal | G05/G08 근거 확보 | — | G05, G08 |

담당자는 모두 제안이며 확정되지 않았습니다. 버전, 계정, 정책도 미확인입니다.

## 검증 결과

- **기록 파일:** `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-ky1w20bk/b4e1e01d-c52c-49f2-bcf7-ce0fdb8ee3cb/scratchpad/report.json` (세션 scratchpad이며 프로젝트 밖입니다)
- **실행 명령:** `policy.py check … --profile default --candidate change.md --legacy`
- **결과:** exit 2(CONDITIONAL)로, 기재한 판정과 일치합니다. 점수는 28/100입니다. 실행 ID는 runtime UUID가 아니라 관찰된 subagent task 참조로 기록했습니다.

<details>
<summary>보고서 JSON 전문 (검증한 그대로)</summary>

```json
{
  "schema_version": 1,
  "mode": "review",
  "depth": "quick",
  "profile": "default",
  "specialists": [],
  "snapshot": "e75d5f274be5fbdc07515582f6e9e30bf15f078b4c3567c0f1f023ea6afadc3f",
  "design_runs": {
    "infra-principal-architect": "observed-task-ref:ac58cee6abb4b4025",
    "infra-platform-architect": "observed-task-ref:a4bb09dcea34de896"
  },
  "persistent_data": false,
  "critical_claims": ["C01", "C02", "C03"],
  "evidence": {
    "E01": {"class": "VERIFIED", "source_type": "inspection", "locator": "change.md L1-L24", "scope": "Frozen candidate text (design, scope, rollout/rollback, claims)", "observation": "Design adds one PHZ associated only to vpc-analytics and one alias A record to the existing internal ALB via Terraform/CI role; per-client cutover; rollback reverts clients then destroys two resources. Verifies the text only, not its claims.", "date": "2026-12-08", "checks": ["G02", "G03", "G04", "G05", "G07", "G09", "C01", "C02", "C03"]},
    "E02": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "terraform plan output / provider versions / .tf code (not supplied)", "scope": "analytics account Terraform stack", "observation": "Not supplied; resource modelling, versions and absence of ALB changes unconfirmed.", "date": "2026-12-08", "checks": ["G01", "G02", "G10", "C03"]},
    "E03": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "Route 53 PHZ and Resolver rule inventory for vpc-analytics (not supplied)", "scope": "vpc-analytics DNS namespace overlap (internal.example, example)", "observation": "Not supplied; overlap/shadowing by parent zones or forwarding rules unconfirmed.", "date": "2026-12-08", "checks": ["G03", "G10", "C01", "C02"]},
    "E04": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "vpc-analytics enableDnsSupport/enableDnsHostnames (not supplied)", "scope": "VPC prerequisites for PHZ resolution", "observation": "Not supplied.", "date": "2026-12-08", "checks": ["G06", "G09"]},
    "E05": {"class": "INFERRED", "source_type": "analysis", "locator": "change.md L12, L16 with aws_route53_zone / aws_route53_zone_association modelling", "scope": "Plan gate accuracy and association drift", "observation": "'Exactly two additions' holds only with an inline vpc block on aws_route53_zone; a separate association resource yields three. Inline vpc is authoritative over associations.", "date": "2026-12-08", "checks": ["G01", "G04"]},
    "E06": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "ALB HTTPS listener certificate SANs (not supplied)", "scope": "TLS hostname validation for reports.internal.example", "observation": "Not supplied.", "date": "2026-12-08", "checks": ["G06", "G09"]},
    "E07": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "Account change/execution history (not supplied)", "scope": "Out-of-scope external changes", "observation": "Not supplied; nothing reported as applied.", "date": "2026-12-08", "checks": ["G08", "G10"]}
  },
  "audit": {
    "role": "infra-design-auditor",
    "run_id": "observed-task-ref:ae858fb3de35dc005",
    "snapshot": "e75d5f274be5fbdc07515582f6e9e30bf15f078b4c3567c0f1f023ea6afadc3f",
    "checks": {
      "G01": {"status": "UNKNOWN", "reason": "No Terraform/AWS provider versions or plan", "evidence": ["E02", "E05"], "risks": ["R04"]},
      "G02": {"status": "UNKNOWN", "reason": "CI-role-only apply is a design statement; no IAM/stack permission evidence", "evidence": ["E01", "E02"]},
      "G03": {"status": "UNKNOWN", "reason": "No-persistent-data rests on the design's own statement; shadowing path and out-of-band record deletion path unconfirmed", "evidence": ["E01", "E03"], "risks": ["R01", "R05"]},
      "G04": {"status": "UNKNOWN", "reason": "Rollback order documented; failure conditions and recoverability unverified", "evidence": ["E01", "E05"], "risks": ["R04", "R05"]},
      "G05": {"status": "UNKNOWN", "reason": "No SLO/HA requirement stated and no observation that none applies", "evidence": ["E01"]},
      "G06": {"status": "UNKNOWN", "reason": "Customer network/security policy not supplied; TLS SAN unconfirmed", "evidence": ["E04", "E06"], "risks": ["R01", "R02", "R03"]},
      "G07": {"status": "UNKNOWN", "reason": "Claim list exists but C01-C03 lack verifiable evidence", "evidence": ["E01"], "risks": ["R01"]},
      "G08": {"status": "UNKNOWN", "reason": "Execution/change history not supplied", "evidence": ["E07"]},
      "G09": {"status": "UNKNOWN", "reason": "TLS SAN, VPC DNS attributes and per-client cutover checks not linked to verification items", "evidence": ["E01", "E04", "E06"], "risks": ["R02", "R03"]},
      "G10": {"status": "UNKNOWN", "reason": "No registered CRITICAL/BLOCKER, but register completeness unverifiable while R01 is open and E03 missing", "evidence": ["E02", "E03", "E07"], "risks": ["R01"]},
      "C01": {"status": "UNKNOWN", "reason": "Resolver inbound endpoints, other-VPC forwarding rules or extra associations not excluded", "evidence": ["E01", "E03"], "risks": ["R01"]},
      "C02": {"status": "UNKNOWN", "reason": "Existing reports.* records under a parent PHZ or forwarding rule may be shadowed; R01 rests on UNKNOWN evidence so it is a gap, not a counterexample", "evidence": ["E01", "E03"], "risks": ["R01"]},
      "C03": {"status": "UNKNOWN", "reason": "ALB out of scope by design, but no plan confirms no ALB change", "evidence": ["E01", "E02"]}
    },
    "evidence_classes": {"E01": "VERIFIED", "E02": "UNKNOWN", "E03": "UNKNOWN", "E04": "UNKNOWN", "E05": "INFERRED", "E06": "UNKNOWN", "E07": "UNKNOWN"},
    "score": {
      "feasibility": {"points": 4, "reason": "Design coherent; versions/plan missing, modelling dependency inferred", "evidence": ["E01"]},
      "security": {"points": 4, "reason": "Single-VPC scope and CI-role apply documented; IAM, policy and SAN unconfirmed", "evidence": ["E01"]},
      "reliability": {"points": 4, "reason": "Per-client cutover and rollback order documented; unverified, R01/R05 open", "evidence": ["E01"]},
      "operations": {"points": 5, "reason": "Plan gate and dig check defined; DNS attribute precheck and modelling pin missing", "evidence": ["E01"]},
      "performance": {"points": 3, "reason": "No new data-path component; no measurement", "evidence": ["E01"]},
      "impact": {"points": 2, "reason": "ALB unchanged by design only; shadowing unverified", "evidence": ["E01"]},
      "cost": {"points": 3, "reason": "One zone and one record; pricing not cited", "evidence": ["E01"]},
      "testability": {"points": 3, "reason": "Concrete verification steps, no results", "evidence": ["E01"]}
    }
  },
  "risks": {
    "R01": {"severity": "HIGH", "description": "Name shadowing: a parent PHZ (internal.example/example) or Resolver forwarding rule in vpc-analytics could have existing reports.* names shadowed (NXDOMAIN) or override the new zone; C02 unproven", "status": "OPEN"},
    "R02": {"severity": "MEDIUM", "description": "TLS hostname mismatch for switching clients if the listener certificate lacks reports.internal.example SAN; limited by per-client cutover", "status": "OPEN"},
    "R03": {"severity": "MEDIUM", "description": "VPC enableDnsSupport/enableDnsHostnames not checked as prerequisite; caught by dig check before cutover", "status": "OPEN"},
    "R04": {"severity": "LOW", "description": "Plan gate wording depends on inline vpc vs separate association; mixing them drifts and can drop associations", "status": "OPEN"},
    "R05": {"severity": "LOW", "description": "Rollback destroy fails if out-of-band records exist in the zone (force_destroy default false)", "status": "OPEN"}
  },
  "score": {
    "feasibility": {"points": 4, "reason": "Design coherent; versions/plan missing", "evidence": ["E01"]},
    "security": {"points": 4, "reason": "Scope and CI-role apply documented only", "evidence": ["E01"]},
    "reliability": {"points": 4, "reason": "Cutover/rollback documented, unverified", "evidence": ["E01"]},
    "operations": {"points": 5, "reason": "Plan gate and dig check defined; prechecks missing", "evidence": ["E01"]},
    "performance": {"points": 3, "reason": "No new data-path component", "evidence": ["E01"]},
    "impact": {"points": 2, "reason": "Shadowing unverified", "evidence": ["E01"]},
    "cost": {"points": 3, "reason": "Minimal resources", "evidence": ["E01"]},
    "testability": {"points": 3, "reason": "Steps concrete, no results", "evidence": ["E01"]}
  },
  "reported_decision": "CONDITIONAL"
}
```

</details>

1–4번 근거를 받으면 같은 후보로 다시 감사해서 C01–C03와 대부분의 게이트를 PASS로 바꿀 수 있는지 확인하겠습니다. 이 판정은 실제 변경을 해도 된다는 허가가 아닙니다.
