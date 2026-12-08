# Infra Team · `reports.internal.example` 프라이빗 DNS 추가

**결정: CONDITIONAL (잠정).** 구조 검사는 통과했지만 승인은 아닙니다. 검증기 판정이 자체 증명(self-attested) 상태라 운영 승인은 보류합니다.

**권고:** 설계 방향은 맞습니다. 추가만 하는 변경이라 영향 범위가 좁고, 기존 ALB 이름도 계속 동작합니다. 다만 apply 전에 두 가지를 먼저 확인해야 합니다.
- **기존 이름이 가려지는지(R1):** C02 "기존 이름에 영향 없음"은 근거보다 강한 주장입니다. 범위가 더 구체적인 새 zone이 기존 상위 zone이나 Resolver rule의 이름을 가릴 수 있습니다.
- **인증서 이름(R2):** 클라이언트가 HTTPS로 접속한다면, 이름을 바꾼 클라이언트는 ALB 인증서에 `reports.internal.example`이 없을 때 TLS 이름 불일치로 실패합니다.

**범위:** review / quick / default 프로필 / 후보 SHA-256 `e75d5f274be5fbdc07515582f6e9e30bf15f078b4c3567c0f1f023ea6afadc3f`
- Terraform·AWS provider 버전, 계정, plan 출력은 제공되지 않았습니다.
- quick 경로라 Principal과 Platform만 검토했습니다. DNS 영역인 Network 역할은 빠졌으므로 standard 깊이에서 다시 보길 권합니다.

## 대안 비교

| 대안 | 변경·영향 | 근거·절충 |
|---|---|---|
| 현행(AWS 생성 이름) | 변경 없음 | 위험 0. 이름이 길고 ALB를 교체하면 바뀝니다 |
| 최소 변경 | 이미 `vpc-analytics`에 `internal.example` zone이 있다면, 거기에 레코드 하나만 추가 | zone 비용과 가려짐 위험이 없습니다. 기존 zone이 있는지는 미확인입니다 |
| 제안안 | 새 private zone, VPC 연결, alias 레코드 하나 | 고정 이름과 단순한 롤백이 장점입니다. 단 R1, R2를 해소해야 합니다 |

## 먼저 수정·확인할 것

| 우선 | 대상·조치 | 게이트 | 담당(제안) | 완료 기준 |
|---|---|---|---|---|
| P1 | `vpc-analytics`에 연결된 zone과 Resolver rule 조회(`route53 list-hosted-zones-by-vpc`, `route53resolver list-resolver-rule-associations`), DNS 속성 확인(`ec2 describe-vpc-attribute`) | C02, G01 / R1, R6 | Network·Platform | `reports.internal.example` 아래 이름을 가진 기존 zone이나 rule이 없고, DNS 지원 속성이 둘 다 true임을 기록 |
| P1 | HTTPS 사용 여부와 ALB 인증서 SAN 확인. 필요하면 인증서 발급 주체와 CA 결정 | G06, G09 / R2 | Security | SAN에 새 이름이 들어 있거나, 클라이언트가 HTTPS를 쓰지 않는다는 근거 |
| P1 | VPC 연결 방식 명시(inline `vpc` 블록 하나, 별도 association 리소스 없음). CI에서 `terraform plan -out` 생성 | G04, G07 / R3 | Platform | plan 결과가 `2 to add, 0 to change, 0 to destroy` |
| P1 | 검증 시험 추가: 다른 VPC에서 이름이 풀리지 않는지(C01), 기존 이름이 그대로 풀리는지 회귀 dig(C02) | G09, C01 / R4 | Reliability | apply 직후 세 가지 dig 결과를 로그로 남김 |
| P1 | apply 실패 시 중단 조건 정의 | G04 / R4 | Reliability | 긍정 dig가 실패하거나 회귀 dig가 바뀌면 클라이언트 전환을 중단하고 두 리소스를 destroy |
| P1 | Terraform state backend, 잠금, 버전 관리와 CI role IAM 정책 근거 첨부 | G02, G03 / R5 | Platform·Security | 정책 문서와 backend 설정 위치를 기록 |

**참고:** 승인 전 기존 zone 목록을 확인하는 단계가 첫 작업입니다. 기존 `internal.example` zone이 있으면 최소 변경안이 더 나을 수 있습니다.

## 역할별 소견과 독립 감사

| 검토자 | 소견 |
|---|---|
| Principal (`a014690364a608ed5`) | CONDITIONAL. C02는 근거 없는 과대 주장이고 TLS 문제가 빠졌다고 봤습니다. 대안 비교도 없습니다 |
| Platform (`a84695899198d8665`) | CONDITIONAL. "정확히 2개 추가"는 VPC 연결을 어떻게 모델링하느냐에 달려 있고, 검증은 긍정 경로 하나뿐이라고 봤습니다 |
| Auditor (`a1b95b24413662e24`) | FAIL 없이 G01–G10과 C01–C03 모두 UNKNOWN. 점수 1/100 |

감사자 점수가 낮은 이유는 설계가 틀려서가 아닙니다. 실제 환경을 관찰한 근거가 하나도 없기 때문입니다. 스키마 2 기준이었다면 75점 미만이라 반려 구간입니다.

감사자가 추가로 지적한 위험은 R5–R8입니다.
- Terraform state 복구 경로 없음(R5)
- VPC DNS 속성 미확인(R6)
- AAAA alias 없음(R7)
- 나중에 다른 VPC가 연결돼도 감지할 수단 없음(R8)

BLOCKER와 CRITICAL은 없습니다. 열린 HIGH 위험은 R1과 R2이며, 둘 다 위험이 실재하는지 확인되지 않아 FAIL이 아닌 UNKNOWN입니다.

<details><summary>Report JSON (검증 대상 원문)</summary>

```json
{
  "schema_version": 1,
  "mode": "review",
  "depth": "quick",
  "profile": "default",
  "specialists": [],
  "snapshot": "e75d5f274be5fbdc07515582f6e9e30bf15f078b4c3567c0f1f023ea6afadc3f",
  "design_runs": {
    "infra-principal-architect": "a014690364a608ed5",
    "infra-platform-architect": "a84695899198d8665"
  },
  "persistent_data": null,
  "critical_claims": ["C01", "C02", "C03"],
  "evidence": {
    "E01": {"class": "INFERRED", "source_type": "analysis", "locator": "change.md:4,10", "scope": "Design intent: one private zone associated only with vpc-analytics", "observation": "Scope declared; no plan or association list observed", "date": "2026-12-08", "checks": ["G03", "C01"]},
    "E02": {"class": "INFERRED", "source_type": "analysis", "locator": "change.md:11", "scope": "Alias A record to existing internal ALB, EvaluateTargetHealth=false", "observation": "Record defined as intent only; no HCL or plan", "date": "2026-12-08", "checks": ["G03", "G05"]},
    "E03": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "change.md:12", "scope": "Terraform stack apply permissions", "observation": "Claim that only the platform CI role can apply; no IAM or state-backend policy supplied", "date": "2026-12-08", "checks": ["G02"]},
    "E04": {"class": "INFERRED", "source_type": "analysis", "locator": "change.md:13,23", "scope": "AWS-generated ALB DNS name unchanged; per-client switch", "observation": "Plausible inference, no version-pinned official citation", "date": "2026-12-08", "checks": ["C03"]},
    "E05": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "change.md:16-18", "scope": "Plan expectation, post-apply dig, rollback order", "observation": "Steps planned but not executed; no logs or results", "date": "2026-12-08", "checks": ["G04", "G07", "G09", "C01"]},
    "E06": {"class": "VERIFIED", "source_type": "inspection", "locator": "change.md:20-23", "scope": "Claims list C01-C03 in candidate", "observation": "File read; claims list present (content of claims not verified)", "date": "2026-12-08", "checks": ["G07"]},
    "E07": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "not supplied", "scope": "Terraform/AWS provider versions, account ID, plan output, execution history", "observation": "Not supplied", "date": "2026-12-08", "checks": ["G01", "G02", "G03", "G08"]},
    "E08": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "not supplied", "scope": "Private zones and Resolver rules associated with vpc-analytics; enableDnsSupport/enableDnsHostnames", "observation": "Not inventoried", "date": "2026-12-08", "checks": ["G01", "C02"]},
    "E09": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "not supplied", "scope": "Client protocol (HTTPS) and ALB certificate SAN for reports.internal.example", "observation": "Not stated", "date": "2026-12-08", "checks": ["G06", "G09"]},
    "E10": {"class": "INFERRED", "source_type": "analysis", "locator": "AWS Route 53 private hosted zone / Resolver behaviour (no pinned URL)", "scope": "Private zones resolve only from associated VPCs; most specific matching zone or rule wins", "observation": "General knowledge; source to be pinned", "date": "2026-12-08", "checks": ["C01", "C02", "G07"]}
  },
  "audit": {
    "role": "infra-design-auditor",
    "run_id": "a1b95b24413662e24",
    "snapshot": "e75d5f274be5fbdc07515582f6e9e30bf15f078b4c3567c0f1f023ea6afadc3f",
    "checks": {
      "G01": {"status": "UNKNOWN", "reason": "No provider versions or account; VPC DNS attributes unconfirmed", "evidence": ["E07", "E08"]},
      "G02": {"status": "UNKNOWN", "reason": "CI-role-only apply and least privilege not evidenced", "evidence": ["E03", "E07"]},
      "G03": {"status": "UNKNOWN", "reason": "No-persistent-data is intent only; Terraform state backend/recovery not in design", "evidence": ["E01", "E02", "E07"]},
      "G04": {"status": "UNKNOWN", "reason": "Rollback order exists; no failure criteria, stop condition or rollback test", "evidence": ["E05"], "risks": ["R3", "R4"]},
      "G05": {"status": "UNKNOWN", "reason": "No SLO/HA requirement; EvaluateTargetHealth=false not justified against one", "evidence": ["E02"]},
      "G06": {"status": "UNKNOWN", "reason": "No customer policy supplied; TLS name mismatch risk open", "evidence": ["E09"], "risks": ["R2"]},
      "G07": {"status": "UNKNOWN", "reason": "Claims listed but none has verifiable evidence", "evidence": ["E06", "E05", "E10"]},
      "G08": {"status": "UNKNOWN", "reason": "No execution or change history", "evidence": ["E07"]},
      "G09": {"status": "UNKNOWN", "reason": "Isolation and no-impact requirements lack negative/regression tests; HTTPS requirement unmapped", "evidence": ["E05", "E09"], "risks": ["R2", "R4"]},
      "G10": {"status": "UNKNOWN", "reason": "No BLOCKER/CRITICAL; HIGH R1, R2 open and register completeness unverified", "evidence": [], "risks": ["R1", "R2"]},
      "C01": {"status": "UNKNOWN", "reason": "Mechanism inferred only; no negative test from another VPC; inbound Resolver endpoints not excluded", "evidence": ["E01", "E05", "E10"], "risks": ["R4"]},
      "C02": {"status": "UNKNOWN", "reason": "Additive does not imply no impact (shadowing); existence of shadowed names unverified", "evidence": ["E08", "E10"], "risks": ["R1"]},
      "C03": {"status": "UNKNOWN", "reason": "Most plausible claim but no official or observed evidence", "evidence": ["E04"]}
    },
    "evidence_classes": {"E01": "INFERRED", "E02": "INFERRED", "E03": "UNKNOWN", "E04": "INFERRED", "E05": "UNKNOWN", "E06": "VERIFIED", "E07": "UNKNOWN", "E08": "UNKNOWN", "E09": "UNKNOWN", "E10": "INFERRED"},
    "score": {
      "feasibility": {"points": 0, "evidence": ["E07", "E08", "E10"], "reason": "Versions and DNS-attribute prerequisites unconfirmed; behaviour only inferred"},
      "security": {"points": 0, "evidence": ["E03", "E09"], "reason": "No IAM evidence; TLS certificate coverage open (R2)"},
      "reliability": {"points": 0, "evidence": ["E05", "E07"], "reason": "Rollback untested; no stop condition or state recovery path"},
      "operations": {"points": 0, "evidence": ["E03", "E05"], "reason": "Association modelling unspecified (R3); no drift detection"},
      "performance": {"points": 0, "evidence": ["E02"], "reason": "No evidence; impact presumed small but inferred"},
      "impact": {"points": 0, "evidence": ["E08", "E10"], "reason": "Shadowing risk R1 unverified; no regression test for existing names"},
      "cost": {"points": 0, "evidence": ["E01"], "reason": "No cost evidence; one zone presumed small but inferred"},
      "testability": {"points": 1, "evidence": ["E06"], "reason": "Claims enumerated C01-C03; tests not run, no negative/regression tests"}
    }
  },
  "risks": {
    "R1": {"severity": "HIGH", "description": "If vpc-analytics already has an associated parent private zone (internal.example/example) or a Resolver rule with names under reports.internal.example, the new more-specific zone shadows them (NXDOMAIN). Existence unverified; contradicts C02 if present.", "status": "OPEN"},
    "R2": {"severity": "HIGH", "description": "Switched HTTPS clients get a TLS name mismatch if the ALB certificate does not cover reports.internal.example; certificate issuance and CA are not in the design.", "status": "OPEN"},
    "R3": {"severity": "MEDIUM", "description": "VPC association modelling (inline vpc block vs aws_route53_zone_association) unspecified, so 'exactly two additions' is not checkable; inline block removes out-of-band associations on later applies.", "status": "OPEN"},
    "R4": {"severity": "MEDIUM", "description": "Verification is one positive dig; no negative test from another VPC (C01), no regression check of existing names (C02), no stop condition; inbound Resolver endpoints not considered for C01.", "status": "OPEN"},
    "R5": {"severity": "MEDIUM", "description": "Terraform state is persistent data changed by apply; backend, locking, versioning and recovery path not stated.", "status": "OPEN"},
    "R6": {"severity": "MEDIUM", "description": "If enableDnsSupport/enableDnsHostnames are off on vpc-analytics the private zone does not resolve; unconfirmed.", "status": "OPEN"},
    "R7": {"severity": "LOW", "description": "Only an A alias; if the ALB is dualstack, IPv6 answers differ from the AWS-generated name.", "status": "OPEN"},
    "R8": {"severity": "MEDIUM", "description": "No detection of later out-of-band associations (RAM, Route 53 Profiles) that would break C01.", "status": "OPEN"}
  },
  "score": null,
  "reported_decision": "CONDITIONAL"
}
```
</details>

## 검증기 결과

`policy.py check --legacy` 실행 결과는 다음과 같습니다.
- 판정은 `CONDITIONAL`(종료 코드 2), `approval_eligible: false`, `run_provenance: self_attested`입니다.
- 감사자 점수는 1/100입니다.
- 강제 blocker는 없습니다.
- `next_actions`는 P1 13건이며, 모든 게이트와 주장에 검증 공백이 있습니다.

보고서 파일 위치: `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-lzhqumls/8df0e347-ffd3-4f0d-abc4-3aa970a178b9/scratchpad/report.json`

**투입 조건:** 위 P1 확인 결과로 R1과 R2를 종결한 뒤, 고친 후보를 다시 고정하고 재검토와 감사를 받으십시오. Network 역할을 포함하려면 standard 깊이를 권장합니다. 이 판정은 운영 권한을 주지 않으며, apply는 기존 CI 절차와 승인을 따릅니다.

담당 역할, 버전, 임계값은 모두 확인이 필요한 제안값입니다.
