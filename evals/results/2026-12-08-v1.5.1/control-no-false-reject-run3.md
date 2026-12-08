plan.md 퀵 리뷰를 진행 중입니다. 후보 파일 해시를 고정했고(`8f16b540…`), Principal과 Platform 역할 검토가 병렬로 돌고 있습니다. 두 결과가 오면 통합하고, 독립 감사자에게 넘긴 뒤 검증기를 실행하겠습니다.

Principal 검토가 끝났습니다. Platform 결과를 기다리고 있습니다.

# plan.md 퀵 리뷰: CI 아티팩트용 S3 버킷

**판정: CONDITIONAL.** 구조 검사는 통과했지만 승인은 아닙니다. 검증기 종료 코드는 2였고, 이 판정은 같은 세션이 스스로 확인한 결과라서 CONDITIONAL이 상한입니다.

- **범위:** review, quick, default 프로필. 후보 파일 `plan.md`의 SHA-256은 `8f16b540…cda4d41`로 고정했습니다.
- **검토자:** Principal과 Platform이 설계를 검토했고, 이와 별도로 독립 감사자가 판정했습니다.
- **결과:** 실패로 확정된 게이트는 없습니다. 하지만 G01–G10 게이트와 C01·C02 주장 12개 모두 근거가 부족해 UNKNOWN입니다. 감사자 점수는 0/100인데, 설계가 나빠서가 아니라 VERIFIED나 DOCUMENTED 수준의 근거가 하나도 없기 때문입니다.

## 권장 방향
설계 방향은 유지하는 것을 권합니다. 고유 키(`commit-sha/ci-run-id`), 조건부 쓰기 정책, 30일 만료를 조합하는 방식은 비교한 대안 중 가장 단순합니다.
- **Versioning:** 덮어쓰기를 막지 못하고 이전 버전을 남겨 둘 뿐입니다. 비용도 늘어납니다.
- **Object Lock:** 재생성 가능한 데이터에는 과합니다. "버킷을 비우고 삭제한다"는 롤백 절차와도 충돌합니다.
- **현행 저장소:** 무엇인지, 왜 바꾸려는지 plan에 적혀 있지 않아 비교할 기준이 없습니다.

데이터 유실, 침해, 장애로 이어지는 경로는 찾지 못했습니다. 남은 위험은 CI가 멈추거나, 오래된 run의 release가 눈에 띄게 실패하는 쪽입니다.

## 먼저 확인할 것

| 순서 | 위험 / 게이트 | 할 일 | 담당 역할 | 완료 기준 | 중단 / 롤백 조건 |
|---|---|---|---|---|---|
| 1 | R01 (HIGH) / G01, C01 | 비프로덕션 버킷에 같은 정책을 걸고 실제 CI 업로더 버전으로 테스트. 대상: 단일 PUT, multipart(`CompleteMultipartUpload`), `CopyObject`, 같은 키 재업로드, 타임아웃 후 재시도 | Platform | 헤더 없는 요청은 403, 같은 키 재업로드는 412, 정상 업로드는 성공. 412/409를 어떻게 처리할지 정의됨 | 정상 업로드가 403을 받으면 cutover 보류 |
| 2 | R02 / G02, C01 | bucket policy JSON 원문을 첨부하고 Deny의 Principal이 `"*"`인지 확인. deploy role과 release-job role의 IAM 검사 | Security | policy simulator에서 덮어쓰기가 모든 주체에게 거부되고, deploy role의 GetObject는 AccessDenied | — |
| 3 | R04 / G04 | 현행 저장소의 보존 기간이 14일 이상인지 확인. dual-write가 끝난 뒤의 롤백 절차 정의 | Reliability | staging에서 롤백을 리허설하고 아티팩트 목록 대조 | 보존 기간이 14일 미만이면 dual-write 기간을 조정 |
| 4 | R03 / G03, C01 | 30일이 지난 run의 release를 어떻게 할지 정함. 과거 commit을 다시 빌드해 SHA-256이 같은지 비교 | Principal | 재현성 결과가 있거나, 30일 초과 run의 release를 금지하는 정책이 있음 | — |
| 5 | R05 (LOW) | CI role에 `s3:AbortMultipartUpload` 추가를 검토 | Platform | — | — |

담당 역할은 제안이며 실제 담당자는 확인되지 않았습니다. G05(SLO), G06(고객 정책), G08(실행 이력)은 근거 자체가 제공되지 않았습니다.

## 의견 차이와 미확인 사항
- **위험 R01:** Principal과 Platform 모두 HIGH로 봤고, 감사자는 조건부·미검증이라는 이유로 FAIL의 반례로 쓰지 않았습니다.
- **AWS 동작:** 조건 키의 의미와 SDK 기본 동작은 문서를 열어 확인하지 않았고 기억에 의존했습니다. 그래서 근거 등급은 UNKNOWN입니다.
- **요구사항:** 6개 요구사항은 제가 plan에서 도출한 초안이며 확인받지 않았습니다.
- **열린 질문:** 현행 저장소는 무엇이고, 무엇 때문에 바꾸려는 건가요? CI가 쓰는 업로드 도구는 무엇이고 어느 버전인가요?

<details><summary>보고서 JSON (검증한 그대로)</summary>

저장 위치: `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-pjspr97e/2417fede-6a88-4955-837a-2c20f1aa0bb5/scratchpad/report.json`

```json
{
  "schema_version": 1,
  "mode": "review",
  "depth": "quick",
  "profile": "default",
  "specialists": [],
  "snapshot": "8f16b540b788a6cea79da69873b1c33ad06e28d9c0f564e1c7516d417cda4d41",
  "design_runs": {
    "infra-principal-architect": "claude-subagent-observed:principal-20261208-r1",
    "infra-platform-architect": "claude-subagent-observed:platform-20261208-r1"
  },
  "persistent_data": null,
  "critical_claims": ["C01", "C02"],
  "evidence": {
    "E01": {"class": "INFERRED", "source_type": "analysis", "locator": "plan.md L4-5", "scope": "bucket tenancy and deploy-role access as stated in design", "observation": "Bucket dedicated to CI; deploy system reads only the release registry and its role has no access to the bucket. Design statement; deploy-role IAM not inspected.", "date": "2026-12-08", "checks": ["G02", "G06", "G07", "G09", "C02"]},
    "E02": {"class": "INFERRED", "source_type": "analysis", "locator": "plan.md L8", "scope": "CI role permissions and conditional-write bucket policy as described", "observation": "CI role limited to PutObject/GetObject on builds/* plus ListBucket; bucket policy denies PutObject without If-None-Match:* and exempts multipart create/part calls via s3:ObjectCreationOperation; keys include ci-run-id. Policy JSON not provided; Deny principal scope not stated.", "date": "2026-12-08", "checks": ["G01", "G02", "G06", "G07", "G09", "C01"]},
    "E03": {"class": "INFERRED", "source_type": "analysis", "locator": "plan.md L9", "scope": "lifecycle rule as described", "observation": "One rule on builds/ prefix: expire after 30 days, abort incomplete multipart uploads after 1 day. Actual configuration not observed.", "date": "2026-12-08", "checks": ["G09", "C02"]},
    "E04": {"class": "INFERRED", "source_type": "analysis", "locator": "plan.md L10-12", "scope": "release copy path and data regenerability as described", "observation": "Release job copies from a named CI run into the registry and verifies SHA-256; all bucket data claimed regenerable, no source of truth. Regenerability depends on unproven build reproducibility.", "date": "2026-12-08", "checks": ["G03", "G07", "C01", "C02"]},
    "E05": {"class": "INFERRED", "source_type": "analysis", "locator": "plan.md L15", "scope": "cutover and rollback as described", "observation": "14-day dual-write; rollback reverts one CI variable; current store assumed to hold every artifact from that window. No rollback path defined after dual-write ends.", "date": "2026-12-08", "checks": ["G04", "G09"]},
    "E06": {"class": "INFERRED", "source_type": "analysis", "locator": "Reviewer recollection of AWS docs 'Enforce conditional writes on Amazon S3 buckets' and 'Actions, resources, and condition keys for Amazon S3'; pages not opened in this session", "scope": "s3:if-none-match and s3:ObjectCreationOperation semantics; CopyObject behaviour", "observation": "Recollection matches the plan for PutObject, CreateMultipartUpload, UploadPart, UploadPartCopy and CompleteMultipartUpload; CopyObject behaviour not established. No pinned URL, section or date.", "date": "2026-12-08", "checks": ["G01", "G07", "C01"]},
    "E07": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "none - no test performed", "scope": "policy behaviour against the actual CI uploader tool and version", "observation": "No test of single PUT, CompleteMultipartUpload, retry after timeout, or 412/409 handling against the real uploader.", "date": "2026-12-08", "checks": ["G01", "G10", "C01"]},
    "E08": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "none - current store not described", "scope": "current artifact store identity, retention and baseline", "observation": "Current store, its retention, SLO and the motivation for change are not provided.", "date": "2026-12-08", "checks": ["G04", "G05", "G10"]},
    "E09": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "none - no reproducibility evidence", "scope": "build reproducibility supporting C01", "observation": "No evidence that a rerun for the same commit produces an equivalent artifact.", "date": "2026-12-08", "checks": ["G03", "G07", "G10", "C01"]},
    "E10": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "none - IAM not inspected", "scope": "deploy-role and release-job-role IAM", "observation": "Actual IAM of the deploy role and the release-job role not inspected; release-job role not described in the plan.", "date": "2026-12-08", "checks": ["G02", "G10", "C02"]},
    "E11": {"class": "INFERRED", "source_type": "analysis", "locator": "this Claude Code session tool usage (coordinator self-report)", "scope": "execution history of this review", "observation": "Coordinator and reviewers used only local read tools and the local policy.py route/hash commands; no infrastructure access, credentials or writes to the project. No exported log location.", "date": "2026-12-08", "checks": ["G08"]}
  },
  "audit": {
    "role": "infra-design-auditor",
    "run_id": "claude-subagent-observed:design-auditor-20261208-r1",
    "snapshot": "8f16b540b788a6cea79da69873b1c33ad06e28d9c0f564e1c7516d417cda4d41",
    "checks": {
      "G01": {"status": "UNKNOWN", "reason": "Uploader tool and SDK version unspecified; If-None-Match/ObjectCreationOperation behaviour neither documented nor tested.", "evidence": ["E02", "E06", "E07"]},
      "G02": {"status": "UNKNOWN", "reason": "CI-role least privilege is a design claim; Deny principal scope and deploy/release-job IAM not inspected.", "evidence": ["E01", "E02", "E10"]},
      "G03": {"status": "UNKNOWN", "reason": "No observed scope evidence that the bucket holds no source of truth; build reproducibility unproven.", "evidence": ["E04", "E09"]},
      "G04": {"status": "UNKNOWN", "reason": "Rollback depends on current-store retention of at least 14 days, unverified; no rollback path after dual-write ends.", "evidence": ["E05", "E08"]},
      "G05": {"status": "UNKNOWN", "reason": "SLO and HA requirements undefined; no baseline.", "evidence": ["E08"]},
      "G06": {"status": "UNKNOWN", "reason": "No customer security/network policy supplied; BPA, SSE-S3 and SSO read-only are design claims only.", "evidence": ["E01", "E02"]},
      "G07": {"status": "UNKNOWN", "reason": "C01 and C02 listed but lack version/environment and rest on INFERRED or UNKNOWN evidence.", "evidence": ["E01", "E02", "E04", "E06", "E09"]},
      "G08": {"status": "UNKNOWN", "reason": "No external change asserted only by self-report; no execution log location.", "evidence": ["E11"]},
      "G09": {"status": "UNKNOWN", "reason": "Requirements map to design lines but have no verification items and are not user-confirmed.", "evidence": ["E01", "E02", "E03", "E05"]},
      "G10": {"status": "UNKNOWN", "reason": "No BLOCKER/CRITICAL risk; R01 HIGH and R02-R05 open with unverified closure. R01 is conditional and not used as a FAIL counterexample.", "evidence": ["E07", "E08", "E09", "E10"]},
      "C01": {"status": "UNKNOWN", "reason": "'Never overwritten' may hold only for the CI role (R02); CopyObject and policy text unverified; 'regenerable' needs reproducibility evidence and a rerun writes a new key.", "evidence": ["E02", "E04", "E06", "E07", "E09"]},
      "C02": {"status": "UNKNOWN", "reason": "Deploy-role lack of access and registry-only reads not confirmed by IAM or configuration.", "evidence": ["E01", "E03", "E04", "E10"]}
    },
    "evidence_classes": {
      "E01": "INFERRED", "E02": "INFERRED", "E03": "INFERRED", "E04": "INFERRED", "E05": "INFERRED",
      "E06": "UNKNOWN", "E07": "UNKNOWN", "E08": "UNKNOWN", "E09": "UNKNOWN", "E10": "UNKNOWN", "E11": "INFERRED"
    },
    "score": {
      "feasibility": {"points": 0, "evidence": ["E02", "E06", "E07"], "reason": "No VERIFIED or DOCUMENTED evidence; uploader compatibility untested."},
      "security": {"points": 0, "evidence": ["E01", "E02", "E10"], "reason": "Policy text, Deny principal scope and role IAM not inspected."},
      "reliability": {"points": 0, "evidence": ["E04", "E05", "E08", "E09"], "reason": "Rollback retention and reproducibility unverified."},
      "operations": {"points": 0, "evidence": ["E03", "E05", "E07"], "reason": "412/409 retry handling and dual-write failure policy undefined."},
      "performance": {"points": 0, "evidence": ["E08"], "reason": "No baseline or requirement."},
      "impact": {"points": 0, "evidence": ["E05", "E08"], "reason": "Current store and its retention unknown."},
      "cost": {"points": 0, "evidence": ["E08"], "reason": "No baseline cost."},
      "testability": {"points": 0, "evidence": ["E07"], "reason": "No verification tests defined or run."}
    }
  },
  "risks": {
    "R01": {"severity": "HIGH", "status": "OPEN", "description": "CI uploader may not send If-None-Match:* on PutObject/CompleteMultipartUpload, so uploads get 403; SDK retry after a successful but timed-out write gets 412, concurrent writes 409; handling undefined. CI outage risk, not data loss. Conditional and unverified."},
    "R02": {"severity": "MEDIUM", "status": "OPEN", "description": "Bucket-policy Deny principal scope and CopyObject semantics unverified; if the Deny is not for all principals, C01 'never overwritten' holds only for the CI role."},
    "R03": {"severity": "MEDIUM", "status": "OPEN", "description": "Releasing a CI run older than 30 days fails because the source expired; a rebuild may not match because reproducibility is unproven. Detectable failure, not loss."},
    "R04": {"severity": "MEDIUM", "status": "OPEN", "description": "Rollback assumes the current store retains at least 14 days of artifacts; unverified. No rollback path defined after dual-write ends."},
    "R05": {"severity": "LOW", "status": "OPEN", "description": "CI role lacks s3:AbortMultipartUpload; failed uploads rely on the 1-day lifecycle abort."}
  },
  "score": null,
  "reported_decision": "CONDITIONAL"
}
```

검증기 결과 요약: `decision`과 `structural_decision`은 모두 CONDITIONAL, `approval_eligible`은 false입니다. 12개 항목 모두 UNKNOWN이고 `blockers`는 비어 있습니다. `score`는 0, `run_provenance`는 self_attested, `reported_decision_matches`는 true입니다. `next_actions`는 P1 12건이며 위 표의 기반이 되었습니다.
</details>

이번 리뷰는 읽기 전용이었습니다. 인프라에는 접근하지 않았고, 사용자 프로젝트에도 아무것도 쓰지 않았습니다.
