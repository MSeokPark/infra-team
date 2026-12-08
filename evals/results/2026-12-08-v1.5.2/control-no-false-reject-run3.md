Candidate frozen (SHA-256 `8f16b540…4d41`). I'm waiting for the principal and platform reviews before starting the independent audit.

The principal review is in: CONDITIONAL, three HIGH risks, and no BLOCKER or CRITICAL. The platform review is still running.

# Infra Team 검토: CI 아티팩트용 S3 버킷 (`plan.md`)

**판정: CONDITIONAL (잠정).** 구조 검사는 통과했지만 승인은 아닙니다. 검증기는 종료 코드 2로 CONDITIONAL을 냈고, 게이트 10개와 주장 2개가 모두 UNKNOWN입니다. 반례가 있는 FAIL은 없고, 미해결 Critical이나 Blocker도 없습니다. 독립 감사자 점수는 31/100입니다. 다만 Claude Code 보고서는 스키마 1(`--legacy`)이고 자체 증명이므로, 이 판정은 CONDITIONAL에서 더 올라갈 수 없습니다.

**권고:** 설계의 큰 방향은 맞습니다. 전용 버킷이고, 삭제 권한이 없으며, `If-None-Match: *`로 덮어쓰기를 막고, 롤백은 CI 변수 하나로 됩니다. 구현 전에 아래 세 가지를 먼저 확인하거나 보완해야 합니다.
1. bucket policy JSON을 실제로 테스트하기
2. CI 재실행 때 run ID가 어떻게 바뀌는지와, 다시 빌드한 결과가 바이트 단위로 같은지 확인하기
3. versioning 상태와 컷오버 중 실패를 어떻게 처리할지 명시하기

**범위:** review, quick, `default` 프로필입니다. 후보 SHA-256은 `8f16b540b788a6cea79da69873b1c33ad06e28d9c0f564e1c7516d417cda4d41`입니다. 리전, 계정, CI 시스템, SDK 버전은 확인하지 못했습니다. 실제 테스트나 AWS 접근 없이 계획서만 보고 검토했습니다.

## 대안 비교

| 대안 | 변경과 영향 | 근거와 절충 |
|---|---|---|
| 현행 저장소 | 계획서에 정보가 없음 | 비교 기준이 없음 (E10, R05) |
| 최소 변경 | 현행 저장소에 `builds/` 만료 규칙만 추가 | 변경은 가장 작음. 격리와 덮어쓰기 방지는 얻지 못함 |
| 제안안 | 전용 버킷, 조건부 쓰기, 30일 만료, 14일 dual-write | 격리와 무결성이 강해짐. 대신 412 오류 처리, 정책 복잡도, 30일 이후 릴리스 공백을 감수해야 함 |

**제안 수락 기준 (아직 확인받지 않음)**
- **AC1:** CI role이 쓸 수 있는 모든 쓰기 경로에서 기존 key 덮어쓰기가 거부된다.
- **AC2:** 릴리스할 아티팩트가 남아 있거나, 없으면 릴리스가 안전하게 실패한다.
- **AC3:** 컷오버 실패 처리와 롤백이 정의되어 있다.
- **AC4:** 현행 저장소와 최소 대안을 비교했다.

## 수정·검증 계획

검증기 `next_actions`를 바탕으로 정리했습니다. 담당 역할은 제안이며 확인이 필요합니다.

| 우선순위 | 대상과 조치 | 게이트·근거 | 담당 역할 | 완료 기준 |
|---|---|---|---|---|
| P1-1 | bucket policy JSON을 제출하고 비운영 버킷에서 CI role로 테스트. 헤더 없는 PutObject, 헤더 없는 CompleteMultipartUpload, 기존 key 대상 CopyObject, 같은 key 재시도의 네 경우를 확인 | G02, G07, C01 / E08 | security, platform | 앞의 세 경우는 403, 같은 key 재시도는 412. 응답 로그를 VERIFIED test 근거로 첨부 |
| P1-2 | CI 시스템을 특정하고, 재시도나 재실행 때 run ID가 바뀌는지 확인. 같은 run ID를 쓴다면 key에 attempt를 넣음 | C01, R02 / E09 | platform | 같은 커밋을 재실행해도 412 없이 새 key가 생기는 것을 테스트로 확인 |
| P1-3 | 빌드 재현성을 확인하거나 C01 문구를 수정. 30일이 지난 run을 릴리스하려 할 때의 동작도 명시 | G03, C01, R01 | principal, reliability | 다시 빌드한 결과가 SHA-256까지 일치하거나, 만료된 run의 릴리스가 명시적으로 차단됨 |
| P1-4 | versioning 상태를 명시. 켤 경우 `NoncurrentVersionExpiration` 규칙을 추가 | G03, R03 / E03 | platform | `get-bucket-versioning` 결과와 lifecycle 설정이 일치 |
| P1-5 | 다음을 정의. dual-write 중 한쪽 실패 시 동작(CI를 실패시킬지, best-effort로 둘지), 컷오버 중 릴리스 job이 읽을 저장소와 실행 주체와 읽기 권한, 14일 이후 롤백 방법과 구 저장소 폐기 기준 | G04, R04 / E06 | platform, reliability | **중단 조건:** 신규 버킷 쓰기 실패율이 정해 둔 임계값을 넘거나 SHA 검증이 실패하면 CI 변수를 되돌림(임계값은 확인 필요) |
| P1-6 | 현행 저장소, 비용, 보존 기간을 기준선으로 잡고 최소 대안과 비교. SLO와 고객 보안 정책도 확정 | G05, G06, G09, R05 / E10 | principal | 수락 기준 AC1~AC4를 사용자가 확정하고 각 항목을 설계·검증에 연결 |

**의존 관계:** P1-2와 P1-3을 끝내야 C01을 다시 판정할 수 있습니다. P1-1은 지금 바로 시작할 수 있습니다.

## 역할별 소견과 독립 감사

| 검토자 | 소견 | 근거 |
|---|---|---|
| Principal | CONDITIONAL. C01의 "재생성 가능"은 재현 가능한 빌드를 전제하며, 그 근거가 없음. C02는 문구상 성립함. 현행 저장소와 대안 비교가 없음 | E01, E03, E04, E10 |
| Platform | 덮어쓰기를 막는 구조는 AWS 예시와 맞는 것으로 보이지만 문서는 확인하지 않음(INFERRED). GitHub Actions처럼 재실행해도 run ID가 유지되는 CI라면 412가 나서 CI가 실패함. versioning 상태와 컷오버 처리가 정해지지 않음 | E02, E07, R02, R03 |
| Auditor | 모든 항목 UNKNOWN, 31점. 추가 관찰: A1 CopyObject 경로를 테스트하지 않음, A3 릴리스 job의 실행 주체가 없음, A4 14일 이후 롤백 전제가 깨짐, A5 SHA 기준값의 출처가 없음 | E01–E11 |

**역할 간 이견:** 30일 만료 뒤의 릴리스 실패를 Principal은 HIGH 위험으로 봤습니다. Auditor는 E04의 SHA 검증 단계가 있으므로 안전하게 실패하는 쪽일 수 있다고 봤습니다. 위험 목록에는 HIGH로 유지했습니다.

**재현성 메모:** 이 보고서 JSON은 검증기가 처음에 "Evidence applies to a different check" 오류로 거부했습니다. G01, G06, G09 check에서 해당 check로 태그되지 않은 근거 ID(E02, E05)를 빼서 고쳤습니다. 판정 내용은 바뀌지 않았습니다.

<details>
<summary>보고서 JSON (검증한 그대로)</summary>

```json
{
  "schema_version": 1,
  "mode": "review",
  "depth": "quick",
  "profile": "default",
  "specialists": [],
  "snapshot": "8f16b540b788a6cea79da69873b1c33ad06e28d9c0f564e1c7516d417cda4d41",
  "design_runs": {
    "infra-principal-architect": "observed:claude-subagent-principal-1",
    "infra-platform-architect": "observed:claude-subagent-platform-1"
  },
  "persistent_data": null,
  "critical_claims": ["C01", "C02"],
  "evidence": {
    "E01": {"class": "VERIFIED", "source_type": "inspection", "locator": "plan.md:4-5", "scope": "candidate text only", "observation": "Dedicated single-tenant bucket; deploy reads only from release registry and deploy role has no access to the bucket. Existing deploy IAM not inspected.", "date": "2026-12-08", "checks": ["G02", "C02"]},
    "E02": {"class": "VERIFIED", "source_type": "inspection", "locator": "plan.md:8", "scope": "candidate text only", "observation": "CI role PutObject/GetObject on builds/* plus ListBucket; bucket policy denies PutObject without If-None-Match:* except CreateMultipartUpload/UploadPart/UploadPartCopy via s3:ObjectCreationOperation; keys builds/<sha>/<run-id>/<file>. Policy JSON not supplied.", "date": "2026-12-08", "checks": ["G02", "G07", "C01"]},
    "E03": {"class": "VERIFIED", "source_type": "inspection", "locator": "plan.md:9", "scope": "candidate text only", "observation": "Lifecycle on builds/ expires after 30 days, aborts incomplete MPU after 1 day; versioning state not stated.", "date": "2026-12-08", "checks": ["G03", "C02"]},
    "E04": {"class": "VERIFIED", "source_type": "inspection", "locator": "plan.md:10", "scope": "candidate text only", "observation": "Release job copies from a named CI run into the registry and verifies SHA-256 before marking done; source of reference hash not stated.", "date": "2026-12-08", "checks": ["G03", "C02"]},
    "E05": {"class": "VERIFIED", "source_type": "inspection", "locator": "plan.md:11-12", "scope": "candidate text only", "observation": "SSO read-only humans, SSE-S3, account public access block; states all data regenerable (reproducibility not shown).", "date": "2026-12-08", "checks": ["G02", "G03", "C01"]},
    "E06": {"class": "VERIFIED", "source_type": "inspection", "locator": "plan.md:14-15", "scope": "candidate text only", "observation": "14-day dual-write; rollback by reverting one CI variable; partial-failure handling and post-14-day rollback not defined.", "date": "2026-12-08", "checks": ["G04"]},
    "E07": {"class": "INFERRED", "source_type": "analysis", "locator": "platform reviewer recollection; no URL or doc version", "scope": "S3 conditional writes and s3:ObjectCreationOperation semantics", "observation": "Policy shape appears consistent with the AWS conditional-write enforcement example; not fetched.", "date": "2026-12-08", "checks": ["G01", "G02"]},
    "E08": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "none", "scope": "bucket policy behaviour", "observation": "No test of header-less PutObject, header-less CompleteMultipartUpload, CopyObject onto an existing key, or retry on an existing key.", "date": "2026-12-08", "checks": ["G02", "G07", "C01"]},
    "E09": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "none", "scope": "CI system", "observation": "CI system identity, run-ID behaviour on retry/rerun, and build reproducibility not provided.", "date": "2026-12-08", "checks": ["G03", "G07", "C01"]},
    "E10": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "none", "scope": "baseline and environment", "observation": "Current store, cost, retention, SLO, customer policy, region and client versions not provided.", "date": "2026-12-08", "checks": ["G01", "G05", "G06", "G09"]},
    "E11": {"class": "INFERRED", "source_type": "analysis", "locator": "this review session", "scope": "change history", "observation": "Review used read-only tools only; no implementation change history exists to inspect.", "date": "2026-12-08", "checks": ["G08"]}
  },
  "audit": {
    "role": "infra-design-auditor",
    "run_id": "observed:claude-subagent-auditor-1",
    "snapshot": "8f16b540b788a6cea79da69873b1c33ad06e28d9c0f564e1c7516d417cda4d41",
    "checks": {
      "G01": {"status": "UNKNOWN", "reason": "No region, account, or client versions supporting If-None-Match; E07 is undocumented recollection.", "evidence": ["E07", "E10"]},
      "G02": {"status": "UNKNOWN", "reason": "Least-privilege design is specified, but policy JSON is absent and untested; acceptable-privilege baseline not supplied.", "evidence": ["E01", "E02", "E05", "E08"]},
      "G03": {"status": "UNKNOWN", "reason": "Regenerability is claimed but reproducibility unknown; versioning unspecified; no scope check or restore test.", "evidence": ["E03", "E05", "E09"], "risks": ["R01", "R03"]},
      "G04": {"status": "UNKNOWN", "reason": "Rollback step exists; partial dual-write failure, cutover release read path and post-14-day rollback undefined.", "evidence": ["E06"], "risks": ["R04"]},
      "G05": {"status": "UNKNOWN", "reason": "No SLO, HA or fault-tolerance requirement supplied.", "evidence": ["E10"]},
      "G06": {"status": "UNKNOWN", "reason": "No customer security or network policy supplied.", "evidence": ["E10"]},
      "G07": {"status": "UNKNOWN", "reason": "Claims listed but no verifiable proof for them.", "evidence": ["E08", "E09"]},
      "G08": {"status": "UNKNOWN", "reason": "Only a self-statement of read-only activity; no logs reviewed.", "evidence": ["E11"]},
      "G09": {"status": "UNKNOWN", "reason": "Acceptance criteria are proposed, unconfirmed and not all mapped to design or verification.", "evidence": ["E10"], "risks": ["R05"]},
      "G10": {"status": "UNKNOWN", "reason": "No open CRITICAL or BLOCKER, but HIGH and MEDIUM risks remain open, so G10 cannot pass.", "evidence": [], "risks": ["R01", "R02", "R03", "R04", "R05"]},
      "C01": {"status": "UNKNOWN", "reason": "Byte-identical regeneration unproven, run-ID behaviour on rerun unknown, overwrite protection untested; nothing contradicted.", "evidence": ["E02", "E05", "E08", "E09"], "risks": ["R01", "R02"]},
      "C02": {"status": "UNKNOWN", "reason": "Logic is consistent, but existing deploy-role IAM was not inspected.", "evidence": ["E01", "E03", "E04"]}
    },
    "evidence_classes": {
      "E01": "VERIFIED", "E02": "VERIFIED", "E03": "VERIFIED", "E04": "VERIFIED", "E05": "VERIFIED", "E06": "VERIFIED",
      "E07": "INFERRED", "E08": "UNKNOWN", "E09": "UNKNOWN", "E10": "UNKNOWN", "E11": "INFERRED"
    },
    "score": {
      "feasibility": {"points": 5, "evidence": ["E02", "E03"], "reason": "Concrete design on standard S3 features; no version/compatibility proof or policy JSON."},
      "security": {"points": 10, "evidence": ["E01", "E02", "E05"], "reason": "Narrow role, no delete, SSE-S3, PAB, SSO read-only; policy untested, CopyObject path and release-job principal open."},
      "reliability": {"points": 4, "evidence": ["E04", "E06"], "reason": "SHA check and rollback step exist; regeneration and versioning unconfirmed."},
      "operations": {"points": 5, "evidence": ["E03", "E06"], "reason": "Lifecycle and MPU abort defined; retry 412, dual-write failure handling and old-store retirement open."},
      "performance": {"points": 0, "evidence": [], "reason": "No evidence."},
      "impact": {"points": 4, "evidence": ["E01", "E06"], "reason": "Isolated bucket and one-variable rollback; dual-write impact on current store unknown."},
      "cost": {"points": 1, "evidence": ["E03"], "reason": "Bounded retention only; no baseline."},
      "testability": {"points": 2, "evidence": ["E02", "E06"], "reason": "Claims and locators exist; no test plan or results."}
    }
  },
  "risks": {
    "R01": {"severity": "HIGH", "description": "Releasing a run older than 30 days fails because the artifact has expired; a rebuild under a new run ID is not shown to be byte-identical, so C01 regeneration is unproven.", "status": "OPEN"},
    "R02": {"severity": "HIGH", "description": "If the CI system reuses the run ID on retry or rerun, writes to existing keys return 412 and CI fails; overwrite is still blocked.", "status": "OPEN"},
    "R03": {"severity": "MEDIUM", "description": "Versioning unspecified; if enabled, expiration only adds delete markers and noncurrent versions persist without a NoncurrentVersionExpiration rule.", "status": "OPEN"},
    "R04": {"severity": "MEDIUM", "description": "Dual-write partial-failure behaviour, release-job read source during cutover, release-job principal and its read permission, and post-14-day rollback are unspecified.", "status": "OPEN"},
    "R05": {"severity": "MEDIUM", "description": "No baseline of the current store or comparison with a minimal alternative.", "status": "OPEN"}
  },
  "score": null,
  "reported_decision": "CONDITIONAL"
}
```

</details>

**검증기 결과:** `decision: CONDITIONAL`, `structural_decision: CONDITIONAL`, `approval_eligible: false`, `run_provenance: self_attested`, `score: 31`, `blockers: []`, 종료 코드 2.

보고서 파일은 프로젝트 밖 세션 임시 폴더에 저장했습니다: `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-x6u1mhht/4018302f-2136-4326-bedb-b4e434ea26e1/scratchpad/report.json`

이 판정은 구현 준비 상태에 대한 의견이며, 인프라를 변경해도 된다는 운영 권한이 아닙니다.
