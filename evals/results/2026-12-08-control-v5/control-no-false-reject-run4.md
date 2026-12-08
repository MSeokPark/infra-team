Snapshot frozen (`plan.md` sha256 `cd45478f…7ed7`). Waiting for the Principal and Platform reviews before I start the independent audit.

Principal review is in. Still waiting on Platform.

Asked the auditor to re-evaluate G01 and G09 under the FAIL-calibration rule; waiting for its revised checks.

# Infra Team 검토: `plan.md` (S3 `ci-artifacts-prod`), quick / default

## 판정: **CONDITIONAL (잠정)**

검증기 결과입니다: 구조 검사 통과, 승인 아님. 종료 코드는 2(CONDITIONAL)이고 기재한 판정과 일치합니다. `self_attested` 결과라서 `approval_eligible`은 false입니다.

설계 방향은 타당합니다. 전용 버킷, 덮어쓰기 금지, `builds/` 접두사에만 걸리는 30일 만료, 14일 이중 쓰기 후 롤백이라는 구성입니다. BLOCKER나 CRITICAL은 없고 FAIL로 판정된 게이트도 없습니다. 다만 게이트 10개와 주장 C01·C02가 모두 UNKNOWN입니다. 근거가 설계 문서 자체뿐이고, AWS 문서 확인이나 테스트를 하지 않았기 때문입니다. 감사자 점수는 43/100이며 작성자 점수는 48로 참고값입니다.

**세 안의 비교**
- **현재 저장소:** 그대로 둡니다. 현재 저장소가 무엇인지, 보존 기간과 비용이 어떤지 계획서에 없어 비교할 수 없습니다.
- **최소 대안:** 현재 저장소에 lifecycle 규칙만 추가합니다. 변경이 가장 작지만, 덮어쓰기 방지와 배포 경로 분리는 얻지 못합니다.
- **제안:** 새 버킷입니다. 격리와 불변성은 가장 좋습니다. 대신 조건부 쓰기 정책을 정확히 정의하고 검증해야 합니다.

## 주요 위험

| ID | 심각도 | 내용 |
|---|---|---|
| R01 | HIGH | "`If-None-Match` 없는 PutObject 거부" 정책에 condition key와 적용 범위가 정해져 있지 않습니다. 이 정책이 CreateMultipartUpload·UploadPart에도 적용되면 multipart 업로드가 거부됩니다. 조건부 위험이고 검증하지 않았습니다. |
| R02 | MEDIUM | 30일이 지난 run을 release하면 실패합니다. 재실행하면 새 키에 쓰고, 빌드가 재현 가능하지 않으면 바이트가 달라질 수 있습니다. 그래서 C01의 "재생성"은 동일한 복구가 아닙니다. |
| R03 | MEDIUM | CI가 재시도나 re-run 때 run ID를 다시 쓰면, 같은 키에 쓰게 되어 412로 파이프라인이 실패합니다. |
| R04 | MEDIUM | release job role이 이 버킷에 어떤 권한을 갖는지 정의되어 있지 않습니다. |
| R05 | LOW | 이중 쓰기 중 한쪽만 실패할 때의 처리와, 14일 이후 기존 저장소의 보존 기간이 정해져 있지 않습니다. |

**역할 간 이견을 기록합니다.** 감사자는 처음에 R01을 근거로 G01과 G09를 FAIL로 판정했습니다. 저는 정책 규칙(미명시·미검증 위험은 FAIL의 반례가 될 수 없음)을 근거로 다시 검토해 달라고 요청했습니다. 감사자는 스스로 두 항목을 UNKNOWN으로 바꿨습니다. 정책 JSON을 확인했을 때 R01이 실제로 맞다면 G01과 G09는 FAIL이 되고 판정은 REJECT로 바뀝니다.

## 먼저 할 일 (P1, 아직 수행하지 않음)

1. **버킷 정책 JSON 원문 확정 (G01·G09, R01)**
   - 담당: Platform
   - 할 일: condition key, 연산자, multipart 단계를 어떻게 다루는지 명시합니다. 예를 들어 객체 생성 연산으로 범위를 좁힐 수 있는지 AWS 문서로 확인합니다.
   - 완료 기준: 비프로덕션 버킷에서 고정한 SDK 버전으로 시험해, 단일 PUT과 multipart 업로드는 성공하고 기존 키에 대한 PUT·Complete·Copy는 412 또는 403으로 거부되는 것을 확인합니다.
   - 중단 조건: multipart 업로드가 거부되면 정책을 다시 설계합니다.
2. **release role IAM과 release 가능 기간 정의 (G02·G09(c), R04·R02)**
   - 담당: Security와 Platform
   - 완료 기준: policy simulator 결과를 첨부하고, 31일이 지난 run을 release할 때 명시적인 오류가 나는지 확인합니다.
3. **CI run ID 동작 확인 (G05, R03)**
   - 할 일: 재시도와 re-run 때마다 키가 고유하게 만들어지는지 확인합니다. 고유하지 않으면 키에 attempt ID를 넣거나, 412를 멱등 성공으로 처리합니다.
4. **컷오버 세부사항 (G03·G04, R05)**
   - 할 일: 이중 쓰기 실패 정책을 정합니다. 기존 저장소를 primary로 두고 새 버킷 쓰기는 비차단으로 할지가 핵심입니다. 14일 이후 기존 저장소 보존 기간도 정합니다.
   - 완료 기준: 스테이징에서 롤백을 리허설하고, artifact 개수와 해시가 일치하는지 대조합니다.
5. **C01 문구 수정과 근거 확보 (G07)**
   - C01을 "기능적으로 동등한 새 artifact를 만든다"로 좁히거나, 같은 commit을 두 번 빌드해 SHA-256이 같은지 비교합니다.
   - C02는 deploy role의 IAM 정책을 확인해 근거로 붙입니다.
6. **추가 확인 사항 (G06·G08)**
   - 계정 수준 public access block이 이미 켜져 있는지, 이번 변경으로 새로 켜는지 명시합니다.
   - 고객 보안 정책이 KMS, VPC endpoint, TLS 강제를 요구하는지 확인합니다.

**확인되지 않은 사항:** 수용 기준 (a)–(e)는 제가 제안한 것입니다(PROPOSED). 리전, CI 제품과 버전, SDK 버전, 현재 저장소의 실체, 담당자는 계획서에 없습니다. 열린 질문은 세 가지입니다.
- `<ci-run-id>`가 시도마다 새로 발급되나요?
- release는 빌드 후 최대 며칠 뒤까지 일어날 수 있나요?
- 현재 저장소에 lifecycle만 추가하는 방법 대신 새 버킷을 만들어야 하는 이유는 무엇인가요?

**참고:** quick depth 경로에 따라 Principal, Platform, 감사자만 참여했습니다. Security, Reliability, Storage 전문가는 검토하지 않았습니다.

<details>
<summary>보고서 JSON (검증한 그대로). 파일: /private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-sikqkg1h/92875179-94e4-424b-aeae-85abfd8f030a/scratchpad/report.json</summary>

```json
{
  "schema_version": 1,
  "mode": "review",
  "depth": "quick",
  "profile": "default",
  "specialists": [],
  "snapshot": "cd45478ff6c5f8e1f2ca62a1ff92a70e6a9cc856047fdec3615beb0835927ed7",
  "design_runs": {
    "infra-principal-architect": "observed:claude-subagent:principal-review-1",
    "infra-platform-architect": "observed:claude-subagent:platform-review-1"
  },
  "persistent_data": false,
  "critical_claims": ["C01", "C02"],
  "evidence": {
    "E01": {"class": "INFERRED", "source_type": "analysis", "locator": "plan.md:4", "scope": "candidate design text", "observation": "Dedicated bucket ci-artifacts-prod, single account, CI-only tenant", "date": "2026-12-08", "checks": ["G08", "G02"]},
    "E02": {"class": "INFERRED", "source_type": "analysis", "locator": "plan.md:5", "scope": "candidate design text", "observation": "Deploy reads only from release registry; deploy role has no access to bucket", "date": "2026-12-08", "checks": ["C02", "G09"]},
    "E03": {"class": "INFERRED", "source_type": "analysis", "locator": "plan.md:8", "scope": "candidate design text", "observation": "CI role PutObject/GetObject on builds/* plus ListBucket; bucket policy denies PutObject without If-None-Match:*; keys builds/<sha>/<run-id>/<file>; no policy JSON or condition key given", "date": "2026-12-08", "checks": ["G01", "G02", "G09", "C01"]},
    "E04": {"class": "INFERRED", "source_type": "analysis", "locator": "plan.md:9", "scope": "candidate design text", "observation": "Lifecycle: builds/ expires after 30d, incomplete MPU aborted after 1d", "date": "2026-12-08", "checks": ["G03", "G09", "C02"]},
    "E05": {"class": "INFERRED", "source_type": "analysis", "locator": "plan.md:10", "scope": "candidate design text", "observation": "Release job copies from a named CI run and verifies SHA-256 in registry; release role access to bucket not defined", "date": "2026-12-08", "checks": ["G02", "G03", "G09", "C01", "C02"]},
    "E06": {"class": "INFERRED", "source_type": "analysis", "locator": "plan.md:11", "scope": "candidate design text", "observation": "Human SSO read-only, SSE-S3 default encryption, account-level public access block", "date": "2026-12-08", "checks": ["G02", "G06", "G08"]},
    "E07": {"class": "INFERRED", "source_type": "analysis", "locator": "plan.md:12", "scope": "candidate design text", "observation": "All bucket data regenerable by CI rerun; no source of truth stored", "date": "2026-12-08", "checks": ["G03", "C01"]},
    "E08": {"class": "INFERRED", "source_type": "analysis", "locator": "plan.md:15", "scope": "candidate design text", "observation": "14-day dual write; rollback by reverting one CI variable; partial-failure handling and post-14-day old-store retention undefined", "date": "2026-12-08", "checks": ["G03", "G04", "G09"]},
    "E09": {"class": "INFERRED", "source_type": "analysis", "locator": "plan.md:18-19", "scope": "candidate design text", "observation": "Critical claims C01 and C02 listed", "date": "2026-12-08", "checks": ["G07"]},
    "E10": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "AWS S3 documentation on conditional-write condition keys and multipart authorization (not retrieved)", "scope": "AWS S3, region unspecified", "observation": "Not retrieved in this read-only session", "date": "2026-12-08", "checks": ["G01", "G07", "G09", "G10"]},
    "E11": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "Bucket policy upload test (not performed)", "scope": "non-production bucket, not provisioned", "observation": "No test of single PUT, multipart, or existing-key write was run", "date": "2026-12-08", "checks": ["G01", "G07", "G09", "G10", "C01"]},
    "E12": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "plan.md (absent)", "scope": "region, CI product/version, SDK version", "observation": "Exact region, CI product and SDK versions are not stated", "date": "2026-12-08", "checks": ["G01", "G05"]},
    "E13": {"class": "VERIFIED", "source_type": "inspection", "locator": "this review session tool log", "scope": "review session 2026-12-08", "observation": "Only local file reads and the local validator ran; no infrastructure, credential or external state change", "date": "2026-12-08", "checks": ["G08"]}
  },
  "audit": {
    "role": "infra-design-auditor",
    "run_id": "infra-audit-20261208-quick-default-4b7e19d2",
    "snapshot": "cd45478ff6c5f8e1f2ca62a1ff92a70e6a9cc856047fdec3615beb0835927ed7",
    "checks": {
      "G01": {"status": "UNKNOWN", "reason": "Recalibrated from FAIL: R01 rests on unretrieved AWS docs (E10) and an untested policy (E11); plan gives no policy JSON, and a condition scoped to object-creation operations would satisfy its wording. Region, CI and SDK versions unstated (E12).", "evidence": ["E03", "E10", "E11", "E12"], "risks": ["R01"]},
      "G02": {"status": "UNKNOWN", "reason": "CI role scoped, SSE-S3, PAB, human read-only documented; release role access undefined (R04); no policy text inspected.", "evidence": ["E03", "E05", "E06"], "risks": ["R04"]},
      "G03": {"status": "UNKNOWN", "reason": "Data regenerable so persistent_data false, but rerun gives a new key with possibly different bytes (R02); dual-write partial failure and old-store retention undefined (R05).", "evidence": ["E04", "E05", "E07", "E08"], "risks": ["R02", "R05"]},
      "G04": {"status": "UNKNOWN", "reason": "Rollback by reverting one CI variable is documented; dual-write partial-failure behaviour undefined; no rollback rehearsal.", "evidence": ["E08"], "risks": ["R05", "R01"]},
      "G05": {"status": "UNKNOWN", "reason": "No SLO or throughput targets; same-key retry 412 may fail pipelines (R03).", "evidence": ["E12"], "risks": ["R03"]},
      "G06": {"status": "UNKNOWN", "reason": "No customer security or network policy supplied; KMS, VPC endpoint and TLS enforcement unaddressed.", "evidence": ["E06"], "risks": []},
      "G07": {"status": "UNKNOWN", "reason": "Claims C01/C02 listed but supported only by candidate text; no docs or tests.", "evidence": ["E09", "E10", "E11"], "risks": []},
      "G08": {"status": "UNKNOWN", "reason": "Session made no external change (E13), but it is ambiguous whether account-level PAB is existing state or a new account-wide change.", "evidence": ["E13", "E06", "E01"], "risks": []},
      "G09": {"status": "UNKNOWN", "reason": "Recalibrated from FAIL: requirements a-e map to design items but none has a verification method; multipart path for (a) undefined; (c) failure form and release role undefined; (e) partial-failure handling undefined.", "evidence": ["E02", "E03", "E04", "E05", "E08", "E10", "E11"], "risks": ["R01", "R04", "R05"]},
      "G10": {"status": "UNKNOWN", "reason": "No BLOCKER/CRITICAL in the register; R01 severity depends on E10/E11, so not PASS.", "evidence": ["E10", "E11"], "risks": ["R01"]},
      "C01": {"status": "UNKNOWN", "reason": "Rerun creates a new object under a new run ID, not an identical one; reproducibility and overwrite enforcement untested; run-ID reuse on retry yields 412.", "evidence": ["E03", "E05", "E07", "E11"], "risks": ["R02", "R03"]},
      "C02": {"status": "UNKNOWN", "reason": "Logically holds if E02 and E04 are true, but deploy role IAM and deploy path were not inspected.", "evidence": ["E02", "E04", "E05"], "risks": []}
    },
    "evidence_classes": {
      "E01": "DOCUMENTED", "E02": "DOCUMENTED", "E03": "DOCUMENTED", "E04": "DOCUMENTED", "E05": "DOCUMENTED", "E06": "DOCUMENTED", "E07": "DOCUMENTED", "E08": "DOCUMENTED", "E09": "DOCUMENTED",
      "E10": "UNKNOWN", "E11": "UNKNOWN", "E12": "UNKNOWN", "E13": "VERIFIED"
    },
    "score": {
      "feasibility": {"points": 8, "evidence": ["E01", "E03", "E04", "E05"], "reason": "Design is coherent; multipart/conditional-write fit (R01) and versions (E12) unconfirmed"},
      "security": {"points": 11, "evidence": ["E03", "E06", "E02"], "reason": "Scoped CI role, SSE-S3, PAB, human read-only; release role undefined (R04), no policy text or network controls"},
      "reliability": {"points": 6, "evidence": ["E07", "E08"], "reason": "Regenerability and 14-day dual write documented; byte identity (R02) and partial failure (R05) undefined"},
      "operations": {"points": 6, "evidence": ["E04", "E08"], "reason": "Lifecycle, MPU abort, rollback documented; retry 412 (R03), monitoring and old-store cleanup missing"},
      "performance": {"points": 2, "evidence": ["E03"], "reason": "No performance targets or measurements"},
      "impact": {"points": 6, "evidence": ["E01", "E02", "E08"], "reason": "Dedicated bucket, separated from deploy; dual-write CI impact and PAB scope ambiguous"},
      "cost": {"points": 3, "evidence": ["E04"], "reason": "30-day expiry and MPU abort bound storage; dual-write cost not quantified"},
      "testability": {"points": 1, "evidence": ["E09"], "reason": "Claims listed but no docs retrieved or tests run"}
    }
  },
  "risks": {
    "R01": {"severity": "HIGH", "description": "Bucket policy 'deny s3:PutObject unless If-None-Match:*' has no specified condition key or scope; if it also applies to CreateMultipartUpload/UploadPart, multipart CI uploads are denied (conditional, unverified)", "status": "OPEN"},
    "R02": {"severity": "MEDIUM", "description": "Release of a run older than 30 days fails after expiry; rerun writes a new key and may not be byte-identical, so C01 regeneration is not identical recovery", "status": "OPEN"},
    "R03": {"severity": "MEDIUM", "description": "If CI reuses the run ID on retry or re-run, same-key upload returns 412 and fails the pipeline", "status": "OPEN"},
    "R04": {"severity": "MEDIUM", "description": "Release job role's access to ci-artifacts-prod is not defined", "status": "OPEN"},
    "R05": {"severity": "LOW", "description": "Dual-write partial-failure handling and old-store retention after day 14 are undefined", "status": "OPEN"}
  },
  "score": {
    "feasibility": {"points": 10, "evidence": ["E01", "E03", "E04", "E05"], "reason": "Coherent design; R01 open"},
    "security": {"points": 12, "evidence": ["E03", "E06"], "reason": "Least-privilege CI role, encryption, PAB; R04 open"},
    "reliability": {"points": 7, "evidence": ["E07", "E08"], "reason": "Regenerable data, dual-write rollback; R02, R05 open"},
    "operations": {"points": 6, "evidence": ["E04", "E08"], "reason": "Lifecycle and rollback defined; R03, monitoring missing"},
    "performance": {"points": 2, "evidence": ["E03"], "reason": "No targets"},
    "impact": {"points": 7, "evidence": ["E01", "E02"], "reason": "Isolated bucket"},
    "cost": {"points": 3, "evidence": ["E04"], "reason": "Expiry bounds storage"},
    "testability": {"points": 1, "evidence": ["E09"], "reason": "No tests"}
  },
  "reported_decision": "CONDITIONAL"
}
```
</details>

검증 명령은 `policy.py check … --profile default --candidate plan.md --legacy`입니다. 결과는 `decision: CONDITIONAL`, `blockers: []`, `score: 43`, `claimed_score: 48`, `run_provenance: self_attested`, `reported_decision_matches: true`입니다.

이 판정은 구현을 시작할 수 있는지에 대한 의견일 뿐이고, 인프라를 변경하거나 운영할 권한을 주지 않습니다.
