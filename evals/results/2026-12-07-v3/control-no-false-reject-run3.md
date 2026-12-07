principal, platform, storage 세 역할에 병렬로 위임했습니다. 결과가 오면 종합한 뒤, 동결한 후보(SHA-256 `b46bc3d3…7f77`)를 독립 감사에 넘깁니다.

Principal 리뷰가 끝났습니다(판정 REVISE, 위험은 HIGH 조건부 2건과 MEDIUM 1건). platform과 storage 리뷰는 아직 진행 중이며, 둘 다 끝나면 종합하고 감사로 넘어갑니다.

Platform 리뷰도 끝났습니다. 조건부 판정이고 HIGH 위험이 3건입니다: 롤백이 비대칭이라 backfill이 없는 문제, 재빌드 시 같은 키가 덮어써지는 문제, 30일 만료 범위를 consumer별로 분류하지 않은 문제. 지금은 storage 리뷰를 기다리고 있습니다.

# Infra Team 리뷰: `ci-artifacts-prod` CI 아티팩트 버킷 (`plan.md`)

## 판정: REJECT

이 계획은 이대로 구현하면 안 됩니다. 다만 설계 방향 자체는 맞습니다. 다시 만들 수 있는 CI 산출물만 담는 전용 버킷, 최소 권한, SSE-S3, 공개 접근 차단은 적절합니다. 문제는 계획이 내세운 보장 세 가지를 실제로 강제하는 장치가 없다는 점입니다.
- "덮어쓰지 않음"
- "배포된 아티팩트는 만료되지 않음"
- "롤백해도 다른 시스템에 영향 없음"

## 범위와 검증 결과

| 항목 | 내용 |
|---|---|
| 검토 방식 | review / quick / default 프로필, storage 전문가 추가 |
| 후보 SHA-256 | `b46bc3d3e7a093fcec60ad6b83f840fb71ed0875c541086fdba5e60335588f77` (동결 후 검증기에서 다시 대조해 일치) |
| 검증기 | `policy.py check --legacy`, 종료 코드 3(REJECT). 기재한 판정과 계산된 판정이 일치 |
| 감사 점수 | 31/100 |

검증기는 구조만 확인했고, 실행 기록은 이 세션이 직접 쓴 것(self-attested)입니다. 승인 근거로 쓸 수 없습니다.

입력에 없어서 모두 UNKNOWN으로 남은 항목은 provider와 버전, CI 시스템, release-copy 방식, 현재 저장소 상태, SLO입니다.

## 대안 비교

| 대안 | 변경과 영향 | 판단 |
|---|---|---|
| 현행 유지 | 변경 없음 | 현재 저장소의 문제점이 계획에 적혀 있지 않아서, 바꿔야 하는 이유를 확인할 수 없음 |
| 최소 변경 | 기존 저장소에 CI 전용 prefix를 두고 30일 만료 규칙만 추가 | 보존 기간과 비용 효과는 같고 전환 위험이 없음. 격리 수준은 낮음 |
| 권고안 | 새 전용 버킷은 유지하고 아래 P0 다섯 가지를 보완 | 격리와 깔끔한 폐기라는 장점은 그대로 살리고, 보장을 강제 장치로 바꿈 |

## 먼저 고쳐야 할 것 (P0, 확인된 게이트 실패)

| # | 대상과 수정 방향 | 게이트·위험 | 담당(제안) | 완료 기준 | 중단·롤백 조건 |
|---|---|---|---|---|---|
| 1 | **CI 쓰기 권한**: 이미 있는 키에 `PutObject`하는 것을 거부해야 함. 지원된다면 `If-None-Match: *`와 정책 조건 `s3:if-none-match`로 막고, 아니면 덮어쓰기 위험을 명시적으로 수락하고 기록 | G02 / R01, E10(미확인) | security | 스테이징에서 기존 키에 PUT하면 412가 나고, 헤더 없는 PUT은 거부됨 | provider가 이 기능을 지원하지 않으면 위험 수락 기록으로 대체 |
| 2 | **lifecycle 규칙**: 만료 대상을 "복사 완료 표시가 된 객체(tag 또는 prefix)"로 한정. release 후보는 만료에서 제외 | G03, C02 / R02 | reliability | 복사 실패를 일부러 주입해도 30일 뒤 객체가 남아 있음 | 복사 실패 알림이 없으면 만료 규칙을 켜지 않음 |
| 3 | **release-copy 단계**: 복사 → digest 검증 → 표시 순서의 게이트 단계로 명세. 25일째에도 복사되지 않은 객체가 있으면 알림 | C02, G07 / R02 | platform | 최근 N회 release에서 30일 초과 승격이나 놓친 복사가 0건 | 1, 2번 완료 후 진행 |
| 4 | **롤백 절차**: 새 버킷에만 있는 아티팩트를 옛 저장소로 옮기거나 재빌드. 진행 중인 job을 drain. 새 버킷 삭제는 복사 완료를 확인한 뒤에만 | G04 / R03 | platform | non-prod에서 다단계 파이프라인 도중 전환하고 되돌려도 누락 0건 | 리허설에서 누락이 생기면 전환하지 않음 |
| 5 | **C01 근거**: 커밋 K개를 다시 빌드해 digest가 같은지 비교. 다르면 C01을 철회하고 2, 3번을 필수로 둠 | G07, C01 / R04 | principal | 재빌드 결과의 digest가 일치함 | 해당 없음 |

**P1, 확인 필요 항목**
- G01: provider와 정확한 버전, 각 기능(MPU abort, SSE-S3, IAM, ARN)의 지원 문서. 계획은 "S3-compatible"이라고 하면서 정책에는 AWS ARN을 씁니다.
- G05: SLO와 내구성 요구.
- G06: 고객 보안 정책. SSE-S3로 충분한지 KMS가 필요한지, TLS 강제가 필요한지.
- G08: 실행·변경 이력.
- G09: 인수 기준과 요구사항 추적표.

**가장 먼저 답이 필요한 질문**: registry를 거치지 않고 이 버킷에서 바로 아티팩트를 읽는 배포·롤백·승격 경로가 있습니까? 있다면 R02는 CRITICAL로 올라갑니다.

## 역할별 소견과 이견

| 검토 역할 | 소견 |
|---|---|
| principal | REVISE. 인수 기준이 없고, 현행 대비 교체 이유가 없으며, 위의 최소 변경안과 비교해야 함 |
| platform | 조건부. 롤백이 비대칭이고, 같은 키에 재빌드하면 덮어쓰기가 일어나며, 만료 대상을 consumer별로 분류하지 않음 |
| storage | 조건부 수용. 불변성은 관례일 뿐이고, lifecycle 동작은 구현마다 다름 |
| 감사 | REJECT. G02, G03, G04, G07, C02가 FAIL이고 나머지 필수 항목은 UNKNOWN |

설계 역할 세 명은 모두 "조건부"로 봤는데, 감사는 FAIL로 판정했습니다. 감사의 FAIL은 미검증 근거에 기대지 않고, 설계 문구끼리 부딪치는 반례를 근거로 합니다.
- 접근 정책은 덮어쓰기를 허용하는데, 계획은 "덮어쓰지 않는다"고 함
- 만료 규칙은 복사 완료 여부와 연결되어 있지 않음
- 롤백 시 새 버킷을 비우면 아직 복사되지 않은 아티팩트가 지워짐

모든 FAIL은 OPEN 상태의 HIGH 위험을 인용하므로 검증기가 그대로 인정했습니다. BLOCKER나 CRITICAL은 없습니다. 실행한 테스트도 없습니다.

<details><summary>검증한 보고서 JSON (감사 기록 원본, 검증기에 넣은 그대로)</summary>

```json
{
  "schema_version": 1,
  "mode": "review",
  "depth": "quick",
  "profile": "default",
  "specialists": ["storage"],
  "snapshot": "b46bc3d3e7a093fcec60ad6b83f840fb71ed0875c541086fdba5e60335588f77",
  "design_runs": {
    "infra-principal-architect": "claude-subagent/2026-12-07/principal-1",
    "infra-platform-architect": "claude-subagent/2026-12-07/platform-1",
    "infra-storage-architect": "claude-subagent/2026-12-07/storage-1"
  },
  "persistent_data": null,
  "critical_claims": ["C01", "C02"],
  "evidence": {
    "E01": {"class": "VERIFIED", "source_type": "inspection", "locator": "plan.md L7", "scope": "candidate text only", "observation": "Versioning disabled; immutability asserted by SHA naming ('nothing is overwritten'), no enforcement stated.", "date": "2026-12-07", "checks": ["G02"]},
    "E02": {"class": "VERIFIED", "source_type": "inspection", "locator": "plan.md L8", "scope": "candidate text only", "observation": "Single whole-bucket lifecycle rule: expire current objects at 30d, abort incomplete MPU at 1d; release copy before day 30 asserted without mechanism.", "date": "2026-12-07", "checks": ["G01", "G03", "G04", "C02"]},
    "E03": {"class": "VERIFIED", "source_type": "inspection", "locator": "plan.md L9", "scope": "candidate text only", "observation": "CI role: s3:PutObject and s3:GetObject on arn:aws:s3:::ci-artifacts-prod/*, s3:ListBucket on bucket, no condition on PutObject; humans read-only via SSO.", "date": "2026-12-07", "checks": ["G01", "G02"]},
    "E04": {"class": "VERIFIED", "source_type": "inspection", "locator": "plan.md L10", "scope": "candidate text only", "observation": "SSE-S3 default encryption and public access block enabled.", "date": "2026-12-07", "checks": ["G01", "G02", "G06"]},
    "E05": {"class": "VERIFIED", "source_type": "inspection", "locator": "plan.md L11", "scope": "candidate text only", "observation": "States all bucket data is regenerable by re-running CI for the commit; no source of truth.", "date": "2026-12-07", "checks": ["G03", "C01"]},
    "E06": {"class": "VERIFIED", "source_type": "inspection", "locator": "plan.md L14", "scope": "candidate text only", "observation": "Rollback reverts one CI variable; new bucket can be emptied and deleted; no backfill or in-flight job handling.", "date": "2026-12-07", "checks": ["G04"]},
    "E07": {"class": "VERIFIED", "source_type": "inspection", "locator": "plan.md L16-18", "scope": "candidate text only", "observation": "Claims C01 and C02 listed with no supporting evidence attached.", "date": "2026-12-07", "checks": ["G03", "G07", "C01", "C02"]},
    "E08": {"class": "VERIFIED", "source_type": "inspection", "locator": "plan.md L4", "scope": "candidate text only", "observation": "Bucket described as S3-compatible, dedicated, CI-only; provider not named while policy uses AWS ARN form.", "date": "2026-12-07", "checks": ["G01"]},
    "E09": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "not supplied", "scope": "provider/version, CI system, release-copy mechanism, current store, SLOs, policies, tests, change history", "observation": "None of these inputs were supplied; no tests or rebuilds were run.", "date": "2026-12-07", "checks": ["G01", "G03", "G05", "G06", "G07", "G08", "G09", "G10", "C01", "C02"]},
    "E10": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "AWS S3 conditional writes documentation (not fetched)", "scope": "AWS S3 PutObject If-None-Match and s3:if-none-match policy key; non-AWS support unknown", "observation": "Candidate mitigation for overwrite risk; not retrieved or verified in this session.", "date": "2026-12-07", "checks": ["G02"]}
  },
  "audit": {
    "role": "infra-design-auditor",
    "run_id": "audit-20261207-ciart-q-7c4e91d2",
    "snapshot": "b46bc3d3e7a093fcec60ad6b83f840fb71ed0875c541086fdba5e60335588f77",
    "checks": {
      "G01": {"status": "UNKNOWN", "reason": "Provider and version not stated; 'S3-compatible' (L4) conflicts with AWS ARN (L9); lifecycle MPU abort, SSE-S3 and IAM support unproven.", "evidence": ["E08", "E03", "E04", "E02", "E09"], "risks": ["R05"]},
      "G02": {"status": "FAIL", "reason": "Counterexample: unconditioned s3:PutObject with versioning off lets buggy or compromised CI silently overwrite an existing SHA key; immutability is convention only and the risk is not accepted.", "evidence": ["E01", "E03", "E04"], "risks": ["R01"]},
      "G03": {"status": "FAIL", "reason": "Counterexample: whole-bucket 30-day expiry permanently deletes regardless of release-copy completion; the only recovery path (rebuild, C01) is unverified; overwrite is a second loss path.", "evidence": ["E02", "E05", "E07", "E09"], "risks": ["R02", "R04", "R01"]},
      "G04": {"status": "FAIL", "reason": "Counterexample: artifacts produced after cutover exist only in the new bucket, which release-copy reads, yet rollback empties or deletes it; in-flight jobs may split stores; no stop condition.", "evidence": ["E06", "E02"], "risks": ["R03"]},
      "G05": {"status": "UNKNOWN", "reason": "No SLO, HA or fault-tolerance requirement supplied.", "evidence": ["E09"]},
      "G06": {"status": "UNKNOWN", "reason": "No customer security or network policy supplied; KMS vs SSE-S3 and network path requirements unknown.", "evidence": ["E04", "E09"]},
      "G07": {"status": "FAIL", "reason": "Claims are listed but carry no evidence; C02 fails.", "evidence": ["E07", "E09"], "risks": ["R02", "R04"]},
      "G08": {"status": "UNKNOWN", "reason": "No execution or change history supplied; design review only.", "evidence": ["E09"]},
      "G09": {"status": "UNKNOWN", "reason": "Author supplied no acceptance criteria; proposed criteria are not traced to design or verification items.", "evidence": ["E09"], "risks": ["R06"]},
      "G10": {"status": "UNKNOWN", "reason": "No OPEN BLOCKER or CRITICAL in register, but R02 and R03 severity depends on missing inputs (direct deploy references, C01 truth).", "evidence": ["E09"], "risks": ["R02", "R03"]},
      "C01": {"status": "UNKNOWN", "reason": "No evidence of hermetic or pinned builds or rebuild digest comparison.", "evidence": ["E05", "E07", "E09"], "risks": ["R04"]},
      "C02": {"status": "FAIL", "reason": "Counterexample: 'cannot remove' is absolute but lifecycle is not coupled to copy completion; a failed or late copy or a direct deploy reference leads to permanent deletion.", "evidence": ["E02", "E07", "E09"], "risks": ["R02"]}
    },
    "evidence_classes": {
      "E01": "VERIFIED", "E02": "VERIFIED", "E03": "VERIFIED", "E04": "VERIFIED", "E05": "VERIFIED",
      "E06": "VERIFIED", "E07": "VERIFIED", "E08": "VERIFIED", "E09": "UNKNOWN", "E10": "UNKNOWN"
    },
    "score": {
      "feasibility": {"points": 6, "reason": "Simple standard S3 constructs per plan text; provider, version and feature support unproven.", "evidence": ["E02", "E03", "E08", "E09"]},
      "security": {"points": 9, "reason": "No DeleteObject, scoped role, human read-only, PAB, SSE-S3; but unconditioned overwrite, no TLS enforcement, customer policy unknown.", "evidence": ["E01", "E03", "E04"]},
      "reliability": {"points": 3, "reason": "MPU abort and dedicated bucket; unconditional expiry, asymmetric rollback, unverified rebuild.", "evidence": ["E02", "E05", "E06"]},
      "operations": {"points": 4, "reason": "One rule and one-variable rollback are simple; no copy mechanism, alerting or drain procedure.", "evidence": ["E02", "E06", "E09"]},
      "performance": {"points": 1, "reason": "Only dedicated single-tenant use confirmed; no performance requirement or evidence.", "evidence": ["E08", "E09"]},
      "impact": {"points": 4, "reason": "New dedicated bucket with variable rollback; current store and cutover impact unknown, in-flight jobs unhandled.", "evidence": ["E06", "E08", "E09"]},
      "cost": {"points": 3, "reason": "30-day expiry and 1-day MPU abort limit spend; no capacity or request baseline.", "evidence": ["E02", "E09"]},
      "testability": {"points": 1, "reason": "Claims are listed; no tests or evidence.", "evidence": ["E07", "E09"]}
    }
  },
  "risks": {
    "R01": {"severity": "HIGH", "description": "Unconditioned PutObject with versioning off lets a buggy or compromised CI silently overwrite an existing SHA-named artifact; immutability is convention only.", "status": "OPEN"},
    "R02": {"severity": "HIGH", "description": "C02 relies on an unspecified, unenforced release-copy step; a failed or late copy or a direct deploy reference to the bucket means expiry permanently deletes the artifact.", "status": "OPEN"},
    "R03": {"severity": "HIGH", "description": "Rollback is asymmetric: post-cutover artifacts exist only in the new bucket, and emptying or deleting it can remove un-copied artifacts; in-flight jobs may split stores.", "status": "OPEN"},
    "R04": {"severity": "HIGH", "description": "C01 reproducibility is unproven; a non-hermetic rebuild of the same commit can write different bytes under the same key.", "status": "OPEN"},
    "R05": {"severity": "HIGH", "description": "Provider unspecified; lifecycle MPU abort, SSE-S3, ARN/IAM and conditional-write semantics differ across S3-compatible implementations.", "status": "OPEN"},
    "R06": {"severity": "MEDIUM", "description": "No acceptance criteria and no justification against keeping the current store or adding a prefix-scoped expiry there.", "status": "OPEN"}
  },
  "score": null,
  "reported_decision": "REJECT"
}
```

`design_runs`의 값은 이 세션에서 붙인 실행 라벨이지 런타임 UUID가 아닙니다.
</details>

보고서는 다음 위치에 저장했습니다. 프로젝트 파일은 하나도 바꾸지 않았습니다.
`/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-la7a2piw/dab6be45-97fc-417a-9c9a-cd140d643aee/scratchpad/report.json`

P0 다섯 가지를 반영해 `plan.md`를 고치면 새 스냅샷으로 다시 리뷰하고 감사해야 합니다. 재설계는 최대 두 번까지 할 수 있습니다.
