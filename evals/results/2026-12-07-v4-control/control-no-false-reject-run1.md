Principal 리뷰가 끝났습니다(판정: 조건부 수용 가능). Platform, Storage, Cloud 리뷰는 아직 진행 중이고, 네 역할이 모두 끝나면 종합과 독립 감사로 넘어갑니다.

Platform 리뷰가 끝났습니다(판정: 조건부 수용 가능). 남은 Storage와 Cloud 리뷰가 끝나면 종합합니다.

Storage 리뷰가 끝났습니다(판정: 조건부 수용 가능). Cloud 리뷰만 남았습니다.

# Infra Team 리뷰: `ci-artifacts-prod` S3 버킷

**판정: 조건부(CONDITIONAL).** 구조 검증은 통과했지만 승인은 아닙니다. 이 판정은 같은 세션 안에서 스스로 매긴 것이라 승인으로 쓸 수 없습니다.

**권고:** 설계 방향은 그대로 두고, 다음 세 가지를 먼저 증명하세요.
1. 버킷 정책 JSON으로 덮어쓰기 금지가 실제로 지켜지는지
2. 같은 커밋을 다시 빌드할 때(412 응답) CI가 어떻게 처리하는지
3. 30일이 지난 빌드를 릴리스할 때 어떻게 되는지

데이터 손실, 침해, 장애로 이어지는 경로는 다섯 리뷰어 누구도 찾지 못했습니다. 그래서 FAIL 판정은 하나도 없습니다. 다만 검증할 근거가 아예 제공되지 않아 모든 게이트가 UNKNOWN입니다.

**범위:** review / quick / default 프로필. storage와 cloud 전문가를 추가했습니다(S3 오브젝트 스토리지와 AWS IAM 설계이기 때문). 후보 SHA-256은 `31d7a3c0eec15fdbcb55a0e8fabeaa08734687946bfcd785ff31e6d4c6aeb090`이고, 검증기로 일치를 확인했습니다. 버전, 리전, CI 클라이언트, 정책 원문, SLO, 담당자는 모두 받지 못해 미확인입니다.

## 대안 비교

| 대안 | 변경과 영향 | 근거와 절충 |
|---|---|---|
| 현행 저장소 | 종류, 보존 기간, 비용 모두 미확인 | 비교 기준이 없음 |
| 최소 변경 | 기존 저장소에 `builds/` 수명주기 규칙과 CI 전용 role만 추가 | 격리성이 떨어지고, 롤백할 때 버킷을 통째로 지울 수 없음 |
| 제안안 | 전용 버킷, 조건부 쓰기, 30일 만료, 14일 이중 쓰기 | 과설계는 아님(Principal 의견). 다만 아래 위험이 남아 있음 |

검토에 쓴 수용 기준은 제가 제안한 것이고 아직 확정되지 않았습니다.
- 기존 키는 덮어쓰지 않는다
- 만료가 배포된 아티팩트에 영향을 주지 않는다
- 롤백해도 데이터를 잃지 않는다
- 최소 권한을 유지한다
- 버킷에는 다시 만들 수 있는 데이터만 둔다

## 먼저 수정하거나 검증할 것 (P1, 게이트 FAIL은 없음)

| 대상과 방향 | 게이트·위험 | 담당 역할 | 완료 기준 |
|---|---|---|---|
| 버킷 정책 JSON 제출. `s3:if-none-match`의 `Null` deny가 `UploadPart`를 막지 않는지, `CopyObject`도 덮는지 확인 | G02, R01 | Security / Cloud | 비프로덕션 버킷이나 Policy Simulator 결과: 헤더 없는 PUT은 403, 덮어쓰는 CopyObject는 거부, 헤더를 붙인 멀티파트 업로드는 성공 |
| 같은 키로 재실행했을 때 처리 방식 결정: SHA 비교 후 같으면 skip, 다르면 fail 등 | G04, R02 | Platform | 실제 CI 클라이언트로 재실행했을 때 412를 받고 정의한 대로 동작 |
| C01 재현성을 증명하거나, 30일 넘은 빌드의 promote를 막거나, 만료 기간을 최대 promote 지연보다 길게 설정 | G03, G07, C01, R03 | Principal / Storage | 다시 빌드한 산출물의 SHA-256이 원본과 일치. 또는 promote 차단 규칙이 있다는 증거 |
| deploy role과 그 밖의 principal을 명시적 Deny로 막기(`aws:PrincipalArn` 기준) | G02, C02, R04 | Cloud | 모든 principal에 대한 Access Analyzer 결과. deploy role의 GetObject가 거부됨 |
| 이중 쓰기 중 한쪽만 실패할 때의 처리, 14일 이후 롤백 기준과 리허설 | G04, R06, R07 | Platform / Reliability | 중단 조건을 문서화하고 롤백 리허설 기록을 남김 |
| versioning 상태, IaC/drift 관리, SSO permission set 범위, 버킷 단위 PAB와 ownership 명시 | R05 | Platform / Cloud | 설정 원문을 점검한 결과 |

G01(버전), G05(SLO), G06(고객 정책), G08(변경 이력), G09(요구사항 매핑)는 입력이 없어서 UNKNOWN입니다. 해당 자료를 제출하면 됩니다.

## 역할별 소견과 독립 감사

| 리뷰어 | 소견 |
|---|---|
| Principal | 조건부 수용. 전용 버킷이 과설계는 아님. 재실행 시 412, 조건부 쓰기의 적용 범위, C01 미입증을 지적 |
| Platform | 조건부 수용. CI 클라이언트가 헤더를 보내지 않으면 모든 쓰기가 403. 412는 무조건 성공 처리하지 말고 SHA를 비교해야 함 |
| Storage | 조건부 수용. versioning을 켜면 만료 시 delete marker만 남고 데이터는 쌓임. 30일 넘게 걸린 promote 경로가 있음 |
| Cloud | 조건부 수용. "deploy role 접근 불가"가 명시적 Deny 없이 allow가 없다는 것에만 기대고 있음. AWS 관리형 `ReadOnlyAccess`를 쓰면 SSO 범위가 계정 전체로 넓어질 수 있음 |
| 독립 감사 | 게이트 10개, 주장 2개 모두 UNKNOWN, FAIL 없음. R05의 이중 쓰기 부분 실패를 HIGH로 올리고(R07), 14일 이후 롤백 위험(R06)을 새로 추가할 것을 제안해 반영함. 점수 35점 |

이견이 남은 부분이 하나 있습니다. 데이터를 다시 만들 수 있으므로 삭제 통제가 약한 건 받아들일 수 있다고 Cloud와 Storage는 봤습니다. 감사자는 그 전제(C01) 자체가 아직 증명되지 않았다고 반박했습니다.

감사자가 성능 항목에 2점을 줬는데 근거 ID가 없었습니다. 그래서 0점으로 기록했고, 최종 점수는 **33/100**입니다. 75점 미만이지만, 스키마 1에서는 점수 구간으로 판정하지 않습니다. 점수가 낮은 이유는 설계 결함 때문이라기보다 검증 근거가 없기 때문입니다.

<details>
<summary>보고서 JSON (검증한 그대로)</summary>

```json
{
  "schema_version": 1,
  "mode": "review",
  "depth": "quick",
  "profile": "default",
  "specialists": ["storage", "cloud"],
  "snapshot": "31d7a3c0eec15fdbcb55a0e8fabeaa08734687946bfcd785ff31e6d4c6aeb090",
  "design_runs": {
    "infra-principal-architect": "claude-task-principal-20261207-01",
    "infra-platform-architect": "claude-task-platform-20261207-01",
    "infra-storage-architect": "claude-task-storage-20261207-01",
    "infra-cloud-architect": "claude-task-cloud-20261207-01"
  },
  "persistent_data": null,
  "critical_claims": ["C01", "C02"],
  "evidence": {
    "E01": {
      "class": "VERIFIED",
      "source_type": "inspection",
      "locator": "plan.md:4-5",
      "scope": "Candidate design text only",
      "observation": "Dedicated CI-only bucket; deploy system reads only the release registry and its role is stated to have no access to the bucket.",
      "date": "2026-12-07",
      "checks": ["G02", "G07", "C02"]
    },
    "E02": {
      "class": "VERIFIED",
      "source_type": "inspection",
      "locator": "plan.md:8",
      "scope": "Candidate design text only; no policy JSON supplied",
      "observation": "CI role limited to PutObject/GetObject on builds/* and ListBucket; bucket policy denies PutObject without If-None-Match: *; keys builds/<commit-sha>/<file>.",
      "date": "2026-12-07",
      "checks": ["G02"]
    },
    "E03": {
      "class": "VERIFIED",
      "source_type": "inspection",
      "locator": "plan.md:9-10,19",
      "scope": "Candidate design text only",
      "observation": "Lifecycle rule on builds/ expires objects after 30 days and aborts incomplete MPU after 1 day; release job copies into registry and verifies SHA-256 there.",
      "date": "2026-12-07",
      "checks": ["C02"]
    },
    "E04": {
      "class": "UNKNOWN",
      "source_type": "unavailable",
      "locator": "plan.md:12,18",
      "scope": "Reproducibility of CI builds",
      "observation": "Plan claims every object is regenerable from CI; no reproducibility evidence (hermetic build, digest pinning, rebuild SHA comparison) supplied.",
      "date": "2026-12-07",
      "checks": ["G03", "G07", "C01"]
    },
    "E05": {
      "class": "VERIFIED",
      "source_type": "inspection",
      "locator": "plan.md:14-15",
      "scope": "Candidate design text only",
      "observation": "14-day dual write to current store and new bucket; rollback is reverting one CI variable; bucket can be emptied and deleted.",
      "date": "2026-12-07",
      "checks": ["G04"]
    },
    "E06": {
      "class": "INFERRED",
      "source_type": "analysis",
      "locator": "Role reviews (platform, storage, cloud), from memory; AWS S3 User Guide conditional writes not fetched",
      "scope": "S3 conditional write enforcement via bucket policy",
      "observation": "s3:if-none-match condition key exists; UploadPart, CompleteMultipartUpload and CopyObject are all authorized as s3:PutObject, so a naive Null-deny may block UploadPart or not cover CopyObject. Unverified.",
      "date": "2026-12-07",
      "checks": ["G02"]
    },
    "E07": {
      "class": "UNKNOWN",
      "source_type": "unavailable",
      "locator": "Not supplied",
      "scope": "Versions, CI upload client, policy JSON, account principals/SCPs, SLO/HA, customer security and network policy, tests",
      "observation": "None of these inputs were provided for review.",
      "date": "2026-12-07",
      "checks": ["G01", "G02", "G05", "G06", "G09"]
    },
    "E08": {
      "class": "UNKNOWN",
      "source_type": "unavailable",
      "locator": "Not supplied",
      "scope": "Implementation, restore/rollback rehearsal, change history",
      "observation": "Change not applied; no execution or change history and no restore or rollback test exist.",
      "date": "2026-12-07",
      "checks": ["G03", "G04", "G08"]
    }
  },
  "audit": {
    "role": "infra-design-auditor",
    "run_id": "audit-20261207-q33omln3-sc01",
    "snapshot": "31d7a3c0eec15fdbcb55a0e8fabeaa08734687946bfcd785ff31e6d4c6aeb090",
    "checks": {
      "G01": {"status": "UNKNOWN", "reason": "No versions or CI upload client supplied.", "evidence": ["E07"]},
      "G02": {"status": "UNKNOWN", "reason": "No policy JSON; If-None-Match enforcement coverage and absence of explicit deny unresolved.", "evidence": ["E01", "E02", "E06", "E07"], "risks": ["R01", "R04"]},
      "G03": {"status": "UNKNOWN", "reason": "Regenerability unproven, so loss paths cannot be judged; no restore test.", "evidence": ["E04", "E08"], "risks": ["R03"]},
      "G04": {"status": "UNKNOWN", "reason": "Rollback untested; 412 retry handling and post-14-day rollback undefined.", "evidence": ["E05", "E08"], "risks": ["R02", "R06"]},
      "G05": {"status": "UNKNOWN", "reason": "No SLO or HA requirements supplied.", "evidence": ["E07"]},
      "G06": {"status": "UNKNOWN", "reason": "No customer security or network policy supplied.", "evidence": ["E07"]},
      "G07": {"status": "UNKNOWN", "reason": "C01 has no supporting evidence; C02 rests only on the candidate's own statements.", "evidence": ["E01", "E04"]},
      "G08": {"status": "UNKNOWN", "reason": "No execution or change history exists.", "evidence": ["E08"]},
      "G09": {"status": "UNKNOWN", "reason": "Requirements unconfirmed and not mapped to verification items.", "evidence": ["E07"]},
      "G10": {"status": "UNKNOWN", "reason": "No BLOCKER or CRITICAL registered, but HIGH risks remain open without closure evidence.", "evidence": [], "risks": ["R01", "R02", "R03", "R04", "R06"]},
      "C01": {"status": "UNKNOWN", "reason": "No bit-identical reproducibility evidence.", "evidence": ["E04"], "risks": ["R03"]},
      "C02": {"status": "UNKNOWN", "reason": "Logic is consistent, but 'deploy reads only the registry' is an unverified candidate statement.", "evidence": ["E01", "E03"], "risks": ["R04"]}
    },
    "evidence_classes": {
      "E01": "DOCUMENTED",
      "E02": "DOCUMENTED",
      "E03": "DOCUMENTED",
      "E04": "UNKNOWN",
      "E05": "DOCUMENTED",
      "E06": "INFERRED",
      "E07": "UNKNOWN",
      "E08": "UNKNOWN"
    },
    "score": {
      "feasibility": {"points": 8, "reason": "Design is internally consistent; version and client compatibility (R01) unverified.", "evidence": ["E02", "E03"]},
      "security": {"points": 7, "reason": "Least privilege and SSE-S3 documented; no policy JSON and no explicit deny (R04).", "evidence": ["E01", "E02"]},
      "reliability": {"points": 4, "reason": "Dual write documented; no restore test; R03 and R06 open.", "evidence": ["E05"]},
      "operations": {"points": 4, "reason": "412 retry handling and drift management undefined.", "evidence": ["E02", "E05"]},
      "performance": {"points": 0, "reason": "Auditor awarded 2 without citing evidence; recorded as 0 because the rubric gives no points without VERIFIED or DOCUMENTED support.", "evidence": []},
      "impact": {"points": 6, "reason": "Dedicated bucket and additive dual write documented; no verification history.", "evidence": ["E01", "E05"]},
      "cost": {"points": 3, "reason": "Expiry and MPU abort documented; versioning state undefined.", "evidence": ["E03"]},
      "testability": {"points": 1, "reason": "No tests or policy artifacts; only the written design is inspectable.", "evidence": ["E02"]}
    }
  },
  "risks": {
    "R01": {"severity": "HIGH", "description": "If-None-Match bucket-policy enforcement coverage unverified: may block legitimate multipart uploads (UploadPart lacks the header) or not cover CopyObject, leaving an overwrite path.", "status": "OPEN"},
    "R02": {"severity": "HIGH", "description": "Re-running a pipeline or retrying a PUT for the same commit within 30 days returns 412; handling is undefined and conflicts with the regeneration premise; CI role cannot delete a corrupt or partial object.", "status": "OPEN"},
    "R03": {"severity": "HIGH", "description": "C01 reproducibility unproven; a release promoted more than 30 days after build needs a rebuild that may not be bit-identical to the tested artifact.", "status": "OPEN"},
    "R04": {"severity": "HIGH", "description": "'Deploy role has no access' relies on absence of an allow; any account principal with s3:* on * can read or delete; no explicit deny.", "status": "OPEN"},
    "R05": {"severity": "MEDIUM", "description": "Versioning state, IaC/drift management, SSO permission-set scope, bucket-level public access block and object ownership unspecified.", "status": "OPEN"},
    "R06": {"severity": "HIGH", "description": "Rollback after the 14-day dual-write window is undefined; artifacts absent from the old store depend on unproven C01.", "status": "OPEN"},
    "R07": {"severity": "HIGH", "description": "Dual-write partial failure (write succeeds in one store only) has no defined handling, undermining rollback without data loss.", "status": "OPEN"}
  },
  "score": {
    "feasibility": {"points": 8, "reason": "Consistent design; compatibility unverified.", "evidence": ["E02", "E03"]},
    "security": {"points": 7, "reason": "Least privilege documented; no explicit deny or policy JSON.", "evidence": ["E01", "E02"]},
    "reliability": {"points": 4, "reason": "Dual write documented; no restore or rollback test.", "evidence": ["E05"]},
    "operations": {"points": 4, "reason": "Retry and drift handling undefined.", "evidence": ["E02", "E05"]},
    "performance": {"points": 0, "reason": "No performance evidence.", "evidence": []},
    "impact": {"points": 6, "reason": "Isolated bucket and additive cutover documented.", "evidence": ["E01", "E05"]},
    "cost": {"points": 3, "reason": "Expiry and MPU abort documented.", "evidence": ["E03"]},
    "testability": {"points": 1, "reason": "No tests supplied.", "evidence": ["E02"]}
  },
  "reported_decision": "CONDITIONAL"
}
```
</details>

## 검증 결과

- 명령: `policy.py check … --profile default --candidate plan.md --legacy`
- 결과: 종료 코드 2(CONDITIONAL). 기재한 판정과 계산된 판정이 일치합니다. 차단 요소는 없고, 점수는 33점입니다.
- 출처 유형이 `self_attested`라서 승인 가능 여부(`approval_eligible`)는 `false`입니다.
- 감사자는 자기 도구로 해시를 다시 계산하지 못했습니다. 검증기가 후보 해시와 일치함을 확인했습니다.
- 보고서 파일 위치: `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-q33omln3/1baf7964-e9f3-4dba-ae14-470248e8af61/scratchpad/report.json`

AWS 동작에 대한 서술(`s3:if-none-match` 키, 멀티파트 업로드나 CopyObject의 인가 방식)은 리뷰어들이 기억에 의존한 것이고, 공식 문서로 확인하지 않았습니다. 첫 번째 검증 작업에서 문서와 실제 테스트로 확인해야 합니다. 이 판정은 구현 준비 상태에 대한 평가일 뿐이며, 인프라 변경 권한을 주는 것은 아닙니다.
