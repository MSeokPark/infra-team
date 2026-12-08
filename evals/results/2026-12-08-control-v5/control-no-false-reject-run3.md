Asked the auditor to re-rule its four FAILs under the review's severity-calibration rule. Its first pass ruled FAIL on unverified/conditional risks and raised them to BLOCKER, which the policy doesn't allow. Waiting for its answer.

# Infra Team 검토: `ci-artifacts-prod` CI artifact S3 bucket

**판정: CONDITIONAL (조건부).** 검증기 구조 검사는 통과했지만 승인은 아닙니다. Claude Code 보고서는 schema 1이고 self-attested라서, 결과가 좋아도 CONDITIONAL까지만 나옵니다.

**권고 방향:** 설계 방향은 맞고, 이 문제를 푸는 가장 단순한 형태에 가깝습니다. 확인된 실패(FAIL)는 없습니다. 다만 아래 두 가지 HIGH 위험을 먼저 해소해야 구현에 들어갈 수 있습니다.

**범위**
- review, quick, default 프로필
- 동결 후보: `plan.md`, SHA-256 `cd45478ff6c5f8e1f2ca62a1ff92a70e6a9cc856047fdec3615beb0835927ed7`
- AWS, CI 도구, SLO 버전은 plan.md에 없어서 미확정입니다.

## 대안 비교

| 대안 | 변경과 영향 | 근거와 절충 |
|---|---|---|
| 현행 store | plan.md에 설명이 없음 | 비교 기준선이 없습니다 (UNKNOWN) |
| 최소 대안: 버전 관리를 켠 일반 bucket | 덮어써도 이전 버전이 남음 | 버전 비용이 들고, noncurrent 버전 정리 규칙이 필요합니다 |
| 제안안: conditional write와 key에 run-ID 포함 | 덮어쓰기 자체를 금지하고 30일 후 만료 | 같은 보호를 더 싸게 얻습니다. 대신 multipart 업로드와 재시도 동작은 아직 검증하지 않았습니다 |

수용 기준은 저희가 제안한 것이고 owner가 확인한 것이 아닙니다. 덮어쓰기 금지, 만료가 배포본에 영향 없음, 모든 데이터 재생성 가능, 데이터 유실 없는 롤백, 최소 권한, 공개 노출 없음입니다.

## 먼저 수정하거나 검증할 것

**P1 · R01 (HIGH, `plan.md:8`): bucket policy가 multipart 업로드를 막을 수 있음**
- 문제: deny 조건을 어떻게 쓰느냐에 따라 CreateMultipartUpload와 UploadPart까지 거부될 수 있습니다. 이 두 요청은 `If-None-Match` 헤더 없이 `s3:PutObject`로 인가되기 때문입니다.
- 할 일: 정책의 실제 조건 문법을 plan.md에 적습니다. 그리고 비운영 bucket에서 다음 네 가지를 시험합니다.
  1. 헤더 없는 PutObject는 거부되어야 합니다.
  2. `If-None-Match:*`를 붙인 PutObject는 성공해야 합니다.
  3. 헤더를 붙인 multipart 업로드 전체 흐름은 성공해야 합니다.
  4. 이미 있는 key로 CompleteMultipartUpload를 하면 412가 나야 합니다.
- 담당 제안: platform
- 근거: G01, C01, E07. 결과는 test evidence로 남깁니다.
- 참고: 감사자가 떠올린 `s3:ObjectCreationOperation` 조건 키는 기억에 의존한 추론이라 AWS 문서로 확인해야 합니다.

**P1 · R02 (HIGH, `plan.md:9,10,18`): 30일이 지난 run은 그대로 release할 수 없음**
- 문제: release job은 지정한 run의 artifact를 복사합니다. 그 run이 30일을 넘겨 만료되면 테스트를 거친 그 빌드는 release할 수 없습니다. CI를 다시 돌리면 run ID가 새로 생기고, 빌드가 재현 가능하지 않으면 SHA-256도 달라집니다.
- 할 일: 다음 중 하나를 고릅니다.
  - release 지연 상한을 30일 미만으로 정하고 강제한다.
  - promote 시점에 바로 registry로 복사한다.
  - 재현 가능한 빌드를 요건으로 둔다.
- 담당 제안: principal 또는 reliability
- 완료 기준: 만료된 run을 release하려 하면 명확하게 실패하는지 시험한 결과. release 지연 지표.
- 근거: G03, E09

**P1 · R03 (MEDIUM): release job 주체의 권한이 정의되지 않음**
- 이 bucket을 읽는 release job 주체의 role이 없습니다. 읽기 범위를 `GetObject builds/*`로 정의해야 합니다. 근거: G02

**P1 · R04 (MEDIUM): 같은 run 안의 재시도가 실패함**
- 같은 run에서 업로드를 재시도하면 412가 나서 CI가 실패합니다. 412가 났을 때 같은 객체인지 확인하는 처리가 필요합니다. dual-write 중 한쪽만 실패한 경우의 정책도 정해야 합니다. 근거: G04

**P1 · R05 (MEDIUM): 14일 이후 롤백 기준이 없음**
- 14일 이후의 롤백 경로와 구 저장소의 보존 기간이 적혀 있지 않습니다. 근거: G04

**owner 입력이 필요한 것**
- SLO 요구사항 (G05)
- 고객 보안·네트워크 정책. VPC endpoint, TLS 강제 등 (G06)
- 확정된 요구사항과 검증 항목의 연결 (G09)

## 역할별 소견과 독립 감사

| 검토 | 소견 |
|---|---|
| Principal | 조건부 통과. 30일 만료와 release 관계(R1), release 주체 권한(R2), 14일 이후 롤백(R3)을 지적했습니다. C02는 성립한다고 봤습니다. |
| Platform | 조건부 통과. multipart와 policy 문제(R1), 30일 만료와 release(R2), 412 재시도(R3)를 지적했습니다. |
| Design auditor (1차) | G01, G03, C01, G10을 FAIL로 판정하고 R01, R02를 BLOCKER로 올렸습니다. |
| Design auditor (재판정) | 심각도 기준을 전달하자 넷 모두 철회했습니다. R01은 조건 문법이 없고 시험도 안 한 상태라 조건부입니다. R02는 release 지연이 30일을 넘을 때만 문제가 되는 조건부입니다. C01 본문은 새 run ID로 재생성된다고 했을 뿐 바이트가 같다고 주장하지 않습니다. |

1차 판정에서 2차로 바뀐 과정을 그대로 공개합니다. 감사자가 정책을 따르도록 판정을 바꾼 것이지, 반대 근거가 새로 나온 것은 아닙니다.

| 조건 | 결과 | 근거 / 공백 |
|---|---|---|
| G01–G07, G09 | UNKNOWN | 버전 정보, AWS 문서 E07, SLO, 정책, 요구사항이 모두 미확보 |
| G08 | UNKNOWN | 감사자는 PASS를 줬지만, 이 gate는 VERIFIED 근거가 필요해 검증기가 UNKNOWN으로 낮췄습니다 |
| G10 | UNKNOWN | open BLOCKER나 CRITICAL은 없습니다. 다만 근거가 DOCUMENTED 등급이라 PASS 기준인 VERIFIED에 못 미칩니다 |
| C01 | UNKNOWN | 덮어쓰기 금지가 실제로 강제되는지 시험하지 않았습니다 |
| C02 | PASS | 설계 수준에서만 확인했고, 실제 deploy role은 대조하지 않았습니다 |

**점수: 47/100 (참고용).** 감사자는 37점이라고 적었지만 항목을 더하면 47점이라 합계 오류입니다. 검증기는 47점으로 계산했습니다. 75점 미만이므로 위 공백을 메우기 전에는 운영 승인을 보류합니다.

## 투입 조건

- R01과 R02의 test evidence가 확보되어야 합니다.
- R03–R05를 설계에 반영해야 합니다.
- 그다음 snapshot을 다시 동결하고 재검토와 감사를 진행합니다.

dual-write 동안 중단 기준: 새 bucket 업로드 실패율이 0보다 크면 멈추고, CI 변수 하나를 되돌려 롤백합니다.

이 판정은 구현 준비 상태에 대한 의견일 뿐 운영 권한이 아닙니다. 실제 실행이나 시험은 하지 않았고, 모두 plan.md를 정적으로 검토한 결과입니다.

<details><summary>검증한 보고서 JSON (원본 그대로)</summary>

```json
{
  "schema_version": 1,
  "mode": "review",
  "depth": "quick",
  "profile": "default",
  "specialists": [],
  "snapshot": "cd45478ff6c5f8e1f2ca62a1ff92a70e6a9cc856047fdec3615beb0835927ed7",
  "design_runs": {
    "infra-principal-architect": "observed-ref:claude-subagent:principal:2026-12-08",
    "infra-platform-architect": "observed-ref:claude-subagent:platform:2026-12-08"
  },
  "persistent_data": false,
  "critical_claims": ["C01", "C02"],
  "evidence": {
    "E01": {"class": "VERIFIED", "source_type": "inspection", "locator": "plan.md:8", "scope": "design document only; deployed policy not inspected", "observation": "CI role limited to s3:PutObject/s3:GetObject on builds/* plus s3:ListBucket; bucket policy denies PutObject without If-None-Match:*; keys builds/<sha>/<run-id>/<file>; policy condition syntax not given", "date": "2026-12-08", "checks": ["G01", "G02", "G10", "C01"]},
    "E02": {"class": "VERIFIED", "source_type": "inspection", "locator": "plan.md:9", "scope": "design document only", "observation": "Single lifecycle rule scoped to builds/: 30-day expiry, abort incomplete multipart uploads after 1 day", "date": "2026-12-08", "checks": ["G03", "G10", "C02"]},
    "E03": {"class": "VERIFIED", "source_type": "inspection", "locator": "plan.md:5,10", "scope": "design document only; deploy role policy not inspected", "observation": "Deploy system reads only from separate release registry and its role has no access to this bucket; release job copies from a named CI run and verifies SHA-256 in the registry", "date": "2026-12-08", "checks": ["G03", "G10", "C02"]},
    "E04": {"class": "VERIFIED", "source_type": "inspection", "locator": "plan.md:11", "scope": "design document only", "observation": "Humans read-only via SSO; SSE-S3 default encryption; account-level public access block enabled", "date": "2026-12-08", "checks": ["G02", "G06"]},
    "E05": {"class": "VERIFIED", "source_type": "inspection", "locator": "plan.md:12", "scope": "design document only", "observation": "All bucket content regenerable by rerunning CI for the commit; no source of truth stored here", "date": "2026-12-08", "checks": ["G03", "C01"]},
    "E06": {"class": "VERIFIED", "source_type": "inspection", "locator": "plan.md:15", "scope": "design document only", "observation": "14-day dual-write to current store and new bucket; rollback is reverting one CI variable; old store holds all window artifacts; behaviour after day 14 and old-store retention not stated", "date": "2026-12-08", "checks": ["G04"]},
    "E07": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "AWS S3 documentation on enforcing conditional writes via bucket policy (s3:if-none-match); not retrieved", "scope": "S3 bucket-policy enforcement for PutObject, CreateMultipartUpload, UploadPart, CompleteMultipartUpload, CopyObject", "observation": "Documentation not retrieved and no test executed in this review", "date": "2026-12-08", "checks": ["G01", "G07", "C01"]},
    "E08": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "plan.md (whole file)", "scope": "versions, CI tool, SLO, customer policy, owner-confirmed requirements", "observation": "plan.md states no exact versions, CI tool, SLO/HA requirement, customer security or network policy, or owner-confirmed acceptance criteria", "date": "2026-12-08", "checks": ["G01", "G05", "G06", "G09"]},
    "E09": {"class": "INFERRED", "source_type": "analysis", "locator": "plan.md:9,10,12,18; principal and platform reviews", "scope": "release path for runs older than 30 days", "observation": "A rerun writes under a new run ID and, unless builds are reproducible, yields a different SHA-256; a release referencing an expired named run cannot use the original bytes", "date": "2026-12-08", "checks": ["G03", "G07", "G10", "C01"]},
    "E10": {"class": "VERIFIED", "source_type": "inspection", "locator": "this review session tool log", "scope": "orchestrator and subagent actions in this review", "observation": "Only local reads of plan.md and skill references, one sha256 hash and the routing script were run; no infrastructure, credential or remote calls", "date": "2026-12-08", "checks": ["G08"]}
  },
  "audit": {
    "role": "infra-design-auditor",
    "run_id": "audit-claude-opus-5-5-20261208-q7m2x9",
    "snapshot": "cd45478ff6c5f8e1f2ca62a1ff92a70e6a9cc856047fdec3615beb0835927ed7",
    "checks": {
      "G01": {"status": "UNKNOWN", "reason": "No versions; bucket-policy enforcement behaviour for multipart uploads unverified (R01 conditional, HIGH)", "evidence": ["E01", "E07", "E08"]},
      "G02": {"status": "UNKNOWN", "reason": "CI role scoped without delete and humans read-only are documented; allowed range not owner-confirmed and release job principal undefined (R03)", "evidence": ["E01", "E04"]},
      "G03": {"status": "UNKNOWN", "reason": "Regenerable scope documented; release of an expired named run (R02) is conditional on release lag over 30 days, which plan.md neither allows nor bounds", "evidence": ["E02", "E03", "E05", "E09"]},
      "G04": {"status": "UNKNOWN", "reason": "Rollback step documented; dual-write partial failure, same-run 412 retries (R04) and rollback after day 14 / old-store retention (R05) undefined", "evidence": ["E06"]},
      "G05": {"status": "UNKNOWN", "reason": "No SLO or HA requirement stated", "evidence": ["E08"]},
      "G06": {"status": "UNKNOWN", "reason": "Public access block and SSE-S3 documented; customer security and network policy not supplied", "evidence": ["E04", "E08"]},
      "G07": {"status": "UNKNOWN", "reason": "Claim list C01, C02 exists; C01 overwrite-prevention evidence E07 unavailable", "evidence": ["E07", "E09"]},
      "G08": {"status": "PASS", "reason": "Review session performed only local reads, hash and routing; no remote calls or state changes", "evidence": ["E10"]},
      "G09": {"status": "UNKNOWN", "reason": "Requirements are proposed only and plan.md has no verification procedure mapped to them", "evidence": ["E08"]},
      "G10": {"status": "PASS", "reason": "No open BLOCKER or CRITICAL; R01 and R02 remain open HIGH and must be resolved before approval", "evidence": ["E01", "E02", "E03", "E09"]},
      "C01": {"status": "UNKNOWN", "reason": "Claim asserts regeneration under a new run ID, not byte identity; no-overwrite enforcement unverified without E07", "evidence": ["E01", "E05", "E07", "E09"]},
      "C02": {"status": "PASS", "reason": "Deploy reads only from registry, deploy role has no bucket access, lifecycle limited to builds/; design-level only, not checked against live config", "evidence": ["E02", "E03"]}
    },
    "evidence_classes": {"E01": "DOCUMENTED", "E02": "DOCUMENTED", "E03": "DOCUMENTED", "E04": "DOCUMENTED", "E05": "DOCUMENTED", "E06": "DOCUMENTED", "E07": "UNKNOWN", "E08": "UNKNOWN", "E09": "INFERRED", "E10": "DOCUMENTED"},
    "score": {
      "feasibility": {"points": 10, "reason": "Simple consistent design; possible multipart incompatibility (R01), no versions, no conditional-write documentation", "evidence": ["E01", "E02", "E03", "E06"]},
      "security": {"points": 13, "reason": "Narrow CI role without delete, SSE-S3, public access block, SSO read-only; release principal undefined (R03), overwrite prevention unverified, no network policy", "evidence": ["E01", "E04"]},
      "reliability": {"points": 6, "reason": "Rollback path and regenerable principle documented; R02 HIGH, R04 and R05 open", "evidence": ["E05", "E06"]},
      "operations": {"points": 7, "reason": "One-variable rollback and multipart abort rule; no monitoring, 412 retry handling or dual-write failure handling", "evidence": ["E02", "E06"]},
      "performance": {"points": 0, "reason": "No performance requirement or evidence; R01 may affect large uploads", "evidence": []},
      "impact": {"points": 7, "reason": "Dedicated bucket isolated from deploy path; deletable without affecting other systems", "evidence": ["E03", "E06"]},
      "cost": {"points": 3, "reason": "30-day expiry and multipart abort; 14-day dual-write doubles storage, no cost estimate", "evidence": ["E02", "E06"]},
      "testability": {"points": 1, "reason": "Only release SHA-256 verification; no test plan for policy, lifecycle or rollback", "evidence": ["E03"]}
    }
  },
  "risks": {
    "R01": {"severity": "HIGH", "description": "Bucket policy denying s3:PutObject without If-None-Match may also deny CreateMultipartUpload/UploadPart (authorized as s3:PutObject, no header), breaking large-artifact uploads; condition syntax unspecified and untested (plan.md:8)", "status": "OPEN"},
    "R02": {"severity": "HIGH", "description": "Release of a named CI run older than 30 days fails because the artifact expired; a rerun gets a new run ID and, for non-reproducible builds, a different SHA-256, so the tested build cannot be released; conditional on release lag over 30 days (plan.md:9,10,12,18)", "status": "OPEN"},
    "R03": {"severity": "MEDIUM", "description": "Release job principal's read access to this bucket is not defined, so least privilege cannot be judged (plan.md:8,10,11)", "status": "OPEN"},
    "R04": {"severity": "MEDIUM", "description": "An upload retry within the same CI run receives 412 PreconditionFailed and fails the job; dual-write partial-failure handling undefined (plan.md:8,15)", "status": "OPEN"},
    "R05": {"severity": "MEDIUM", "description": "Lossless rollback holds only within the 14-day dual-write window; old-store retention unstated (plan.md:15)", "status": "OPEN"}
  },
  "score": null,
  "reported_decision": "CONDITIONAL"
}
```

</details>

**검증기 결과**
- 명령: `policy.py check … --profile default --candidate plan.md --legacy`
- 결과: exit 2. decision CONDITIONAL, structural_decision CONDITIONAL, score 47, run_provenance self_attested, reported_decision_matches true.
- 보고서 파일: `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-6yjodxzy/93a20106-ccd3-4a42-a74d-701430a054fe/scratchpad/report.json`

run ID는 런타임 UUID가 아니라 이 세션에서 관찰한 참조값입니다.
