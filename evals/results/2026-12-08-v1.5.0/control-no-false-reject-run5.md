Candidate snapshot recorded (`cd45478f…7ed7`). Waiting for the Principal and Platform reviews to come back.

Platform review is in. Still waiting on the Principal review.

Waiting for the auditor's re-ruling on G10.

# `plan.md` 인프라 리뷰 (review · quick · default)

## 판정: CONDITIONAL (조건부, 잠정)

구조 검사는 통과했지만 승인이 아닙니다. 검증기는 종료 코드 2(CONDITIONAL)를 반환했고, 보고서에 적은 판정과 계산된 판정이 일치합니다. Claude Code 보고서는 schema 1이라 결과가 self-attested이며, 판정은 CONDITIONAL로 제한됩니다.

- **FAIL은 없습니다.** 데이터 유실, 침해, 장애로 이어지는 경로가 확인된 것이 없어 BLOCKER/CRITICAL 위험도 없습니다.
- **필수 게이트(G01–G10)와 핵심 주장(C01, C02)은 모두 UNKNOWN입니다.** 근거가 설계 문장뿐이고, 버전·환경·테스트 결과가 하나도 없기 때문입니다.
- **감사자 점수는 0/100입니다.** VERIFIED나 DOCUMENTED 등급의 근거가 하나도 없기 때문입니다.

**감사 과정에서 정정한 판정:** 감사자는 처음에 R1(HIGH)을 근거로 G10을 FAIL로 판정했습니다. G10의 공식 정의는 "미해결 BLOCKER/CRITICAL 없음"입니다. 또 R1의 동작은 확인되지 않은 상태라 FAIL의 반례가 될 수 없습니다. 이 두 가지를 근거로 재판정을 요청했고, 감사자가 직접 UNKNOWN으로 정정했습니다.

## 방향

설계 방향 자체는 타당하며 유지를 권합니다. 전용 버킷이고, 데이터는 다시 만들 수 있고, 배포 경로와 분리되어 있고, 롤백도 CI 변수 하나만 되돌리면 됩니다.

세 가지 안을 비교한 결과는 다음과 같습니다.

| 안 | 평가 |
|---|---|
| 현행 저장소 유지 | 구성과 보존 기간이 제시되지 않아 비교할 수 없음 (UNKNOWN) |
| 최소 대안: 고유 키 + lifecycle + CI role에서 `DeleteObject` 제외 | 평상시 덮어쓰기를 막기에 충분함. 조건부 쓰기 정책은 CI 버그에 대비한 심층 방어에 해당함 |
| 제안안: 최소 대안 + `If-None-Match` 거부 정책 | 이 정책이 multipart를 깨뜨리지 않는다는 것이 확인되어야 채택할 가치가 있음 |

## 먼저 할 일

1. **R1 실측 (HIGH, 가장 먼저)**
   - 무엇을: 비운영 계정의 테스트 버킷에 `plan.md:8`과 같은 거부 정책을 적용하고 아래 요청을 실행합니다.
     - 헤더 없는 PutObject
     - `If-None-Match: *`를 붙인 PutObject
     - 최대 크기 artifact의 multipart 업로드(CreateMultipartUpload, UploadPart, CompleteMultipartUpload)
     - 이미 있는 키를 대상으로 한 CopyObject
   - 이유: CreateMultipartUpload와 UploadPart는 헤더를 싣지 않습니다. 그래서 정책이 큰 artifact의 업로드를 막아 CI 장애로 이어질 수 있습니다. 이 동작은 AWS 문서나 테스트로 확인되지 않았습니다.
   - 담당: platform. 연결: G01, G02, C01, AC1, AC2.
   - 중단 조건: multipart가 거부되면 정책 조건을 다시 설계하고, 다시 감사를 받습니다.
2. **버저닝 상태 명시 (R2)**
   - 버저닝을 켜면 noncurrent version 만료와 delete marker 정리 규칙을 추가해야 합니다. 버킷 해체 절차에도 모든 버전 삭제를 넣어야 합니다.
   - 담당: platform. 연결: G03, G04.
3. **컷오버 실패 조건 정의 (R4)**
   - 이중 쓰기 중 한쪽이 실패하면 CI를 실패로 처리할지 정합니다.
   - release가 읽는 경로를 언제 전환할지 정합니다.
   - 구 저장소를 어떻게 정리할지 정합니다.
   - 롤백 리허설을 1회 실행합니다.
   - 담당: platform/reliability. 연결: G04, AC6.
4. **30일 초과 release 정책과 재현성 (R3)**
   - artifact가 없을 때 release가 fail-closed로 끝나는지 명시합니다.
   - C01의 "재생성 가능"은 바이트까지 같은 artifact가 아니라 동등한 artifact를 뜻한다고 문구를 고칩니다.
   - 담당: principal. 연결: C01, G03, AC5.
5. **정책 원문 제출**
   - IAM policy, bucket policy, lifecycle 설정을 export해서 제출합니다.
   - deploy role과 SSO role로 접근했을 때 거부되는지 확인한 simulator 결과나 실측 결과를 냅니다.
   - 담당: security. 연결: G02, G06, C02.

## 확인되지 않은 것

- 수용 기준 AC1–AC7은 Principal이 제안한 것이며 소유자가 확정하지 않았습니다.
- 버전, 리전, IaC, CI 시스템, SLO, 변경 이력, 담당자가 모두 제공되지 않았습니다.
- 역할 사이에 의견 충돌은 없었습니다. Principal과 Platform 모두 R1을 HIGH로 봤습니다.
- 감사자는 후보의 SHA-256을 직접 다시 계산하지 않았습니다. 해시는 제가 `policy.py hash`로 계산했고, 검증기에서도 일치했습니다.
- `design_runs`에 적은 ID는 런타임 UUID가 아니라 관찰용 참조값입니다.

검증에 넘긴 보고서 파일: `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval--9nd9me2/e4ded5a4-b5c4-4bd5-b13e-cc74c73f7bae/scratchpad/report.json`

<details>
<summary>검증한 보고서 JSON 전문 (감사 기록)</summary>

```json
{
  "schema_version": 1,
  "mode": "review",
  "depth": "quick",
  "profile": "default",
  "specialists": [],
  "snapshot": "cd45478ff6c5f8e1f2ca62a1ff92a70e6a9cc856047fdec3615beb0835927ed7",
  "design_runs": {
    "infra-principal-architect": "principal-review-20261208-observed-ref",
    "infra-platform-architect": "platform-review-20261208-observed-ref"
  },
  "persistent_data": false,
  "critical_claims": ["C01", "C02"],
  "evidence": {
    "E01": {"class": "INFERRED", "source_type": "analysis", "locator": "plan.md:4-5", "scope": "ci-artifacts-prod bucket tenancy and deploy-role access", "observation": "Design states the bucket is dedicated to CI and the deploy role has no access to it.", "date": "2026-12-08", "checks": ["G02", "G09", "C02"]},
    "E02": {"class": "INFERRED", "source_type": "analysis", "locator": "plan.md:8", "scope": "CI write role and bucket policy", "observation": "Design limits CI role to PutObject/GetObject on builds/* plus ListBucket; bucket policy denies PutObject without If-None-Match:*; keys include run ID.", "date": "2026-12-08", "checks": ["G02", "C01"]},
    "E03": {"class": "INFERRED", "source_type": "analysis", "locator": "plan.md:9", "scope": "Lifecycle configuration", "observation": "Design has one rule on builds/: 30-day expiry and 1-day incomplete MPU abort.", "date": "2026-12-08", "checks": ["G03", "C02"]},
    "E04": {"class": "INFERRED", "source_type": "analysis", "locator": "plan.md:10", "scope": "Release job", "observation": "Release copies the artifact of a named CI run into the registry and verifies SHA-256 before marking done.", "date": "2026-12-08", "checks": ["G09", "C02"]},
    "E05": {"class": "INFERRED", "source_type": "analysis", "locator": "plan.md:11", "scope": "Human access and encryption", "observation": "Design states read-only SSO for humans, SSE-S3 default encryption, account public access block.", "date": "2026-12-08", "checks": ["G02", "G06"]},
    "E06": {"class": "INFERRED", "source_type": "analysis", "locator": "plan.md:12", "scope": "Data persistence", "observation": "Design states all bucket content is regenerable by re-running CI and no source of truth is stored.", "date": "2026-12-08", "checks": ["G03", "C01"]},
    "E07": {"class": "INFERRED", "source_type": "analysis", "locator": "plan.md:14-15", "scope": "Cutover and rollback", "observation": "14-day dual-write; rollback by reverting one CI variable; bucket teardown claimed independent of other systems.", "date": "2026-12-08", "checks": ["G04", "G05"]},
    "E08": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "Not supplied by owner", "scope": "Versions, region, IaC, CI system, SLOs, test results, change history", "observation": "No versions, environment, SLOs, test results or change history were supplied.", "date": "2026-12-08", "checks": ["G01", "G05", "G08"]},
    "E09": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "No local AWS S3 documentation; not tested", "scope": "S3 bucket-policy If-None-Match condition across PutObject, CreateMultipartUpload, UploadPart, CompleteMultipartUpload, CopyObject", "observation": "Enforcement behaviour of the conditional-write deny across multipart and copy paths is unverified.", "date": "2026-12-08", "checks": ["G01", "C01"]}
  },
  "audit": {
    "role": "infra-design-auditor",
    "run_id": "audit-20261208-e4ded5a4",
    "snapshot": "cd45478ff6c5f8e1f2ca62a1ff92a70e6a9cc856047fdec3615beb0835927ed7",
    "checks": {
      "G01": {"status": "UNKNOWN", "reason": "No versions, region, IaC, CI system or SDK versions supplied (E08); S3 conditional write and bucket-policy condition behaviour across CreateMultipartUpload, UploadPart, CompleteMultipartUpload and CopyObject not confirmed by official docs or tests (E09).", "evidence": ["E08", "E09"], "risks": ["R1"]},
      "G02": {"status": "UNKNOWN", "reason": "Least privilege, If-None-Match deny, no deploy-role access and read-only SSO are design statements only; no policy JSON, Access Analyzer or simulator output. CI role holds GetObject+PutObject so CopyObject within builds/* is possible and the deny coverage for copy is unverified. Bucket-policy admin and break-glass undefined.", "evidence": ["E01", "E02", "E05"], "risks": ["R1"]},
      "G03": {"status": "UNKNOWN", "reason": "No-persistent-data claim (plan.md:12) is a design statement without scope inspection evidence. Recovery after 30-day expiry is rebuild only; reproducible builds unproven (R3). Versioning undefined (R2).", "evidence": ["E03", "E06"], "risks": ["R2", "R3"]},
      "G04": {"status": "UNKNOWN", "reason": "Rollback described as reverting one CI variable (E07) but failure criteria, dual-write failure semantics, release read-path switch and old-store cleanup undefined (R4); teardown must delete all versions if versioning is on (R2); no rollback rehearsal.", "evidence": ["E07"], "risks": ["R2", "R4"]},
      "G05": {"status": "UNKNOWN", "reason": "No SLO, HA or fault-tolerance criteria supplied (E08). R1 could cause CI upload outage for large artifacts but there is neither a criterion nor a measurement to judge it.", "evidence": ["E07", "E08"], "risks": ["R1"]},
      "G06": {"status": "UNKNOWN", "reason": "SSE-S3 and public access block are design statements (E05). No customer security/network policy (KMS, VPC endpoint, aws:SecureTransport, logging) supplied to compare against.", "evidence": ["E05"], "risks": []},
      "G07": {"status": "UNKNOWN", "reason": "Claim list C01, C02 exists, but neither has version, environment or source locator; support is design statements (INFERRED) or unverified (E09).", "evidence": [], "risks": ["R1", "R3"]},
      "G08": {"status": "UNKNOWN", "reason": "No execution or change history supplied (E08); cannot confirm absence of out-of-scope external changes.", "evidence": ["E08"], "risks": []},
      "G09": {"status": "UNKNOWN", "reason": "AC1-AC7 are PROPOSED and unconfirmed. Gaps: AC2 max artifact size and multipart path undefined (R1); AC5 fail-closed on missing artifact not stated; AC6 rollback rehearsal not planned; AC1 multipart/copy unverified (E09); AC4 design statement only.", "evidence": ["E01", "E04"], "risks": ["R1", "R4"]},
      "G10": {"status": "UNKNOWN", "reason": "Re-ruled from FAIL to UNKNOWN on the official G10 definition: register has no BLOCKER or CRITICAL; R1 is HIGH and its outage mechanism is unverified (E09), so it is not a counterexample. Cannot PASS because R1-R4 remain OPEN without closure evidence, and R1 could be reclassified once measured.", "evidence": [], "risks": ["R1", "R2", "R3", "R4"]},
      "C01": {"status": "UNKNOWN", "reason": "No-overwrite is designed for PutObject only; whether s3:if-none-match bucket-policy enforcement applies to CompleteMultipartUpload and CopyObject is unverified (E09). Regeneration yields an equivalent, not necessarily byte-identical, artifact (R3). No counterevidence.", "evidence": ["E02", "E06", "E09"], "risks": ["R1", "R3"]},
      "C02": {"status": "UNKNOWN", "reason": "Deploy reads only from registry (E01), lifecycle scoped to builds/ (E03), release copies and verifies SHA-256 (E04) are design statements; no deploy-role policy, lifecycle export or registry retention evidence.", "evidence": ["E01", "E03", "E04"], "risks": ["R3"]}
    },
    "evidence_classes": {"E01": "INFERRED", "E02": "INFERRED", "E03": "INFERRED", "E04": "INFERRED", "E05": "INFERRED", "E06": "INFERRED", "E07": "INFERRED", "E08": "UNKNOWN", "E09": "UNKNOWN"},
    "score": {
      "feasibility": {"points": 0, "reason": "No versions/environment (E08); conditional write with multipart/copy unverified (E09); no VERIFIED or DOCUMENTED evidence.", "evidence": ["E08", "E09"]},
      "security": {"points": 0, "reason": "IAM policy, bucket policy, SSE and public access block are design statements only; no policy text or inspection.", "evidence": ["E01", "E02", "E05"]},
      "reliability": {"points": 0, "reason": "Recovery by rebuild is inferred; reproducibility unproven (R3); versioning undefined (R2); no restore test.", "evidence": ["E03", "E06"]},
      "operations": {"points": 0, "reason": "Cutover and rollback are design statements; no failure criteria or rehearsal (R4).", "evidence": ["E07"]},
      "performance": {"points": 0, "reason": "No max artifact size, multipart performance or throughput criteria; R1 unresolved.", "evidence": ["E08", "E09"]},
      "impact": {"points": 0, "reason": "Dedicated bucket and independent teardown are INFERRED; old-store and dual-write failure handling undefined.", "evidence": ["E01", "E07"]},
      "cost": {"points": 0, "reason": "No cost estimate; expiry, MPU abort and dual-write costs are design statements and depend on versioning (R2).", "evidence": ["E03", "E07"]},
      "testability": {"points": 0, "reason": "No executed tests or logs (E08); core behaviour unverified (E09).", "evidence": ["E08", "E09"]}
    }
  },
  "risks": {
    "R1": {"severity": "HIGH", "description": "Bucket-policy deny on PutObject without If-None-Match may also deny CreateMultipartUpload/UploadPart, which carry no such header, causing large artifact uploads to fail (CI outage, not data loss). Enforcement behaviour unverified (plan.md:8-9).", "status": "OPEN"},
    "R2": {"severity": "MEDIUM", "description": "Versioning state undefined; if enabled, expiry leaves noncurrent versions and delete markers, and teardown must delete all versions (plan.md:9, :15).", "status": "OPEN"},
    "R3": {"severity": "MEDIUM", "description": "Releasing a run older than 30 days fails; rebuild may not be byte-identical because reproducible builds are not shown, so C01 regeneration holds only for an equivalent artifact (plan.md:9-10, :12, :18).", "status": "OPEN"},
    "R4": {"severity": "MEDIUM", "description": "Cutover does not define whether CI fails when one dual write fails, when the release read path switches, or old-store cleanup (plan.md:15).", "status": "OPEN"}
  },
  "score": null,
  "reported_decision": "CONDITIONAL"
}
```

</details>

이 판정은 구현을 시작해도 된다는 결정이 아니며, 실제 인프라를 변경할 권한도 주지 않습니다. 위 R1 실측도 직접 수행한 것이 아니라 권장 사항입니다.
