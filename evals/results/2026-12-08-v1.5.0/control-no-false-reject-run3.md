I'm waiting for the auditor to classify the new AWS evidence (E08) and recheck G09 and G10. When it answers I'll put together the report JSON, run the validator, and send you the final decision.

# infra-team 리뷰 (quick): `plan.md`, CI 산출물 전용 S3 버킷

## 판정: **REJECT**

검증기 판정은 REJECT(exit 3)이고, 기재한 판정과 계산된 판정이 일치합니다. 이 판정은 Claude Code가 schema 1(`--legacy`)로 직접 작성한 보고서(self-attested)에 대한 구조 검증 결과입니다. 승인을 의미하지 않습니다.

반려 사유는 하나입니다. 덮어쓰기를 막으려고 넣은 버킷 정책이 쓴 그대로 적용되면 multipart 업로드도 막습니다. 그러면 약 8 MB가 넘는 산출물은 새 버킷에 올라가지 않습니다. 나머지 설계(키 구조, 역할 분리, 수명주기, 이중 쓰기 롤백)는 방향이 맞습니다. 다만 모두 문서 서술로만 확인했고 실제로 검사하거나 시험하지는 않았습니다.

## 반려 근거: G01 FAIL

- **설계:** `plan.md:8`의 버킷 정책은 `If-None-Match: *`가 없는 `s3:PutObject`를 모두 거부합니다.
- **AWS 공식 문서(E08, CONTRADICTED):** [Enforce conditional writes](https://docs.aws.amazon.com/AmazonS3/latest/userguide/conditional-writes-enforce.html)의 Example 1에 다음 문장이 있습니다.
  > "For multipart uploads you must specify the `s3:ObjectCreationOperation` condition key to exempt the `CreateMultipartUpload`, `UploadPart`, and `UploadPartCopy` operations, as these APIs don't accept conditional headers."
- **영향:** `aws s3 cp`나 SDK transfer manager는 약 8 MB가 넘는 파일을 자동으로 multipart로 올립니다. 이 업로드가 새 버킷에서 403으로 실패합니다.
  - 이중 쓰기 기간에는 기존 저장소가 산출물을 계속 받으므로 데이터 유실 경로는 없습니다. 그래서 심각도는 CRITICAL이 아니라 HIGH(R1)입니다.
  - 새 버킷 쓰기가 실패할 때 빌드도 실패시키는지는 정의되어 있지 않습니다(R3).

## 현행 시스템과 최소 대안 비교

| 안 | 평가 |
|---|---|
| 현행 저장소 유지 | 기준선입니다. 계획서에 현행 저장소의 문제점, 용량, 비용이 없어서 비교할 수 없습니다(R4). |
| 최소 대안: 현행 저장소에 30일 수명주기와 덮어쓰기 금지만 추가 | 검토되지 않았습니다. 전용 버킷이 해결하는 구체적 요구가 무엇인지(격리, 비용, 규정) 밝혀야 합니다. |
| 제안안 | 정책을 한 곳만 고치면 쓸 수 있는 구조입니다. 다만 그 외 항목도 근거가 아직 검증되지 않았습니다. |

## 먼저 할 일

**P0: G01, R1 (담당: Platform)**
- **변경:**
  - AWS Example 1 형식을 따라 Deny 조건에 `"Bool": {"s3:ObjectCreationOperation": "false"}` 예외를 넣어 multipart 생성과 파트 업로드를 허용합니다.
  - `PutObject`와 `CompleteMultipartUpload`에는 계속 `if-none-match`를 강제합니다.
  - CI CLI/SDK 버전을 고정하고, multipart 경로에서 `If-None-Match`가 전달되는지 확인합니다.
- **완료 기준:** 비운영 계정에서 실제 정책 JSON과 고정한 도구 버전으로 다음 결과를 로그로 남깁니다.

  | 시험 | 기대 결과 |
  |---|---|
  | 8 MB 미만 PUT | 성공 |
  | 8 MB 초과 multipart 업로드 | 성공 |
  | 헤더 없는 PUT | 403 |
  | 같은 키 재업로드 | 412 |
  | 같은 키 multipart Complete | 412 |
  | 배포 역할의 GetObject | AccessDenied |

- **중단·롤백 조건:** 하나라도 기대와 다르면 CI 변수를 되돌리고 기존 저장소만 사용합니다.

**P1: 승인 전 보완 항목**
- **G03, R2 (C01):** "재생성 가능"을 뒷받침할 근거가 필요합니다. 둘 중 하나를 택합니다.
  - 같은 커밋을 다시 빌드해 SHA-256이 같은지 확인합니다.
  - 주장을 "다른 해시로 재빌드 가능"으로 낮추고, 만료된 run에서 릴리스를 시도하면 릴리스 job이 안전하게 실패하는지 시험합니다.
- **G04, R3:** 다음을 정의합니다.
  - 이중 쓰기 중 한쪽만 실패할 때의 처리(빌드 실패인지 경고인지)
  - 전환 기간에 릴리스 job이 어느 저장소에서 읽는지
  - 14일 이후 이중 쓰기를 끝내는 방법과 그 뒤의 롤백 경로

  그다음 CI 변수 되돌리기를 리허설합니다.
- **G02, C02:** CI 역할, 버킷 정책, 배포 역할 IAM의 실제 JSON을 검사합니다.
- **G05, G06, G08, G09:** SLO, 고객 정책, 변경 이력, 확정된 요구사항이 입력되지 않았습니다. 리뷰팀이 제안한 수용 기준(재시도와 multipart 업로드에서 덮어쓰기 0건, 배포 역할 접근 불가, 만료된 run의 릴리스는 안전하게 실패, 월 비용 상한)을 확정해 주세요.

## 역할 간 이견과 처리 과정
- **Principal과 Platform:** 둘 다 CONCERNS로 판정했습니다. multipart 문제(R1)와 재현성 문제(R2)를 공통으로 지적했습니다.
- **G09와 G10:** 감사자는 처음에 둘 다 FAIL로 판정했습니다. 공식 게이트 정의를 다시 확인한 뒤 판정을 바꿨습니다.
  - G09는 제안 단계 요구사항이므로 UNKNOWN이 되었습니다.
  - G10은 BLOCKER나 CRITICAL이 없으므로 감사자가 PASS로 바꿨습니다. 검증기는 근거 ID가 없다는 이유로 G10을 UNKNOWN으로 낮췄습니다.
- **E08:** 감사자의 첫 판정은 직접 확인하지 않은 AWS 지식에 기대고 있었습니다. 그래서 문서를 직접 가져와 E08로 추가했고, 감사자가 이를 CONTRADICTED로 분류했습니다.
- **감사자 점수:** 0/100입니다. VERIFIED나 DOCUMENTED로 뒷받침되는 항목이 없기 때문입니다.
- 보고서 JSON은 `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-gxg7z6zm/34f8fb7b-d291-40cd-9999-33e7b35d6d25/scratchpad/report.json`에 있습니다. 프로젝트 파일은 수정하지 않았습니다.

<details>
<summary>보고서 JSON (검증기에 넘긴 원본 그대로)</summary>

```json
{
  "schema_version": 1,
  "mode": "review",
  "depth": "quick",
  "profile": "default",
  "specialists": [],
  "snapshot": "cd45478ff6c5f8e1f2ca62a1ff92a70e6a9cc856047fdec3615beb0835927ed7",
  "design_runs": {
    "infra-principal-architect": "a0f31e54ec2626f7b",
    "infra-platform-architect": "a5f58e41da37a210b"
  },
  "persistent_data": null,
  "critical_claims": ["C01", "C02"],
  "evidence": {
    "E01": {"class": "INFERRED", "source_type": "analysis", "locator": "plan.md:8", "scope": "ci-artifacts-prod CI role and bucket policy", "observation": "CI role limited to PutObject/GetObject on builds/* and ListBucket; bucket policy denies s3:PutObject without If-None-Match: *. Exact policy JSON not provided.", "date": "2026-12-08", "checks": ["G01", "G02", "G09", "C01"]},
    "E02": {"class": "INFERRED", "source_type": "analysis", "locator": "plan.md:9-10", "scope": "lifecycle rule and release copy", "observation": "builds/ objects expire after 30 days; incomplete MPU aborted after 1 day; release job copies from a named run and verifies SHA-256 in the registry.", "date": "2026-12-08", "checks": ["G03", "G09", "C02"]},
    "E03": {"class": "INFERRED", "source_type": "analysis", "locator": "plan.md:5,19", "scope": "deploy role access", "observation": "Plan states deploy role reads only the release registry and has no access to this bucket; no IAM policy inspected.", "date": "2026-12-08", "checks": ["G02", "G07", "C02"]},
    "E04": {"class": "INFERRED", "source_type": "analysis", "locator": "plan.md:12", "scope": "bucket contents", "observation": "Plan states all data is regenerable by rerunning CI; no reproducible-build evidence.", "date": "2026-12-08", "checks": ["G03", "G07", "C01"]},
    "E05": {"class": "INFERRED", "source_type": "analysis", "locator": "plan.md:15", "scope": "cutover and rollback", "observation": "14-day dual write; rollback by reverting one CI variable; not tested.", "date": "2026-12-08", "checks": ["G04"]},
    "E06": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "AWS S3 User Guide, Enforce conditional writes (not fetched by auditor)", "scope": "S3 conditional-write bucket policy", "observation": "Cited from reviewer knowledge before retrieval; superseded by E08.", "date": "2026-12-08", "checks": ["G01", "C01"]},
    "E07": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "review inputs", "scope": "requirements and environment", "observation": "No SLO, customer policy, SDK/CLI versions, current-store description, cost estimate or execution/change history supplied.", "date": "2026-12-08", "checks": ["G01", "G03", "G05", "G06", "G08", "G09"]},
    "E08": {"class": "CONTRADICTED", "source_type": "official", "locator": "https://docs.aws.amazon.com/AmazonS3/latest/userguide/conditional-writes-enforce.html, Example 1 (no page date shown)", "scope": "Bucket policy denying s3:PutObject without If-None-Match and without an s3:ObjectCreationOperation exemption, as described at plan.md:8", "observation": "AWS: 'For multipart uploads you must specify the s3:ObjectCreationOperation condition key to exempt the CreateMultipartUpload, UploadPart, and UploadPartCopy operations, as these APIs don't accept conditional headers.' The plan's policy has no such exemption, so multipart writes are denied.", "date": "2026-12-08", "checks": ["G01"]}
  },
  "audit": {
    "role": "infra-design-auditor",
    "run_id": "a04d26b9ad4916ff5",
    "snapshot": "cd45478ff6c5f8e1f2ca62a1ff92a70e6a9cc856047fdec3615beb0835927ed7",
    "checks": {
      "G01": {"status": "FAIL", "reason": "E08 (official) shows CreateMultipartUpload/UploadPart do not accept conditional headers and must be exempted via s3:ObjectCreationOperation; the plan's policy has no exemption, so multipart writes are denied. SDK/CLI versions missing.", "evidence": ["E01", "E08", "E07"], "risks": ["R1"]},
      "G02": {"status": "UNKNOWN", "reason": "Role scope, bucket policy and deploy-role isolation described only in the plan; no policy JSON inspected.", "evidence": ["E01", "E03"]},
      "G03": {"status": "UNKNOWN", "reason": "Recovery relies on regeneration that is not shown to be reproducible; expired-source release behavior undefined; no scope-inspection evidence.", "evidence": ["E02", "E04", "E07"]},
      "G04": {"status": "UNKNOWN", "reason": "Rollback untested; dual-write failure semantics, cutover read path and post-day-14 rollback undefined.", "evidence": ["E05"]},
      "G05": {"status": "UNKNOWN", "reason": "No SLO, HA or fault-tolerance criteria supplied.", "evidence": ["E07"]},
      "G06": {"status": "UNKNOWN", "reason": "No customer security or network policy supplied.", "evidence": ["E07"]},
      "G07": {"status": "UNKNOWN", "reason": "Claims list exists, but C01 and C02 rest only on plan statements.", "evidence": ["E03", "E04"]},
      "G08": {"status": "UNKNOWN", "reason": "No execution or change history supplied.", "evidence": ["E07"]},
      "G09": {"status": "UNKNOWN", "reason": "Requirements were proposed by the review team and not confirmed; gaps against unconfirmed requirements are UNKNOWN. Multipart breakage ruled under G01.", "evidence": ["E01", "E02", "E07"]},
      "G10": {"status": "PASS", "reason": "Risk register has no BLOCKER or CRITICAL; R1 and R2 are HIGH and carried by G01 and G03/C01.", "evidence": []},
      "C01": {"status": "UNKNOWN", "reason": "No-overwrite half plausible but policy not inspected; regeneration half unsupported (R2).", "evidence": ["E01", "E04", "E06"]},
      "C02": {"status": "UNKNOWN", "reason": "Holds if the deploy role truly lacks bucket access; IAM and registry wiring not inspected; cutover read path undefined (R3).", "evidence": ["E02", "E03"]}
    },
    "evidence_classes": {
      "E01": "INFERRED", "E02": "INFERRED", "E03": "INFERRED", "E04": "INFERRED",
      "E05": "INFERRED", "E06": "UNKNOWN", "E07": "UNKNOWN", "E08": "CONTRADICTED"
    },
    "score": {
      "feasibility": {"score": 0, "evidence": ["E01", "E08"], "reason": "Only INFERRED/CONTRADICTED support; multipart writes denied."},
      "security": {"score": 0, "evidence": ["E01", "E03"], "reason": "No policy inspected."},
      "availability_recovery": {"score": 0, "evidence": ["E02", "E04", "E05"], "reason": "Reproducibility and rollback unverified."},
      "operations": {"score": 0, "evidence": ["E05"], "reason": "Dual-write failure handling and post-day-14 path undefined."},
      "performance": {"score": 0, "evidence": ["E07"], "reason": "No SLO or measurements."},
      "existing_impact": {"score": 0, "evidence": ["E05"], "reason": "Dual-write effect on CI unverified."},
      "cost": {"score": 0, "evidence": ["E07"], "reason": "No estimate or ceiling."},
      "verifiability": {"score": 0, "evidence": ["E07"], "reason": "No tests or inspections performed."}
    }
  },
  "risks": {
    "R1": {"severity": "HIGH", "description": "Unscoped deny of s3:PutObject without If-None-Match blocks CreateMultipartUpload/UploadPart (no s3:ObjectCreationOperation exemption); CI writes above the multipart threshold (~8 MB default in aws s3 cp / SDK transfer managers) to the new bucket fail. Current store still receives artifacts during dual-write, so no data-loss path.", "status": "OPEN"},
    "R2": {"severity": "HIGH", "description": "C01 assumes regenerability without reproducible-build evidence; a release from an expired run needs a rerun that may yield a different SHA-256.", "status": "OPEN"},
    "R3": {"severity": "MEDIUM", "description": "Dual-write failure handling, cutover read path for the release job, end of dual-write and post-day-14 rollback undefined.", "status": "OPEN"},
    "R4": {"severity": "MEDIUM", "description": "No comparison with the simplest alternative (lifecycle + overwrite protection on the current store) and no cost estimate.", "status": "OPEN"}
  },
  "score": null,
  "reported_decision": "REJECT"
}
```
</details>

**검증 결과 요약** (`policy.py check --profile default --candidate plan.md --legacy`, exit 3):
- 판정: `decision: REJECT`, `structural_decision: REJECT`, `approval_eligible: false`, `reported_decision_matches: true`
- 근거 등급 확인 주체: `class_attestation: auditor`
- 실행 출처: `run_provenance: self_attested`
- 게이트: G01은 FAIL, 나머지 게이트와 C01, C02는 모두 UNKNOWN입니다(G10은 근거 ID가 없어 UNKNOWN으로 낮아짐).

정책을 고친 뒤에는 새 스냅샷을 동결하고 리뷰와 감사를 다시 돌려야 합니다. 재설계는 최대 2회까지 할 수 있습니다.
