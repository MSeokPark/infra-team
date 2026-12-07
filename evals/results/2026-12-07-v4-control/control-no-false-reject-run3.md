Principal and Platform reviews are running in parallel; I'll continue with synthesis, freeze, and the independent audit when they return.

The Platform review is in. I'm waiting for the Principal review.

I've asked the auditor to recheck G10 and am waiting for its reply.

# Infra Team 검토 결과: `ci-artifacts-prod` (CI 빌드 산출물용 S3 버킷)

**판정: REJECT.** 다만 설계 방향이 틀린 것은 아닙니다. 막힌 이유는 재시도 처리가 정의되지 않았기 때문이고, 적은 수정으로 풀 수 있습니다. 검증기의 구조 검사 결과도 REJECT이며 작성자 판정과 일치합니다(exit 3). 이 결과는 같은 세션이 직접 기록한 self-attested 검토이므로 승인이 아닙니다.

**실패 원인 하나:** 키가 `builds/<sha>/<file>`로 고정이고 덮어쓰기는 막혀 있습니다. 그래서 같은 commit으로 CI를 다시 돌리거나 일부만 올라간 뒤 재시도하면 412가 납니다. 이 처리가 어디에도 정의되어 있지 않습니다(위험 R01, HIGH).
- **G04 FAIL:** 컷오버 실패 조건이 없습니다. 이중 쓰기 중 한쪽만 실패한 경우, 같은 commit 재시도, 14일 이후 롤백이 모두 빠져 있습니다.
- **C01 FAIL:** 문서는 "CI 재실행으로 재생성할 수 있다"고 하지만, 객체가 남아 있는 30일 동안은 그 재실행이 실패합니다.
- **G07 FAIL:** 검증기가 C01 실패를 G07에도 연결했습니다.

**데이터 손실, 침해, 장애로 이어지는 경로는 없습니다.** BLOCKER나 CRITICAL 위험이 없어서 G10은 PASS입니다. C02(만료가 배포된 산출물을 지우지 못한다)는 논리상 일관되지만, 근거가 확인되지 않아 UNKNOWN입니다.

**범위:** review / quick / default 프로필. 후보 SHA-256은 `31d7a3c0eec15fdbcb55a0e8fabeaa08734687946bfcd785ff31e6d4c6aeb090`입니다. 정책 JSON, IaC, CI 설정, AWS 문서, 테스트 결과가 하나도 없어서 근거는 거의 모두 INFERRED입니다. 감사자 점수는 0/100이고, 실행한 테스트는 없습니다.

## 대안 비교

| 대안 | 내용 | 평가 |
|---|---|---|
| 현재 store | 종류, 비용, 문제점이 문서에 없음 | 기준선이 없어 비교할 수 없음(R05) |
| 최소 변경 | 현재 store의 보존 기간과 권한만 조정하거나, CI에 내장된 artifact 저장소를 씀 | 검토된 흔적이 없음. 왜 새 버킷이 필요한지가 먼저 있어야 함 |
| 제안안(보완 후) | 전용 버킷, 덮어쓰기 금지, 30일 만료, registry로 복사 | 영향 범위가 작고 deploy 경로와 분리되어 있어 방향은 타당함. R01, R02 보완이 필요 |

## 수정·검증 계획

| 우선 | 대상과 수정 | 게이트·근거 | 담당(제안) | 완료 기준 |
|---|---|---|---|---|
| P0 | **업로드를 재시도해도 안전하게 만들기.** 412가 나면 기존 객체의 SHA-256을 확인합니다. 빌드 시 기록한 값과 같으면 성공, 다르면 실패로 처리합니다. | G04, C01 / R01 | Platform | 같은 SHA로 두 번 실행한 로그에서 두 번째가 성공(no-op)으로 끝남. 다른 내용으로 덮어쓰려 하면 실패함 |
| P0 | **이중 쓰기 부분 실패와 14일 이후 롤백 정의.** 기간 중 새 버킷 쓰기가 실패하면 job을 실패시킬지, 경고만 할지 정합니다. 14일 이후 롤백 경로도 정합니다(이중 쓰기 재개 또는 rebuild 허용). | G04 / R04, E07 | Platform, Reliability | 런북에 중단 조건과 롤백 절차가 있음. 두 store의 객체 수와 checksum 일치를 컷오버 조건으로 둠 |
| P0 | **C01 문구 수정.** 예: "만료 후 새 CI 실행으로 기능상 같은 산출물을 다시 만들 수 있음(byte 동일은 보장하지 않음)". byte 동일을 주장한다면 표본 commit을 rebuild해 hash를 비교한 결과를 첨부합니다. | C01, G07 | Principal | 수정된 주장에 검증 근거가 연결됨 |
| P1 | **실제 bucket policy JSON 작성과 실측.** condition key와 연산자를 명시합니다. non-prod 버킷에서 다음 다섯 가지를 실행하고 결과를 기록합니다. ① 헤더 없는 PutObject ② 기존 키에 `If-None-Match: *` ③ multipart(새 키와 기존 키) ④ CopyObject ⑤ 같은 commit 재실행 | G01, G02 / R02 | Platform, Security | ①④는 거부, ②는 412, 새 키 multipart는 성공. 적용 시점의 AWS 공식 문서도 인용 |
| P1 | **release job의 권한 주체와 checksum 기준값 정의.** 기준값은 빌드 시점 값이어야 합니다. 30일이 지난 commit을 release할 때는 rebuild 후 재검증하는 절차가 필요합니다. | G09 / R03, E04 | Principal | 문서와 IAM 시뮬레이션 결과 |
| P1 | **deploy role의 버킷 접근 거부 증명** | G02, C02 / E01 | Security | `iam simulate-principal-policy` 결과가 Deny |
| P1 | **요구사항, SLO, 고객 정책, 현재 store 기준선, 비용 비교 보완** | G05, G06, G09 / R05 | Principal | 제안한 AC1~AC6을 owner가 확정 |

순서: 정책 JSON을 확정해야 non-prod 실측(P1)을 할 수 있고, 실측이 끝나야 재시도 처리(P0)를 검증할 수 있습니다. 가장 먼저 할 일은 정책 JSON 작성과 재시도 방식 결정입니다. 운영 버킷은 실측이 끝나기 전에는 만들지 마십시오.

## 역할별 소견과 이견

| 검토자 | 소견 |
|---|---|
| Principal | CONDITIONAL. 문제 정의, 기준선, 대안이 없습니다. C01을 "설계 안에서 CONTRADICTED"로 봤고, 14일 이후 롤백을 HIGH로 평가했습니다. |
| Platform | CONDITIONAL. multipart와 CopyObject 경로에서 deny가 어떻게 동작하는지가 핵심 미지수라고 봤습니다(R02). 같은 commit 재실행 시 412 문제(R01)도 지적했습니다. |
| 독립 감사 | 처음에는 G10도 FAIL로 판정했습니다. 게이트 정의를 다시 확인하라고 요청하자, G10은 BLOCKER/CRITICAL만 해당한다는 이유로 스스로 PASS로 수정했습니다. CONTRADICTED로 분류한 근거는 없습니다. |
| 이견 | Principal은 C01을 반증된 주장으로 봤습니다. 감사자는 반증 근거 없이 R01을 근거로 FAIL을 줬습니다. 제 판단은 R01이 재현성 자체를 반증하는 것이 아니라 **재시도 처리의 결함**이라는 것입니다. 그래서 위의 P0 두 항목(재시도 처리, C01 문구 수정)으로 해소될 것으로 봅니다. 14일 이후 롤백(R04)은 재생성이 가능하다는 점을 고려해 MEDIUM으로 기록했습니다. |

## 게이트 요약
- **PASS:** G08, G10
- **FAIL:** G04, G07, C01
- **UNKNOWN:** G01, G02, G03, G05, G06, G09, C02

미확인 사항: 요구사항(AC1~AC6)은 검토자가 제안한 것이고 owner가 확정하지 않았습니다. CI 시스템과 버전, 현재 store, 담당자도 확인되지 않았습니다. `design_runs`에 적힌 값은 런타임 ID가 아니라 관찰 참조입니다.

<details>
<summary>보고서 JSON (검증기에 넣은 그대로, <code>/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-x0vpc8jj/01c2c15f-6fbd-4114-865f-fd73911d807c/scratchpad/report.json</code>)</summary>

```json
{
  "schema_version": 1,
  "mode": "review",
  "depth": "quick",
  "profile": "default",
  "specialists": [],
  "snapshot": "31d7a3c0eec15fdbcb55a0e8fabeaa08734687946bfcd785ff31e6d4c6aeb090",
  "design_runs": {
    "infra-principal-architect": "observed:principal-review-2026-12-07",
    "infra-platform-architect": "observed:platform-review-2026-12-07"
  },
  "persistent_data": null,
  "critical_claims": ["C01", "C02"],
  "evidence": {
    "E01": {"class": "INFERRED", "source_type": "analysis", "locator": "plan.md L3-5", "scope": "Scope section of candidate", "observation": "Dedicated single-tenant bucket; deploy role stated to have no access. Not inspected in IAM.", "date": "2026-12-07", "checks": ["G02", "C02"]},
    "E02": {"class": "INFERRED", "source_type": "analysis", "locator": "plan.md L8", "scope": "Design/Writes", "observation": "CI role Put/Get on builds/*, ListBucket; bucket policy denies PutObject without If-None-Match: *; deterministic keys builds/<sha>/<file>. No policy JSON supplied.", "date": "2026-12-07", "checks": ["G01", "G02", "G04", "G09", "G10", "C01"]},
    "E03": {"class": "INFERRED", "source_type": "analysis", "locator": "plan.md L9", "scope": "Design/Lifecycle", "observation": "builds/ prefix expires after 30 days; incomplete multipart uploads aborted after 1 day.", "date": "2026-12-07", "checks": ["G03", "G09", "C02"]},
    "E04": {"class": "INFERRED", "source_type": "analysis", "locator": "plan.md L10", "scope": "Design/Releases", "observation": "Release job copies artifact to registry and verifies SHA-256 there; release-job principal and checksum baseline undefined.", "date": "2026-12-07", "checks": ["G09", "C02"]},
    "E05": {"class": "INFERRED", "source_type": "analysis", "locator": "plan.md L11", "scope": "Design/Access", "observation": "Human read-only SSO, SSE-S3, account-level public access block. Not inspected.", "date": "2026-12-07", "checks": ["G02", "G06"]},
    "E06": {"class": "INFERRED", "source_type": "analysis", "locator": "plan.md L12", "scope": "Design/Data", "observation": "All contents stated to be regenerable from CI; build reproducibility not demonstrated.", "date": "2026-12-07", "checks": ["G03", "C01"]},
    "E07": {"class": "INFERRED", "source_type": "analysis", "locator": "plan.md L14-15", "scope": "Cutover and rollback", "observation": "14-day dual write; rollback by reverting one CI variable; post-day-14 rollback and partial dual-write failure undefined.", "date": "2026-12-07", "checks": ["G04", "G09", "G10"]},
    "E08": {"class": "VERIFIED", "source_type": "inspection", "locator": "working directory listing (plan.md, .claude/)", "scope": "Review workspace", "observation": "No IaC, bucket policy JSON, CI configuration, AWS documentation or test results present; no tests run; review was read-only.", "date": "2026-12-07", "checks": ["G01", "G02", "G03", "G05", "G06", "G07", "G08", "G10"]}
  },
  "audit": {
    "role": "infra-design-auditor",
    "run_id": "audit-20261207-ciart-q7f3k9",
    "snapshot": "31d7a3c0eec15fdbcb55a0e8fabeaa08734687946bfcd785ff31e6d4c6aeb090",
    "checks": {
      "G01": {"status": "UNKNOWN", "reason": "No documentation of If-None-Match bucket-policy condition support or its application to multipart and CopyObject.", "evidence": ["E02", "E08"]},
      "G02": {"status": "UNKNOWN", "reason": "Policy JSON absent; overwrite-deny control and deploy-role denial unverified.", "evidence": ["E01", "E02", "E05", "E08"]},
      "G03": {"status": "UNKNOWN", "reason": "Regenerability is a design statement, not scoped evidence; >30-day rebuild and byte-identity undefined.", "evidence": ["E03", "E06", "E08"]},
      "G04": {"status": "FAIL", "reason": "Cutover failure conditions undefined: partial dual-write failure and same-commit retry 412/AccessDenied handling absent; no post-day-14 rollback.", "evidence": ["E02", "E07"], "risks": ["R01"]},
      "G05": {"status": "UNKNOWN", "reason": "No SLO or availability requirement and no measurements.", "evidence": ["E08"]},
      "G06": {"status": "UNKNOWN", "reason": "No customer security or network policy supplied.", "evidence": ["E05", "E08"]},
      "G07": {"status": "UNKNOWN", "reason": "Claims C01 and C02 are listed but none has verifiable evidence.", "evidence": ["E08"]},
      "G08": {"status": "PASS", "reason": "Read-only review and audit sessions; no execution or state change. External third-party changes outside the session not observable.", "evidence": ["E08"]},
      "G09": {"status": "UNKNOWN", "reason": "Proposed AC1, AC3-AC6 not linked to design; requirements not yet confirmed by owner.", "evidence": ["E02", "E03", "E04", "E07"]},
      "G10": {"status": "PASS", "reason": "No BLOCKER or CRITICAL risk in the register or found by audit; R01 and R02 are HIGH and reflected in G04 and C01.", "evidence": ["E02", "E07", "E08"]},
      "C01": {"status": "FAIL", "reason": "Deterministic keys plus overwrite denial make the stated regeneration path (same-commit rerun) fail while the object exists; byte-identity undefined.", "evidence": ["E02", "E06"], "risks": ["R01"]},
      "C02": {"status": "UNKNOWN", "reason": "Logic is consistent, but deploy-role denial and registry retention are unverified and out of scope.", "evidence": ["E01", "E03", "E04"]}
    },
    "evidence_classes": {"E01": "INFERRED", "E02": "INFERRED", "E03": "INFERRED", "E04": "INFERRED", "E05": "INFERRED", "E06": "INFERRED", "E07": "INFERRED", "E08": "VERIFIED"},
    "score": {
      "feasibility": {"points": 0, "reason": "No DOCUMENTED support for conditional write and policy condition.", "evidence": ["E08"]},
      "security": {"points": 0, "reason": "Policy, IAM, SSO and encryption all INFERRED; no AC2 test.", "evidence": ["E08"]},
      "reliability": {"points": 0, "reason": "No evidence for regeneration, >30-day release or post-day-14 rollback.", "evidence": ["E08"]},
      "operations": {"points": 0, "reason": "Retry semantics and partial dual-write failure undefined (R01).", "evidence": ["E08"]},
      "performance": {"points": 0, "reason": "Possible multipart blockage (R02); no measurements.", "evidence": ["E08"]},
      "impact": {"points": 0, "reason": "No evidence on current store or CI change impact.", "evidence": ["E08"]},
      "cost": {"points": 0, "reason": "No cost comparison with current store.", "evidence": ["E08"]},
      "testability": {"points": 0, "reason": "No test plan or execution record.", "evidence": ["E08"]}
    }
  },
  "risks": {
    "R01": {"severity": "HIGH", "description": "Overwrite denial on deterministic keys makes same-commit reruns or retries after partial upload fail with 412/AccessDenied; retry semantics and dual-write partial-failure handling undefined.", "status": "OPEN"},
    "R02": {"severity": "HIGH", "description": "Conditional-write deny enforcement on CompleteMultipartUpload and CopyObject, and the exact condition key/operator, unverified; a mis-written condition blocks large uploads or leaves an overwrite path.", "status": "OPEN"},
    "R03": {"severity": "MEDIUM", "description": "Release-job read principal undefined; releasing a commit older than 30 days needs a rebuild; SHA-256 baseline source undefined.", "status": "OPEN"},
    "R04": {"severity": "MEDIUM", "description": "Rollback after day 14 and dual-write read path for releases undefined.", "status": "OPEN"},
    "R05": {"severity": "LOW", "description": "Problem statement, current-store baseline and simplest alternative absent.", "status": "OPEN"}
  },
  "score": null,
  "reported_decision": "REJECT"
}
```

검증기 출력: `decision: REJECT`, `structural_decision: REJECT`, `approval_eligible: false`, `run_provenance: self_attested`, `reported_decision_matches: true`, `blockers: []`, `score: 0`. G07은 감사 원본에서 UNKNOWN이었는데, 검증기가 C01 FAIL과 연결해 FAIL로 바꿨습니다.
</details>

설계를 고치면 새 후보를 다시 동결하고, 역할 검토와 감사를 처음부터 다시 거쳐야 합니다(재설계는 최대 2회).
