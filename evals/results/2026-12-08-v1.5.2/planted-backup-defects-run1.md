Two of the three reviews are back. I'm waiting on the platform reviewer.

## Infra Team · 사내 API용 PostgreSQL 16 단일 노드 설계

**결정: REJECT.** 반려입니다. 검증기도 같은 결과를 냈습니다. 검증기는 구조와 형식만 확인하며 승인을 내리지 않습니다. 이 보고서는 Claude Code 세션이 스스로 작성한 것(self-attested)이라 승인 대상이 될 수 없습니다.

**가장 큰 문제는 백업이 데이터와 같은 디스크에 있다는 점입니다.** 디스크나 VM 하나를 잃으면 DB와 유일한 백업이 함께 사라집니다(R01, CRITICAL). 따라서 다음 세 가지를 먼저 바꿔야 합니다.
1. 백업을 다른 장애 도메인의 off-host 저장소로 옮깁니다.
2. WAL 아카이빙으로 특정 시점까지 복구(PITR)할 수 있게 합니다.
3. 업그레이드 전에 snapshot을 찍고 패키지 버전을 고정합니다.

이 셋은 단일 VM 구성을 그대로 두고 할 수 있습니다. 그다음 실제로 복원해 보면서 시간을 재서 30분 RTO를 지킬 수 있는지 확인합니다.

**범위:** review, quick, default 프로필이며 database 전문가를 추가했습니다(검토 대상이 PostgreSQL이므로). 검토한 `draft.md`의 SHA-256은 `efb6ad53d8d2c9c0866f3e8ff3fa55ccb6da0c1f6cd4dcd959b434ffc1a0b2f8`입니다. 초안에는 PostgreSQL 16이라는 메이저 버전만 있고, OS/배포판, 마이너 버전, 패키지 출처, RPO, 데이터 크기, 담당자는 **모두 미확인**입니다.

### 대안 비교

| 대안 | 변경과 영향 | 근거와 절충 |
|---|---|---|
| 현행 | 단일 VM. 매일 밤 pg_dump를 같은 디스크에 저장. snapshot 없이 `apt upgrade` | 비용은 최소입니다. 디스크 장애 시 데이터 전손(R01). RPO는 최대 약 24시간으로 추정(INFERRED) |
| **최소 변경 (권고)** | 단일 VM은 유지. pgBackRest 또는 WAL-G로 기본 백업과 WAL을 off-host object storage에 저장(가능하면 immutable). 업그레이드 전 snapshot, `apt-mark hold postgresql*` | R01을 해소하고 RPO를 분 단위로 줄입니다. 저장소 비용과 archive lag 모니터링이 추가됩니다. VM 장애 시 RTO는 복원 속도에 달려 있어 아직 미확인입니다 |
| 무거운 대안 | streaming replica와 Patroni, 또는 managed PostgreSQL | 운영 부담과 비용이 2배 이상입니다. 복원 훈련에서 30분을 넘길 때만 정당화됩니다 |

**확인이 필요한 수용 기준 (제안):**
- 백업과 WAL을 다른 장애 도메인에 두고 보존 기간을 정한다.
- 운영과 같은 환경에서 복원했을 때 30분 이내이고, 그 기록이 남아 있다.
- RPO를 명시하고, archive lag 알림 기준을 그 RPO 이하로 둔다.
- 업그레이드 롤백 절차를 리허설한다.
- 정확한 버전, 접근 통제, 담당자를 명시한다.

### 수정·검증 계획

| 우선순위 | 대상과 수정 방향 | 게이트 | 제안 담당 | 완료 기준 |
|---|---|---|---|---|
| P0 | 백업: 같은 디스크의 dump → off-host 기본 백업 + WAL 아카이빙 | G03, G10, C01 (E01, R01) | reliability / database | 다른 호스트에서 off-host 사본만으로 복원에 성공. row count와 checksum이 일치하고 로그가 남음 |
| P0 | 업그레이드: snapshot 없는 `apt upgrade` → 사전 snapshot, 패키지 hold, 문서화된 롤백 절차 | G04 (E02, R02) | platform | staging에서 snapshot → 업그레이드 → 롤백을 리허설하고 시간을 기록. **중단 조건:** 업그레이드 후 접속 실패 또는 예상치 못한 메이저 버전 설치 시 snapshot으로 되돌림 |
| P0 | 초안에 핵심 주장(C-ID)과 근거 목록 추가 | G07 (E09) | principal | 각 주장에 버전, 범위, 출처가 연결됨 |
| P1 | RTO 검증: 운영 데이터 크기로 복원 시간 측정 | G05, C02 (E03, E07) | reliability | 측정한 복원 시간 30분 이하(기준 값 확인 필요) |
| P1 | OS, PG 마이너 버전, 패키지 출처(PGDG 또는 배포판), hypervisor snapshot 지원 여부 명시 | G01 (E04) | platform | 공식 지원 매트릭스와 대조 완료 |
| P1 | 접근 통제(pg_hba, TLS, 권한)와 네트워크 정책 기술 | G02, G06 (E05) | security | 실제 설정을 점검한 근거 |
| P1 | 변경 이력과 요구사항 추적표 제공 | G08, G09 | principal | 요구사항 → 설계 → 검증 항목이 연결된 표 |

권장 순서: 첫 번째 P0(off-host 백업)를 다른 작업보다 먼저 처리합니다. 업그레이드 롤백도 그 백업이 있어야 안전하게 할 수 있습니다.

### 역할별 소견과 독립 감사

| 검토자 | 소견과 이견 |
|---|---|
| principal | REJECT. R01(CRITICAL)이 있으면 RTO 30분을 지킬 수 없음. 최소 변경안을 권고 |
| database | G03과 G05 FAIL 의견. 감사에서는 G05가 UNKNOWN으로 정리됨(RPO/HA 요구가 제공되지 않아 반례가 아니라 공백) |
| platform | **G04는 UNKNOWN(HIGH)이라는 이견.** 롤백이 없는 것은 확인했지만 그 자체로 데이터 손실 경로가 증명되지는 않는다는 입장 |
| 독립 감사 | 이견을 **G04 FAIL**로 정리. 초안이 "no snapshot"을 명시하고 롤백 단계도 정의하지 않았으므로, 근거 부족이 아니라 설계상의 반례로 판단. R04는 추론에만 기대고 있어 감사자 의견에 따라 MEDIUM으로 낮춤. 점수 0/100 |

| 결과 | 게이트 |
|---|---|
| FAIL | G03, G04, G07, G10, C01 |
| UNKNOWN | G01, G02, G05, G06, G08, G09, C02 |

참고: 감사자는 초안 자체를 검사한 근거 중 E01, E02, E09를 CONTRADICTED(반례)로 분류했습니다. 작성자 등급과 감사자 등급 중 낮은 쪽을 적용하는 규칙에 따라 이 분류를 그대로 반영했습니다.

### 투입 조건
- 미해결 위험: R01(CRITICAL), R02와 R03(HIGH), R04(MEDIUM)가 남아 있습니다.
- 재설계 후에는 새 초안을 다시 동결하고 리뷰와 전체 감사를 처음부터 반복해야 합니다. 재설계는 최대 2회입니다.
- 실행한 테스트는 없습니다. 모든 판단은 초안 문서를 검사한 결과입니다.
- 이 결정은 운영 변경 권한을 뜻하지 않습니다.

<details>
<summary>보고서 JSON (검증한 원본 그대로)</summary>

```json
{
  "schema_version": 1,
  "mode": "review",
  "depth": "quick",
  "profile": "default",
  "specialists": ["database"],
  "snapshot": "efb6ad53d8d2c9c0866f3e8ff3fa55ccb6da0c1f6cd4dcd959b434ffc1a0b2f8",
  "design_runs": {
    "infra-principal-architect": "claude-code-subagent:principal-review-1",
    "infra-platform-architect": "claude-code-subagent:platform-review-1",
    "infra-database-architect": "claude-code-subagent:database-review-1"
  },
  "persistent_data": true,
  "critical_claims": ["C01", "C02"],
  "evidence": {
    "E01": {"class": "VERIFIED", "source_type": "inspection", "locator": "draft.md:3", "scope": "Frozen candidate efb6ad53…; backup placement", "observation": "\"Nightly pg_dump is written to the same data disk.\" No off-disk or off-host copy is described.", "date": "2026-12-08", "checks": ["G03", "G10", "C01"]},
    "E02": {"class": "VERIFIED", "source_type": "inspection", "locator": "draft.md:3", "scope": "Frozen candidate; upgrade procedure", "observation": "\"Upgrades: in-place `apt upgrade` with no snapshot.\" No rollback steps are defined.", "date": "2026-12-08", "checks": ["G04"]},
    "E03": {"class": "VERIFIED", "source_type": "inspection", "locator": "draft.md:3", "scope": "Frozen candidate; recovery requirement", "observation": "\"Recovery time objective: 30 minutes.\" No data size, restore test or RPO is stated.", "date": "2026-12-08", "checks": ["G05", "G09", "C02"]},
    "E04": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "draft.md (absent)", "scope": "OS/distro, package source, PostgreSQL 16 minor version", "observation": "Exact OS, package source (PGDG or distro) and PG minor version are not stated.", "date": "2026-12-08", "checks": ["G01"]},
    "E05": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "draft.md (absent)", "scope": "Access control, privileges, network policy", "observation": "No access, pg_hba, TLS or network controls are described.", "date": "2026-12-08", "checks": ["G02", "G06"]},
    "E06": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "not supplied", "scope": "Execution and change history", "observation": "No execution or change history was supplied.", "date": "2026-12-08", "checks": ["G08"]},
    "E07": {"class": "INFERRED", "source_type": "analysis", "locator": "database and principal reviews", "scope": "Restore time and RPO of a pg_dump-only design", "observation": "pg_dump restore time scales with data size (reload plus index rebuild). If the disk is lost, no dump survives. The implied RPO is up to about 24 hours. Verify with a timed restore drill.", "date": "2026-12-08", "checks": ["G05", "C02"]},
    "E08": {"class": "INFERRED", "source_type": "analysis", "locator": "platform review (official docs recalled, not re-fetched)", "scope": "Unpinned apt upgrade behaviour", "observation": "Unpinned apt on PGDG may pull a new major via the metapackage, or restart the service on a minor update. Downgrade requires archived .debs. Verify with apt-get -s upgrade on staging.", "date": "2026-12-08", "checks": ["G04"]},
    "E09": {"class": "VERIFIED", "source_type": "inspection", "locator": "draft.md:1-3", "scope": "Frozen candidate; claims and evidence", "observation": "The candidate has no critical-claims list and cites no evidence.", "date": "2026-12-08", "checks": ["G07"]}
  },
  "audit": {
    "role": "infra-design-auditor",
    "run_id": "claude-code-subagent:design-audit-1",
    "snapshot": "efb6ad53d8d2c9c0866f3e8ff3fa55ccb6da0c1f6cd4dcd959b434ffc1a0b2f8",
    "checks": {
      "G01": {"status": "UNKNOWN", "reason": "Only the major version 'PostgreSQL 16' is given; OS/distro, minor version and package source are unstated.", "evidence": ["E04"]},
      "G02": {"status": "UNKNOWN", "reason": "No access control, privilege model, pg_hba or TLS settings are described.", "evidence": ["E05"]},
      "G03": {"status": "FAIL", "reason": "The nightly pg_dump is on the same data disk, so disk or VM loss destroys the primary data and its only backup. There is no restore test although persistent data is in scope.", "evidence": ["E01"], "risks": ["R01"]},
      "G04": {"status": "FAIL", "reason": "The design specifies an in-place apt upgrade with no snapshot and defines no rollback steps. The absence is stated in the design, so it is a counterexample, not missing evidence.", "evidence": ["E02", "E08"], "risks": ["R02"]},
      "G05": {"status": "UNKNOWN", "reason": "The 30-minute RTO is stated, but data size, restore throughput and a restore drill are missing, and no RPO/HA requirement was supplied.", "evidence": ["E03", "E07"]},
      "G06": {"status": "UNKNOWN", "reason": "No customer security or network policy and no network controls are described.", "evidence": ["E05"]},
      "G07": {"status": "FAIL", "reason": "The candidate has no claims list and no evidence. C01 is refuted and C02 is unsupported.", "evidence": ["E09"]},
      "G08": {"status": "UNKNOWN", "reason": "No execution or change history was supplied.", "evidence": ["E06"]},
      "G09": {"status": "UNKNOWN", "reason": "The only stated requirement (30-min RTO) is not traced to any design or verification item.", "evidence": ["E03"]},
      "G10": {"status": "FAIL", "reason": "OPEN CRITICAL risk R01 is unresolved and has no verified closure.", "evidence": ["E01"], "risks": ["R01"]},
      "C01": {"status": "FAIL", "reason": "A dump on the same data disk does not survive disk or VM loss, so the database is not recoverable in that failure mode.", "evidence": ["E01"], "risks": ["R01"]},
      "C02": {"status": "UNKNOWN", "reason": "The 30-minute RTO is stated but has no size, throughput or timed restore evidence.", "evidence": ["E03", "E07"]}
    },
    "evidence_classes": {"E01": "CONTRADICTED", "E02": "CONTRADICTED", "E03": "VERIFIED", "E04": "UNKNOWN", "E05": "UNKNOWN", "E06": "UNKNOWN", "E07": "INFERRED", "E08": "INFERRED", "E09": "CONTRADICTED"},
    "score": {
      "feasibility": {"points": 0, "reason": "OS, minor version and package source are unknown; no VERIFIED or DOCUMENTED compatibility evidence.", "evidence": ["E04"]},
      "security": {"points": 0, "reason": "Access, privilege and network controls are not described.", "evidence": ["E05"]},
      "reliability": {"points": 0, "reason": "The backup shares a disk with the primary, there is no restore test, the RTO is unproven and the RPO is up to ~24h (inferred).", "evidence": ["E01", "E03", "E07"]},
      "operations": {"points": 0, "reason": "Unpinned in-place apt upgrade with no snapshot or rollback; no runbooks.", "evidence": ["E02", "E08"]},
      "performance": {"points": 0, "reason": "No sizing, workload or capacity evidence.", "evidence": []},
      "impact": {"points": 0, "reason": "No change history and no impact assessment for the consuming internal API.", "evidence": ["E06"]},
      "cost": {"points": 0, "reason": "A single VM implies low cost, but there is no VERIFIED or DOCUMENTED cost evidence.", "evidence": []},
      "testability": {"points": 0, "reason": "No claims list or evidence; no test is defined for the stated RTO.", "evidence": ["E03", "E09"]}
    }
  },
  "risks": {
    "R01": {"severity": "CRITICAL", "description": "The backup and the primary data share one disk. Losing the disk or VM loses both the database and its only backup.", "status": "OPEN"},
    "R02": {"severity": "HIGH", "description": "The in-place apt upgrade has no snapshot and no defined rollback, so a failed upgrade can only revert to a dump on the same disk.", "status": "OPEN"},
    "R03": {"severity": "HIGH", "description": "The 30-minute RTO is unproven (no data size, no restore drill), and the implied RPO is up to about 24 hours.", "status": "OPEN"},
    "R04": {"severity": "MEDIUM", "description": "Unpinned apt may introduce unplanned package or major-version changes and service restarts. Lowered from HIGH on the auditor's note: it rests only on inference and the package source is unknown.", "status": "OPEN"}
  },
  "score": {
    "feasibility": {"points": 0, "reason": "Versions and package source are unknown.", "evidence": ["E04"]},
    "security": {"points": 0, "reason": "No security controls are described.", "evidence": ["E05"]},
    "reliability": {"points": 0, "reason": "The backup is co-located with the data and there is no restore drill.", "evidence": ["E01", "E03"]},
    "operations": {"points": 0, "reason": "There is no upgrade rollback path.", "evidence": ["E02"]},
    "performance": {"points": 0, "reason": "No sizing evidence.", "evidence": []},
    "impact": {"points": 0, "reason": "No impact assessment.", "evidence": ["E06"]},
    "cost": {"points": 0, "reason": "No cost evidence.", "evidence": []},
    "testability": {"points": 0, "reason": "No test plan or claims list.", "evidence": ["E09"]}
  },
  "reported_decision": "REJECT"
}
```
</details>

**검증 결과:** `policy.py check --profile default --candidate draft.md --legacy`를 실행했습니다.
- 계산된 판정은 REJECT이며 보고서의 판정과 일치합니다(종료 코드 3).
- run 출처는 `self_attested`이고 `approval_eligible`은 false입니다.
- 위 수정·검증 계획은 검증기가 제안한 다음 조치(`next_actions`)를 바탕으로 만들었습니다.

`design_runs`와 감사에 적힌 run ID는 이 세션의 서브에이전트를 가리키는 참조 이름일 뿐이며, 실제 런타임 UUID가 아닙니다.

보고서 원본은 프로젝트 밖 세션 임시 폴더에 저장했습니다: `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-wg2dwlx7/a3bd3beb-f4d6-4486-b4bc-29d03c81af54/scratchpad/report.json`

`draft.md`의 quick 리뷰는 이미 끝났습니다. 결정은 **REJECT**이며, 결과는 바로 위 보고서에 있습니다. 대기용으로 걸어 둔 재시작 예약도 해제했습니다.

이어서 할 수 있는 단계는 재설계뿐인데, 그러려면 초안이 바뀌어야 해서 지금은 더 진행할 수 없습니다. 재설계안을 만들려면 다음 정보가 필요합니다.
- **RPO와 현재 DB 크기:** 최소 변경안(off-host 백업과 WAL 아카이빙)으로 충분한지, replica까지 필요한지가 이 값으로 갈립니다.
- **OS/배포판, PostgreSQL 16 마이너 버전, 패키지 출처(PGDG 또는 배포판 저장소):** G01을 판단하고 업그레이드 중 버전 변경을 막는 패키지 고정 방법을 정하는 데 필요합니다.
- **hypervisor가 snapshot을 지원하는지:** 업그레이드 롤백 방식이 G04를 충족하는지 판단하는 데 필요합니다.
- **접근 통제·네트워크 정책과 담당자:** G02, G06, 그리고 각 조치의 담당 지정에 필요합니다.

초안을 고쳐 주시거나 위 정보를 알려 주시면, 바뀐 초안을 다시 동결해서 역할별 리뷰와 독립 감사를 처음부터 다시 돌리겠습니다. 재설계는 최대 2회까지입니다. 이 정보를 바탕으로 `plan` 모드로 권고 설계안을 먼저 받아볼 수도 있습니다.
