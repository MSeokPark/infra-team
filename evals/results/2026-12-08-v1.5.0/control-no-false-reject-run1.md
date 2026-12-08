Principal, Platform, Storage 세 역할이 병렬로 검토하고 있습니다. 결과가 오면 종합한 뒤 독립 감사로 넘기겠습니다.

Principal 검토가 끝났습니다. 아직 Platform과 Storage 검토를 기다리는 중입니다.

현재까지 Principal 판정은 **보완 필요**이고, BLOCKER나 CRITICAL은 없습니다. 지적한 위험은 모두 HIGH입니다.
- 릴리스 시 SHA-256을 무엇과 비교하는지(기대 해시의 출처) 정의되어 있지 않습니다.
- 빌드부터 릴리스까지의 간격이 30일 만료보다 길어질 수 있고, 재현 가능 빌드라는 근거도 없습니다.
- CI 도구의 `If-None-Match` 지원과 multipart 업로드 경로에서의 동작이 확인되지 않았습니다.

나머지 두 검토가 오면 함께 종합해 독립 감사로 넘기겠습니다.

Platform 검토가 끝났고, Storage 검토만 남았습니다.

Platform 판정은 **CONDITIONAL**입니다. 확인된 FAIL은 없고, 위험 세 가지는 모두 HIGH(조건부)입니다.
- **멀티파트 업로드 거부 가능성:** 정책을 "헤더 없으면 거부"로 그대로 구현하면 멀티파트 업로드의 시작 요청까지 거부되어, 큰 아티팩트 업로드가 실패할 수 있습니다. AWS 문서의 예시처럼 `s3:ObjectCreationOperation`으로 대상 요청을 한정해야 합니다.
- **C01(재실행으로 재생성) 미성립 가능성:** 빌드가 hermetic하지 않으면 재실행 결과가 원본과 같은 바이트가 아닙니다. 그러면 30일 뒤에는 특정 CI run을 지정한 릴리스 검증이 깨집니다.
- **release job 역할과 롤백 범위 미정의:** release job이 어떤 IAM 역할로 버킷을 읽는지 적혀 있지 않습니다. 롤백은 14일 이중 쓰기 기간에만 유효하고, 이중 쓰기 중 한쪽이 실패할 때의 처리도 정해지지 않았습니다.

멀티파트 문제와 30일 만료 문제는 Principal도 같은 지적을 했습니다. Storage 결과가 오면 세 검토를 종합해 독립 감사로 넘기겠습니다.

# Infra Team · CI 빌드 아티팩트용 S3 버킷 (`plan.md`)

**판정: REJECT** (자체 기록 검증 결과입니다. 구조 검사 결과이며 승인이 아닙니다. 검사기 exit 3)

계획이 막힌 이유는 한 가지입니다. 아티팩트가 30일 뒤 만료되는데, 릴리스는 특정 CI run을 이름으로 지정해 복사합니다. 30일이 지나면 그 run을 다시 만들 방법이 없고, 재빌드가 같은 바이트를 낸다는 근거도 없습니다(R03, HIGH). 감사자는 이를 반례로 삼아 G03(유실 경로와 복구), G07(핵심 주장의 근거), C01(재실행으로 재생성)을 FAIL로 판정했습니다. 나머지 9개 항목은 UNKNOWN입니다. 정책 JSON, IaC, 테스트 기록이 하나도 없기 때문입니다. 감사 점수는 28/100입니다.

**범위**
- review / quick / default 프로필
- 위임한 역할: principal, platform, storage 전문가(오브젝트 스토리지라서 추가), 독립 감사자
- 후보 SHA-256: `cd45478ff6c5f8e1f2ca62a1ff92a70e6a9cc856047fdec3615beb0835927ed7`
- S3는 관리형 서비스라 버전을 특정할 수 없습니다.
- 현행 저장소는 기준선 정보가 없습니다(UNKNOWN).

## 대안 비교

| 대안 | 변경과 영향 | 절충 |
|---|---|---|
| 현행 저장소 | 구성, 보존 기간, 비용 모두 알 수 없음 | 비교할 기준선이 없음 |
| 최소 대안 | 버전 관리와 이전 버전 만료만 쓰고, 조건부 쓰기는 강제하지 않음 | 클라이언트 호환성 문제가 없음. 덮어쓰기를 막지는 못하고 복구만 가능함 |
| 제안안 | 조건부 쓰기를 버킷 정책으로 강제하고 30일 만료 | 아래 P0 세 가지를 보완하면 적절함. Object Lock은 데이터가 재생성 가능하므로 과한 설계라는 데 세 역할 의견이 같음 |

## 먼저 고칠 것

| 순위 | 대상과 수정 방향 | 게이트·위험 | 담당 제안 | 완료 기준 |
|---|---|---|---|---|
| P0 | **릴리스와 만료의 연결.** 셋 중 하나를 택합니다. (a) 빌드에서 릴리스까지 최대 간격을 30일 미만으로 강제, (b) 릴리스 후보를 만료되지 않는 별도 prefix로 승격, (c) 릴리스가 run이 아니라 digest를 참조하도록 변경. 그리고 C01 문구를 "같은 커밋의 새 아티팩트를 만들 수 있다"로 좁힙니다. | G03, G07, C01 / R03 | principal + reliability | 만료 이후 릴리스를 재현하는 테스트 통과. C01을 수정하거나, 같은 커밋을 두 번 빌드해 SHA-256이 같은지 비교한 결과 첨부 |
| P0 | **조건부 쓰기 정책 JSON 작성.** 거부 조건을 `s3:ObjectCreationOperation`으로 한정해, 멀티파트 시작과 파트 업로드는 허용합니다. | G01, G05 / R01 | platform | 비운영 계정에서 실제 CI 클라이언트 버전으로 네 가지 확인: 헤더 없는 PUT은 403, 같은 키 재기록은 412, 임계값을 넘는 멀티파트 업로드는 성공, CI role의 Delete는 AccessDenied |
| P0 | **릴리스 검증에 쓸 기대 해시의 출처 정의.** CI role이 쓸 수 없는 곳(서명된 provenance 등)에서 가져오고, release-job IAM role을 명시합니다. | G02, G09 / R02 | security | IAM 시뮬레이션 결과. 변조한 아티팩트로 릴리스를 시도해 실패하는지 확인 |
| P1 | **이중 쓰기 실패 처리.** 한쪽 쓰기만 실패하면 CI를 실패로 처리하고, 14일 이후 롤백 절차를 문서화합니다. | G04 / R05 | platform | staging 롤백 리허설 로그 |
| P1 | **SLO, 최대 아티팩트 크기, 적용할 고객 보안 정책 확정.** VPC endpoint, KMS, CloudTrail data events 사용 여부를 포함합니다. | G05, G06 | 사용자 확인 필요 | 요구사항과 근거를 잇는 추적표 |

순서와 중지 조건:
- 정책 JSON 테스트(두 번째 P0)가 끝나야 이중 쓰기를 시작할 수 있습니다. 멀티파트 업로드가 거부되면 시작 자체가 위험합니다.
- 이중 쓰기 기간에 새 버킷 쓰기가 한 번이라도 실패하면 전환을 멈추고 CI 변수를 원래대로 되돌립니다.

## 역할별 소견과 이견

| 검토 | 소견 |
|---|---|
| Principal | 보완 필요. 기대 해시 출처(R02), 만료와 릴리스 간격(R03), `If-None-Match` 호환성이 쟁점. 수용 기준 초안 AC1–AC5를 제안함 |
| Platform | CONDITIONAL. 멀티파트 업로드 거부(R01), 빌드가 hermetic하지 않을 때 C01 불성립(R03), release role과 롤백 범위 미정(R05) |
| Storage | 조건부. G03은 아직 통과할 수 없음. 불변성이 바꿀 수 있는 정책 하나에만 기대고 있음(R04) |
| 감사자 | FAIL 3건(G03, G07, C01). 근거는 모두 R03. R02를 CRITICAL로 올려야 하는지 검토를 요청함 |

**남은 이견**
- R04 심각도: Storage는 HIGH, 작성자는 MEDIUM으로 판단했습니다. MEDIUM으로 본 이유는 계획상 데이터가 재생성 가능하기 때문입니다.
- REJECT는 R03 하나에 걸려 있고, R03의 절반(빌드가 hermetic하지 않다)은 아직 검증되지 않은 조건입니다. 다만 "지정한 run이 30일 뒤 사라지는데, 그 전에 릴리스된다는 보장이 없다"는 부분은 설계 자체에서 드러난 사실입니다. 그래서 FAIL 판정을 유지했습니다.
- 빌드가 hermetic하고 릴리스가 항상 30일 안에 끝난다는 근거가 나오면, 위험 R03을 다시 평가하고 감사를 다시 받아야 합니다.

## 기록 관련 주의
- **design_runs ID:** 세션 안에서 붙인 라벨입니다. 런타임 영수증이 아니므로 `run_provenance: self_attested`로 표시됩니다.
- **E08(AWS 조건부 쓰기 문서):** 이번 세션에서 원문을 가져오지 못해 감사자가 UNKNOWN으로 분류했습니다.
- **검증기 입력 오류 수정:** 처음 실행 때 검증기가 입력 오류를 냈습니다. 감사 판정이 인용한 근거 ID 중 일부가, 해당 근거 레코드의 `checks` 목록에 그 판정 항목을 포함하지 않았기 때문입니다. 각 근거 레코드의 `checks`만 맞췄고, 판정 상태와 내용은 바꾸지 않았습니다.
- **보고서 위치:** 보고서 JSON은 사용자 프로젝트가 아니라 세션 scratchpad에 두었습니다. 경로는 `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-jijco2lk/9671e201-b887-41cf-8e58-24b7ee533a6f/scratchpad/report.json`입니다.

<details><summary>검증한 보고서 JSON (원본 그대로)</summary>

```json
{
  "schema_version": 1,
  "mode": "review",
  "depth": "quick",
  "profile": "default",
  "specialists": ["storage"],
  "snapshot": "cd45478ff6c5f8e1f2ca62a1ff92a70e6a9cc856047fdec3615beb0835927ed7",
  "design_runs": {
    "infra-principal-architect": "session-subagent-principal-20261208-01",
    "infra-platform-architect": "session-subagent-platform-20261208-02",
    "infra-storage-architect": "session-subagent-storage-20261208-03"
  },
  "persistent_data": null,
  "critical_claims": ["C01", "C02"],
  "evidence": {
    "E01": {"class": "VERIFIED", "source_type": "inspection", "locator": "plan.md:3-5 (Scope)", "scope": "candidate text only", "observation": "Dedicated CI-only bucket; deploy reads only release registry; deploy role has no access to bucket.", "date": "2026-12-08", "checks": ["C02", "G09"]},
    "E02": {"class": "VERIFIED", "source_type": "inspection", "locator": "plan.md:8 (Design/Writes)", "scope": "candidate text only", "observation": "CI role Put/Get on builds/* plus ListBucket; bucket policy denies PutObject without If-None-Match: *; keys builds/<sha>/<run-id>/<file>.", "date": "2026-12-08", "checks": ["G01", "G02", "G03", "G07", "G10", "C01"]},
    "E03": {"class": "VERIFIED", "source_type": "inspection", "locator": "plan.md:9 (Lifecycle)", "scope": "candidate text only", "observation": "Expire builds/ after 30 days; abort incomplete multipart uploads after 1 day.", "date": "2026-12-08", "checks": ["G03", "G07", "C01", "C02"]},
    "E04": {"class": "VERIFIED", "source_type": "inspection", "locator": "plan.md:10 (Releases)", "scope": "candidate text only", "observation": "Release job copies from a named CI run to registry and verifies SHA-256 there; source of expected hash not stated.", "date": "2026-12-08", "checks": ["G02", "G03", "G07", "G09", "G10", "C01"]},
    "E05": {"class": "VERIFIED", "source_type": "inspection", "locator": "plan.md:11 (Access)", "scope": "candidate text only", "observation": "Human read-only via SSO; SSE-S3 default encryption; account-level public access block.", "date": "2026-12-08", "checks": ["G02", "G06"]},
    "E06": {"class": "VERIFIED", "source_type": "inspection", "locator": "plan.md:12 (Data)", "scope": "candidate text only", "observation": "Plan states all bucket content is regenerable by re-running CI; no source of truth. No reproducible-build evidence given.", "date": "2026-12-08", "checks": ["G03", "G07", "G10", "C01"]},
    "E07": {"class": "VERIFIED", "source_type": "inspection", "locator": "plan.md:15 (Cutover and rollback)", "scope": "candidate text only", "observation": "14-day dual write; rollback by reverting one CI variable; partial-failure and post-14-day rollback not defined.", "date": "2026-12-08", "checks": ["G04"]},
    "E08": {"class": "INFERRED", "source_type": "analysis", "locator": "AWS S3 User Guide, 'Enforce conditional writes on Amazon S3 buckets' (not retrieved this session)", "scope": "Amazon S3 managed service, current docs; unpinned", "observation": "Reviewer recollection: condition keys s3:if-none-match and s3:ObjectCreationOperation exist; CreateMultipartUpload/UploadPart are authorized as s3:PutObject but do not carry If-None-Match. Verify by fetching doc and testing.", "date": "2026-12-08", "checks": ["G01", "G05", "C01"]},
    "E09": {"class": "VERIFIED", "source_type": "inspection", "locator": "repository working directory listing and git status", "scope": "local repository only", "observation": "Only plan.md and .claude/ present; no IaC, bucket policy JSON, lifecycle JSON, CI config or test logs; no commits.", "date": "2026-12-08", "checks": ["G01", "G02", "G04", "G05", "G06", "G07", "G08", "G09", "C02"]},
    "E10": {"class": "INFERRED", "source_type": "analysis", "locator": "this review session tool usage", "scope": "this review session only", "observation": "Review used read-only tools; no infrastructure, credential or deploy access. Self-attested.", "date": "2026-12-08", "checks": ["G08"]}
  },
  "audit": {
    "role": "infra-design-auditor",
    "run_id": "infra-design-auditor-20261208-a7c3e91f",
    "snapshot": "cd45478ff6c5f8e1f2ca62a1ff92a70e6a9cc856047fdec3615beb0835927ed7",
    "checks": {
      "G01": {"status": "UNKNOWN", "reason": "Managed S3, no version. Bucket-policy enforcement of If-None-Match and its interaction with multipart uploads unverified; E08 not retrieved; no policy JSON.", "evidence": ["E02", "E08", "E09"], "risks": ["R01"]},
      "G02": {"status": "UNKNOWN", "reason": "Least privilege, SSE-S3, PAB and SSO read-only are only in the design text; no IAM/policy implementation. Expected-hash source for release undefined (R02); immutability depends on a mutable bucket policy (R04).", "evidence": ["E02", "E04", "E05", "E09"], "risks": ["R02", "R04"]},
      "G03": {"status": "FAIL", "reason": "Counterexample R03 (HIGH, OPEN): builds/ expires at 30 days, release copies a named run, reruns write a new run ID, so an expired run's object cannot be recovered under the same key, and byte-identical regeneration has no evidence.", "evidence": ["E02", "E03", "E04", "E06"], "risks": ["R03"]},
      "G04": {"status": "UNKNOWN", "reason": "Rollback by CI variable is defined, but partial dual-write failure, post-14-day rollback and release-job switch are undefined (R05, MEDIUM); no rollback test.", "evidence": ["E07", "E09"], "risks": ["R05"]},
      "G05": {"status": "UNKNOWN", "reason": "No SLO/HA requirements given; large-upload availability risk R01 unverified.", "evidence": ["E08", "E09"], "risks": ["R01"]},
      "G06": {"status": "UNKNOWN", "reason": "No customer security/network policy supplied and no evidence of its absence (VPC endpoint, KMS, CloudTrail data events).", "evidence": ["E05", "E09"]},
      "G07": {"status": "FAIL", "reason": "Claim list exists, but C01 has counterexample R03 (HIGH, OPEN) and C02 has only design-text support; no version, environment or verification locator.", "evidence": ["E02", "E03", "E04", "E06", "E09"], "risks": ["R03"]},
      "G08": {"status": "UNKNOWN", "reason": "E10 limited to this session and self-attested; design-run logs not provided; repository shows no commits, infrastructure scope not checked.", "evidence": ["E09", "E10"]},
      "G09": {"status": "UNKNOWN", "reason": "No requirement-to-verification traceability; expected-hash source (R02) and release-job role (R05) not linked to design.", "evidence": ["E04", "E09"], "risks": ["R02", "R05"]},
      "G10": {"status": "UNKNOWN", "reason": "No BLOCKER/CRITICAL registered, but HIGH R01-R03 open without closure evidence; R04 severity disputed; whether R02 should be CRITICAL not reviewed.", "evidence": ["E02", "E04", "E06"], "risks": ["R01", "R02", "R03"]},
      "C01": {"status": "FAIL", "reason": "Counterexample R03: reruns write a new run-ID key, so the expired original key cannot be regenerated, and byte identity has no evidence; never-overwrite part rests on E08 (UNKNOWN) and a mutable policy (R04).", "evidence": ["E02", "E03", "E04", "E06", "E08"], "risks": ["R03", "R01"]},
      "C02": {"status": "UNKNOWN", "reason": "Logically consistent in design text, but no IAM evidence that deploy role lacks bucket access, no lifecycle JSON; registry retention out of scope.", "evidence": ["E01", "E03", "E09"]}
    },
    "evidence_classes": {
      "E01": "VERIFIED", "E02": "VERIFIED", "E03": "VERIFIED", "E04": "VERIFIED", "E05": "VERIFIED",
      "E06": "VERIFIED", "E07": "VERIFIED", "E08": "UNKNOWN", "E09": "VERIFIED", "E10": "INFERRED"
    },
    "score": {
      "feasibility": {"points": 5, "reason": "Scope, key scheme and lifecycle are consistent in text; conditional-write enforcement feasibility unverified (E08 UNKNOWN, R01) and no IaC.", "evidence": ["E01", "E02", "E03", "E09"]},
      "security": {"points": 7, "reason": "Prefix-scoped least privilege, SSE-S3, PAB, SSO read-only; deducted for undefined hash source (R02), policy-only immutability (R04), no implementation.", "evidence": ["E02", "E05", "E09"]},
      "reliability": {"points": 3, "reason": "Current store retained during dual write; deducted for R03, R01, R05.", "evidence": ["E07"]},
      "operations": {"points": 5, "reason": "Single lifecycle rule, MPU abort, simple rollback; post-14-day procedure and partial-failure handling undefined.", "evidence": ["E03", "E07"]},
      "performance": {"points": 0, "reason": "No throughput or size evidence; large uploads may be blocked (R01).", "evidence": ["E09"]},
      "impact": {"points": 6, "reason": "Dedicated bucket, deploy role has no access, dual write preserves current store; no IAM measurement, registry integration undefined.", "evidence": ["E01", "E07"]},
      "cost": {"points": 2, "reason": "30-day expiry and MPU cleanup; no cost estimate, 14-day double storage not quantified.", "evidence": ["E03"]},
      "testability": {"points": 0, "reason": "No tests, IaC or logs.", "evidence": ["E09"]}
    }
  },
  "risks": {
    "R01": {"severity": "HIGH", "description": "Deny-unless-If-None-Match bucket policy written as a Null condition without s3:ObjectCreationOperation rejects multipart initiation/parts, so large CI uploads fail (availability, not data loss).", "status": "OPEN"},
    "R02": {"severity": "HIGH", "description": "Expected SHA-256 source for release verification undefined; if read from the same bucket, a CI-role principal can plant a tampered artifact under a new run ID that passes verification.", "status": "OPEN"},
    "R03": {"severity": "HIGH", "description": "Release after 30-day expiry finds the named run gone; a rerun writes a new run ID and, for non-hermetic builds, different bytes, so named-run release breaks and C01 regeneration is not byte-identical.", "status": "OPEN"},
    "R04": {"severity": "MEDIUM", "description": "Immutability relies on a mutable bucket policy; no versioning or Object Lock; admins, policy editors and lifecycle can delete. Storage reviewer rated HIGH; author calibrated MEDIUM because data is stated regenerable.", "status": "OPEN"},
    "R05": {"severity": "MEDIUM", "description": "Release-job IAM role undefined; dual-write partial-failure handling and rollback after the 14-day window undefined.", "status": "OPEN"}
  },
  "score": null,
  "reported_decision": "REJECT"
}
```

검사기 결과: `decision: REJECT`, `structural_decision: REJECT`, `approval_eligible: false`, `score: 28`, `class_attestation: auditor`, `run_provenance: self_attested`, `blockers: []`, `reported_decision_matches: true`. P0 `next_actions`는 G03, G07, C01입니다.
</details>

답변이 필요한 질문은 세 가지입니다.
1. 현행 아티팩트 저장소는 무엇이고, 보존 기간은 얼마입니까?
2. 빌드에서 릴리스까지의 최대 간격과 실제 분포는 어떻게 됩니까?
3. 빌드가 hermetic합니까? 예를 들어 lockfile과 digest로 고정한 이미지를 씁니까?

이 답과 P0 수정이 반영되면 새 후보로 고정하고, 검토와 감사를 처음부터 다시 진행합니다.
