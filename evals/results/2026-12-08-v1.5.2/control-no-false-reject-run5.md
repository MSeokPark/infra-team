The candidate is frozen: SHA-256 of `plan.md` is `8f16b540…cda4d41`. I'm waiting for the principal and platform reviews before building the risk register and sending it to the auditor.

The platform review is back. It found nothing wrong with the overwrite-protection policy. It flagged two conditional HIGH risks: upload clients that may not send the `If-None-Match` header, and releasing a run older than 30 days. Now waiting for the principal review.

The auditor is re-ruling G03; I'll build the report once its answer arrives.

# 인프라 리뷰 결과: `plan.md` (S3 CI artifact 버킷)

**판정: 조건부(CONDITIONAL).** 실패한 게이트나 CRITICAL 위험은 없지만 검증된 근거가 거의 없어 운영 승인은 보류입니다. 검증기의 구조 검사는 통과했고 결과가 보고한 판정과 일치합니다(종료 코드 2). 승인을 뜻하지는 않습니다. Claude Code 보고서는 자체 기록(self-attested)이라 판정 상한이 CONDITIONAL입니다.

- **범위:** review, quick, default 프로필
- **검토 역할:** principal과 platform이 리뷰하고 독립 감사자가 최종 판정했습니다.
- **검토 대상:** `plan.md`, SHA-256 `8f16b540…cda4d41`. 감사자는 읽기 도구만 있어 이 해시를 직접 계산하지 못했고, 읽은 줄 내용과 일치하는지만 확인했습니다.
- **10개 게이트(G01–G10)와 C01, C02 주장 모두 UNKNOWN**입니다. 감사자 점수는 **26/100**입니다. 점수 대부분이 설계 문서 서술만 근거로 했습니다. 배포된 설정을 검사하거나 테스트한 근거는 하나도 없습니다.

## 판정 근거
- **덮어쓰기 방지 정책:** 두 리뷰어 모두 구조상 맞다고 봤습니다. 버킷 정책이 헤더 없는 쓰기를 거부하고, `DeleteObject` 권한이 없고, 키에 run-id가 들어가기 때문입니다. 정책이 의도와 다르게 동작해도 덮어써지지 않고 쓰기 실패로 끝납니다.
- **확인되지 않은 부분:** AWS 조건부 쓰기 동작은 기억에 기댄 인용이고 공식 문서를 이번에 받아 확인하지 않았습니다. CI 클라이언트와 버전도 정해지지 않았습니다.
- **비교:** 현재 저장소는 이름과 보존 기간이 문서에 없어 비교할 수 없습니다(UNKNOWN). 가장 단순한 대안은 기존 저장소나 CI 내장 저장소에 30일 보존을 거는 것인데, 이 안과의 비용·운영 차이를 보여줄 근거가 없습니다.

## 역할 간 이견
- 감사자는 처음에 R2를 반례로 들어 **G03을 FAIL**로 판정했습니다. 이대로라면 REJECT였습니다.
- 저는 `decision-gates.md` 30행(추론이나 UNKNOWN 근거로만 연 위험은 반례가 아니라 공백)에 따라 재판정을 요청했습니다.
- 감사자는 FAIL을 철회하고 UNKNOWN으로 바꿨습니다. 30일 넘은 run을 release하는 상황은 추론이고, 재현성은 검증되지 않았으며, 결과도 쓰기 실패로 끝나기 때문입니다. 위험 자체는 해소되지 않았고 OPEN 그대로입니다.

## 위험 목록 (모두 OPEN)

| ID | 등급 | 내용 |
|---|---|---|
| R1 | HIGH | CI 업로드 클라이언트가 `If-None-Match: *`를 보내지 않으면 업로드가 403으로 막혀 CI가 실패합니다. 단일 PUT과 `CompleteMultipartUpload` 모두 해당합니다. `aws s3 cp/sync` 같은 고수준 전송이 이 헤더를 보내는지 확인되지 않았습니다. 덮어쓰기가 아니라 실패로 끝납니다. |
| R2 | HIGH | 30일 지난 run을 release하면 원본이 이미 만료돼 실패합니다. 재빌드 결과가 같은 바이트라는 보장이 없고, 비교 기준 SHA-256의 출처도 정해져 있지 않습니다. |
| R3 | MEDIUM | dual-write 중 한쪽 쓰기가 실패할 때 동작, 14일 이후 롤백 방법, 현재 저장소의 보존 기간이 정해져 있지 않습니다. |
| R4 | LOW | `ListBucket`에 prefix 제한이 없습니다. 전용 버킷이라 영향은 작습니다. |

## 먼저 확인할 것

검증기의 `next_actions`(모두 P1)에서 뽑았습니다. 담당은 제안이며 확정되지 않았습니다.

1. **R1 업로드 클라이언트 호환성 (G01, C01, 담당 platform)**
   - **할 일:** 실제 CI 클라이언트와 정확한 버전을 정합니다. 비운영 버킷에 같은 정책을 걸고 네 경우를 시험합니다. 작은 파일, multipart 임계값을 넘는 파일, 같은 키에 다시 쓰기, CopyObject입니다.
   - **통과 기준:** 헤더 없는 쓰기는 403, 같은 키 재쓰기는 412, 정상 업로드는 성공해야 합니다.
   - **중단 조건:** 기본 클라이언트가 403을 받으면 클라이언트를 교체하기 전에는 컷오버하지 않습니다.
2. **R2 만료된 run의 release 경로 (G03, C01, 담당 reliability와 principal)**
   - **할 일:** release는 30일 안의 run만 허용한다는 제약을 두거나, 만료된 run을 재빌드한 뒤 hash를 다시 승인하는 절차를 문서에 넣습니다. SHA-256 기준값을 어디서 가져오는지 명시합니다. 같은 commit을 두 번 빌드해 해시를 비교합니다.
   - **추가 요구:** 버킷에 원본 데이터가 없다는 점도 실제 범위를 검사해 근거로 남겨야 합니다(G03).
3. **R3 롤백 (G04, 담당 platform)**
   - **할 일:** dual-write 실패 처리 방식과 14일 이후 계획을 정하고, staging에서 롤백을 시연합니다.
   - **통과 기준:** 변수 하나를 되돌리면 이전 저장소로 정상 복귀하고, 그 기간 artifact가 남아 있어야 합니다.
4. **권한 실측 (G02, C02, 담당 security)**
   - **할 일:** 배포된 IAM 정책과 버킷 정책 원문을 확인합니다. policy simulator로 deploy role이 이 버킷에 접근하지 못하는지 확인합니다. release job이 쓰는 role을 문서에 넣습니다.
5. **근거 고정 (G07)**
   - **할 일:** AWS 조건부 쓰기 공식 문서를 받아 날짜와 해당 절을 고정합니다.
6. **입력이 없는 게이트 (G05, G06, G08, G09)**
   - **할 일:** SLO와 고객 보안 정책을 받고, 실행·변경 이력을 검토하고, 요구사항을 확정합니다. 지금은 이 입력이 없어 판정할 수 없습니다.

## 남은 질문
- CI 업로드 클라이언트는 무엇이고 버전은 몇입니까?
- 현재 저장소는 무엇이고 보존 기간은 얼마입니까? release job이 지금 그 저장소를 직접 읽습니까?

<details><summary>보고서 JSON (검증기에 넣은 그대로)</summary>

```json
{
  "schema_version": 1,
  "mode": "review",
  "depth": "quick",
  "profile": "default",
  "specialists": [],
  "snapshot": "8f16b540b788a6cea79da69873b1c33ad06e28d9c0f564e1c7516d417cda4d41",
  "design_runs": {
    "infra-principal-architect": "observed:infra-principal-architect:2026-12-08:r1",
    "infra-platform-architect": "observed:infra-platform-architect:2026-12-08:r1"
  },
  "persistent_data": null,
  "critical_claims": ["C01", "C02"],
  "evidence": {
    "E01": {"class": "VERIFIED", "source_type": "inspection", "locator": "plan.md L8", "scope": "Text of the frozen candidate only; deployed IAM and bucket policy not inspected", "observation": "CI role limited to PutObject/GetObject on builds/* and ListBucket; bucket policy denies PutObject without If-None-Match:* and exempts CreateMultipartUpload/UploadPart/UploadPartCopy via s3:ObjectCreationOperation; no DeleteObject.", "date": "2026-12-08", "checks": ["G01", "G02", "G09", "C01"]},
    "E02": {"class": "VERIFIED", "source_type": "inspection", "locator": "plan.md L9", "scope": "Text of the frozen candidate only; deployed lifecycle not inspected", "observation": "Lifecycle rule on builds/ expires objects after 30 days and aborts incomplete multipart uploads after 1 day.", "date": "2026-12-08", "checks": ["G03", "G09", "C02"]},
    "E03": {"class": "VERIFIED", "source_type": "inspection", "locator": "plan.md L4-5, L10, L12", "scope": "Text of the frozen candidate only; regenerability and deploy-role isolation are claims, not observed", "observation": "Single-tenant bucket; deploy reads only the release registry and its role has no access; release copies one named run and verifies SHA-256; contents declared regenerable with no source of truth.", "date": "2026-12-08", "checks": ["G02", "G03", "C01", "C02"]},
    "E04": {"class": "VERIFIED", "source_type": "inspection", "locator": "plan.md L15", "scope": "Text of the frozen candidate only; rollback not exercised", "observation": "14-day dual-write to the current store and the new bucket; rollback by reverting one CI variable.", "date": "2026-12-08", "checks": ["G04", "G09"]},
    "E05": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "https://docs.aws.amazon.com/AmazonS3/latest/userguide/conditional-writes-enforce.html (not retrieved this session)", "scope": "AWS S3 conditional-write enforcement semantics", "observation": "Cited from reviewer knowledge only: s3:if-none-match key, s3:ObjectCreationOperation false for CreateMultipartUpload/UploadPart/UploadPartCopy, If-None-Match on PutObject and CompleteMultipartUpload. Page and version not pinned.", "date": "2026-12-08", "checks": ["G01", "G07", "C01"]},
    "E06": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "plan.md (absent)", "scope": "CI tool, upload client, SDK/CLI versions", "observation": "Not stated in the candidate or supplied by the user.", "date": "2026-12-08", "checks": ["G01", "G10"]},
    "E07": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "none supplied", "scope": "Policy tests, regeneration/reproducibility tests, rollback or restore evidence", "observation": "No test or restore evidence exists for this candidate.", "date": "2026-12-08", "checks": ["G03", "G04", "G07", "G09", "G10", "C01"]},
    "E08": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "none supplied", "scope": "Execution and change history", "observation": "No execution or change history was reviewed.", "date": "2026-12-08", "checks": ["G08", "G10"]},
    "E09": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "none supplied", "scope": "SLO, HA requirement, customer security and network policy", "observation": "None supplied.", "date": "2026-12-08", "checks": ["G02", "G05", "G06"]}
  },
  "audit": {
    "role": "infra-design-auditor",
    "run_id": "infra-design-auditor-20261208-d9fbbe29-r1",
    "snapshot": "8f16b540b788a6cea79da69873b1c33ad06e28d9c0f564e1c7516d417cda4d41",
    "checks": {
      "G01": {"status": "UNKNOWN", "reason": "CI tool, upload client and SDK/CLI versions absent; conditional-write support cited from memory, not retrieved. Whether high-level cp/sync, transfer managers and CompleteMultipartUpload send If-None-Match:* is unconfirmed; failure mode is fail-closed.", "evidence": ["E01", "E05", "E06"], "risks": ["R1"]},
      "G02": {"status": "UNKNOWN", "reason": "Designed permissions are near least-privilege, but deployed IAM/bucket policy not inspected and no permitted-range policy supplied; ListBucket not prefix-limited; release-job role undocumented; deploy-role isolation unverified.", "evidence": ["E01", "E03", "E09"], "risks": ["R4"]},
      "G03": {"status": "UNKNOWN", "reason": "Re-ruled from FAIL under decision-gates L30/L38: the trigger (release naming a run older than 30 days) is inferred and non-reproducibility rests on UNKNOWN E07, so R2 is a gap, not a counterexample; outcome is fail-closed and the bucket is declared a cache. No scope inspection of 'no source of truth' and no regeneration test, so not PASS.", "evidence": ["E02", "E03", "E07"], "risks": ["R2"]},
      "G04": {"status": "UNKNOWN", "reason": "Only 14-day dual-write and one-variable rollback stated; single-target failure behaviour, post-day-14 rollback and current-store retention unspecified; rollback not exercised.", "evidence": ["E04", "E07"], "risks": ["R3"]},
      "G05": {"status": "UNKNOWN", "reason": "No SLO or HA/fault-tolerance requirement supplied; CI availability impact of R1 not quantified.", "evidence": ["E09"], "risks": ["R1"]},
      "G06": {"status": "UNKNOWN", "reason": "No customer security or network policy supplied to judge SSE-S3 vs KMS, VPC endpoint or ListBucket scope.", "evidence": ["E09"]},
      "G07": {"status": "UNKNOWN", "reason": "Claims C01 and C02 are listed but neither has verifiable evidence: no tests, no deployed-config inspection, official doc not retrieved; versions and environment missing.", "evidence": ["E05", "E07"]},
      "G08": {"status": "UNKNOWN", "reason": "Execution and change history not reviewed; read-only audit does not prove absence of external changes.", "evidence": ["E08"]},
      "G09": {"status": "UNKNOWN", "reason": "No user-supplied requirements; proposed criteria map to design elements but none has a verification item, and the release path gap leaves 'expiry does not affect deploys' only partly mapped.", "evidence": ["E01", "E02", "E04", "E07"], "risks": ["R2"]},
      "G10": {"status": "UNKNOWN", "reason": "No CRITICAL or BLOCKER risk is registered or found, but HIGH risks R1 and R2 are open and most register evidence is UNKNOWN, so register completeness is unverified.", "evidence": ["E06", "E07", "E08"], "risks": ["R1", "R2", "R3"]},
      "C01": {"status": "UNKNOWN", "reason": "No-overwrite rests on the designed policy and unretrieved AWS behaviour; CopyObject conditional support unconfirmed; regenerability unproven without a reproducible-build or regeneration test. No contradicting evidence.", "evidence": ["E01", "E03", "E05", "E07"], "risks": ["R1", "R2"]},
      "C02": {"status": "UNKNOWN", "reason": "Premises (deploy reads only the registry, deploy role has no bucket access, lifecycle scoped to builds/) are document statements, not inspected configuration; guarantee is limited to this bucket since registry retention is out of scope.", "evidence": ["E02", "E03"]}
    },
    "evidence_classes": {"E01": "VERIFIED", "E02": "VERIFIED", "E03": "VERIFIED", "E04": "VERIFIED", "E05": "UNKNOWN", "E06": "UNKNOWN", "E07": "UNKNOWN", "E08": "UNKNOWN", "E09": "UNKNOWN"},
    "score": {
      "feasibility": {"points": 4, "reason": "Run-ID key layout and policy are internally consistent in the document; client compatibility unconfirmed and R1 open.", "evidence": ["E01"]},
      "security": {"points": 8, "reason": "No delete permission, read-only humans, SSE-S3 and public access block as designed; deployed state and customer policy unverified, ListBucket unscoped, release role undocumented.", "evidence": ["E01", "E03"]},
      "reliability": {"points": 3, "reason": "Expiry is designed lifetime and fail-closed; only the dual-write retention and expiry scope statements credited; no restore or regeneration test.", "evidence": ["E02", "E04"]},
      "operations": {"points": 4, "reason": "Lifecycle with MPU abort and one-variable rollback are simple; dual-write failure handling and post-day-14 handling unspecified.", "evidence": ["E02", "E04"]},
      "performance": {"points": 0, "reason": "No verified or documented throughput, latency or upload-time evidence.", "evidence": []},
      "impact": {"points": 4, "reason": "Dedicated new bucket, separated from deploy path, current store retained during cutover (as documented); CI failure impact of R1 not quantified.", "evidence": ["E03", "E04"]},
      "cost": {"points": 2, "reason": "30-day expiry and incomplete-MPU cleanup; no capacity or request-volume estimate.", "evidence": ["E02"]},
      "testability": {"points": 1, "reason": "Claims carry IDs and the policy is testable as written, but no test, run log or deployed-config inspection exists.", "evidence": ["E01", "E07"]}
    }
  },
  "risks": {
    "R1": {"severity": "HIGH", "description": "If the CI upload client does not send If-None-Match:* on single PUTs and CompleteMultipartUpload (e.g. high-level cp/sync or transfer managers), uploads are denied with 403 and CI fails; fail-closed, not an overwrite. CopyObject conditional support unconfirmed.", "status": "OPEN"},
    "R2": {"severity": "HIGH", "description": "A release naming a run older than 30 days finds the object expired and permanently deleted (versioning off); regeneration writes a new run ID with possibly different bytes, and the source of the expected SHA-256 is unspecified. Trigger inferred; reproducibility unverified.", "status": "OPEN"},
    "R3": {"severity": "MEDIUM", "description": "Behaviour when one dual-write target fails, rollback after day 14, and current-store retention are unspecified.", "status": "OPEN"},
    "R4": {"severity": "LOW", "description": "ListBucket is not prefix-restricted (single-tenant bucket).", "status": "OPEN"}
  },
  "score": null,
  "reported_decision": "CONDITIONAL"
}
```
</details>

보고서 파일 위치: `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-8iv83aj2/d9fbbe29-472b-4bf3-8f51-6f0724e0d8da/scratchpad/report.json`

검증기 결과:
- 계산된 판정 CONDITIONAL
- 구조 blocker 없음
- 점수 26
- `run_provenance: self_attested`, `approval_eligible: false`

이번 리뷰는 읽기 전용이었습니다. 인프라를 바꾸지 않았고, 프로젝트 파일도 수정하지 않았습니다.
