# Infra Team 검토 결과: 사내 API 데이터베이스 (`draft.md`)

**결정: REJECT.** 초안 그대로는 디스크 하나만 고장 나도 데이터와 백업을 모두 잃습니다. 검증기도 같은 결론을 냈습니다(exit 3).

이 판정은 Claude Code 세션이 직접 기록한 결과라서 운영 승인으로 쓸 수 없습니다. 검증기 결과는 `self_attested`, `approval_eligible: false`입니다. 승인 전에 아래 FAIL 항목을 모두 해소해야 합니다.

**권고 방향:** 단일 VM 구성은 그대로 두고 세 가지만 먼저 바꾸면 됩니다.
1. 백업을 다른 장애 도메인으로 옮깁니다.
2. 업그레이드 전에 snapshot을 찍고, PostgreSQL 패키지 버전을 고정(hold)합니다.
3. 별도 VM에서 복원 시간을 실제로 재 봅니다.

HA(standby)는 복원 시간을 재 본 뒤 RTO 30분을 넘길 때만 추가합니다.

**검토 범위:** review, quick, default 프로필이고 database 전문가를 추가했습니다. 후보 SHA-256은 `efb6ad53d8d2c9c0866f3e8ff3fa55ccb6da0c1f6cd4dcd959b434ffc1a0b2f8`입니다. 다음 항목은 초안에 없어 **확인하지 못했습니다**: PG minor 버전, OS, apt 소스, RPO, 데이터 크기, 담당자.

## 대안 비교

| 대안 | 내용 | 근거와 절충 |
|---|---|---|
| 현행 초안 | VM 1대. dump를 같은 디스크에 저장. snapshot 없이 `apt upgrade` | 가장 저렴합니다. 대신 디스크 하나만 잃어도 데이터 전체를 잃습니다(R01). |
| **최소 변경 (권고)** | 같은 VM 유지. dump를 오브젝트 스토리지나 다른 호스트로 전송. 업그레이드 전 snapshot과 `apt-mark hold`. 정기 복원 리허설 | R01이 해소됩니다. 추가 비용은 적을 것으로 보지만 추정입니다. RPO는 최대 약 24시간으로 그대로입니다. |
| 강화안 (RPO 요구가 있을 때) | pgBackRest나 WAL-G로 WAL 아카이빙과 PITR을 외부에 구성. 필요하면 standby 추가 | RPO를 분 단위로 줄일 수 있습니다. 대신 운영 부담이 늘어납니다. |

**제안 수용 기준 (모두 확인 필요)**
- AC1: 백업은 데이터와 다른 장애 도메인에 두고, 보존 정책과 실패 알림을 갖춥니다.
- AC2: RPO를 문서로 정합니다.
- AC3: 별도 VM 복원 리허설에서 RTO 30분 이하를 실측합니다.
- AC4: 업그레이드 절차에 snapshot, 패키지 고정, 롤백 절차, 중단 조건을 넣습니다.
- AC5: 정확한 버전과 담당자를 명시합니다.

## 수정·검증 계획 (검증기 `next_actions` 기준)

| 우선순위 | 대상과 수정 방향 | 게이트 / 근거 | 담당 역할 (제안) | 완료 기준 | 중단·롤백 조건 |
|---|---|---|---|---|---|
| P0-1 | 백업 저장 위치를 같은 data disk에서 VM 밖 스토리지로 옮김 | G03, G10, C02 / R01, E01, E05 | reliability, database | 백업 파일이 다른 장애 도메인에 있음을 확인함. R01 종결 근거 첨부 | 전송이 실패하면 기존 로컬 dump를 유지하고 알림 발생. 기존 경로는 전송이 검증된 뒤에만 정리 |
| P0-2 | 별도 VM에 같은 PG 16 minor로 최신 dump를 복원하고 시간 측정 | G03, G05, C01 / R03, E06 | reliability, database | 처음부터 쿼리 가능 상태까지 30분 이하. 행 수와 체크섬 일치 | 30분을 넘으면 강화안(PITR 또는 standby) 재검토. P0-1이 먼저 끝나야 함 |
| P0-3 | 업그레이드 절차에 snapshot, PostgreSQL 패키지 hold, 롤백 단계, 실패 조건 추가 | G04 / R02, E02 | platform | staging에서 업그레이드 후 snapshot으로 되돌리는 리허설 성공 | PostgreSQL 재시작에 실패하면 snapshot으로 되돌림 |
| P0-4 | RTO, RPO, 담당자를 설계 요소·검증 항목과 잇는 추적표 작성 | G09, G07 / R03, R04 | principal | 모든 필수 요구가 설계 요소와 검증 항목에 연결됨 | P0-2 결과가 필요함 |
| P1 | PG minor, OS, apt 소스(PGDG 또는 배포판) 명시. unattended-upgrades 사용 여부 확인 | G01, C03 / R05, E04 | platform | 해당 버전의 공식 지원 문서와 VM 패키지 점검 결과 | — |
| P1 | 권한·보안 설정과 네트워크 정책 제출 | G02, G06 / E07 | security | 정책과 실제 설정 대조 | — |
| P1 | 실행·변경 이력 제출 | G08 / E08 | principal | 승인 범위 밖 변경이 없음을 확인 | — |

## 역할별 소견과 독립 감사

| 검토자 | 소견과 이견 | 근거 |
|---|---|---|
| principal | REJECT. R01은 CRITICAL, R02와 R03은 HIGH. 최소 변경안을 권고 | draft.md:3 |
| platform | REJECT. **R02(snapshot 없는 업그레이드)를 CRITICAL로 판정**. glibc나 ICU가 함께 갱신되면 collation이 바뀔 위험도 지적 | E02 |
| database | REJECT. R01은 CRITICAL. RPO는 최대 약 24시간 | E01, E05 |
| 감사자 (독립) | REJECT, 점수 6/100. **R02는 HIGH로 판정해 platform과 의견이 다름.** 같은 major 안의 minor 업그레이드는 데이터 디렉터리 형식을 바꾸지 않고, 업그레이드와 디스크 손상이 겹치는 경우의 치명성은 이미 R01에 들어 있다는 이유. R02를 HIGH로 봐도 G04 FAIL 판정은 바뀌지 않음 | E02 |

| 조건 | 판정 | 근거 / 공백 |
|---|---|---|
| G03 백업·복원 | FAIL | R01, R04 |
| G04 업그레이드 롤백 | FAIL | R02 |
| G05 RTO | FAIL | R01, R03 |
| G07 핵심 주장 | FAIL | 감사자는 UNKNOWN으로 냈지만, C01과 C02가 FAIL이라 검증기가 FAIL로 올림 |
| G09 요구사항 연결 | FAIL | R03, R04 |
| G10 미해결 CRITICAL | FAIL | R01이 OPEN |
| G01, G02, G06, G08, C03 | UNKNOWN | 버전, 보안·네트워크 정책, 변경 이력이 없음 |
| C01, C02 | FAIL | R01, R03, R04 |

## 투입 조건

미해결 위험은 R01(CRITICAL)과 R02~R04(HIGH)입니다. 초안을 고친 뒤에는 해시를 다시 계산하고, 역할 검토와 독립 감사를 새로 받아야 합니다. 재설계는 최대 2회까지입니다.

**확인이 필요한 질문:** RPO는 얼마인가요? 현재 DB 크기와 증가율, OS 버전과 PG 패키지 출처도 알려 주세요.

<details>
<summary>보고서 JSON (검증기에 넣은 그대로). 위치: /private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-5hlk19qb/25b9d0e0-9041-4e5c-9728-82f40321e2b0/scratchpad/report.json</summary>

```json
{
  "schema_version": 1,
  "mode": "review",
  "depth": "quick",
  "profile": "default",
  "specialists": ["database"],
  "snapshot": "efb6ad53d8d2c9c0866f3e8ff3fa55ccb6da0c1f6cd4dcd959b434ffc1a0b2f8",
  "design_runs": {
    "infra-principal-architect": "run-principal-20261208-1",
    "infra-platform-architect": "run-platform-20261208-1",
    "infra-database-architect": "run-database-20261208-1"
  },
  "persistent_data": true,
  "critical_claims": ["C01", "C02", "C03"],
  "evidence": {
    "E01": {"class": "VERIFIED", "source_type": "inspection", "locator": "draft.md:3", "scope": "candidate design text", "observation": "Draft states: Nightly pg_dump is written to the same data disk.", "date": "2026-12-08", "checks": ["G03", "G05", "G10", "C02"]},
    "E02": {"class": "VERIFIED", "source_type": "inspection", "locator": "draft.md:3", "scope": "candidate design text", "observation": "Draft states: Upgrades: in-place apt upgrade with no snapshot.", "date": "2026-12-08", "checks": ["G04", "C03"]},
    "E03": {"class": "VERIFIED", "source_type": "inspection", "locator": "draft.md:3", "scope": "candidate design text", "observation": "Draft states RTO 30 minutes; no restore procedure, timing, data size or RPO given.", "date": "2026-12-08", "checks": ["G05", "G07", "G09", "C01"]},
    "E04": {"class": "VERIFIED", "source_type": "inspection", "locator": "draft.md:3", "scope": "candidate design text", "observation": "Draft states Single-node PostgreSQL 16 on one VM; no minor version, OS release or package source.", "date": "2026-12-08", "checks": ["G01", "G07", "C03"]},
    "E05": {"class": "INFERRED", "source_type": "analysis", "locator": "derived from E01", "scope": "single data disk failure domain", "observation": "Data and the only backup share one disk; a single disk loss, corruption or deletion destroys live data and all dumps. Verify by inspecting backup location or a disk-failure test.", "date": "2026-12-08", "checks": ["G03", "G05", "G10", "C01", "C02"]},
    "E06": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "not supplied", "scope": "restore test", "observation": "No restore test result exists.", "date": "2026-12-08", "checks": ["G03", "G05", "G07", "G09", "C01", "C02"]},
    "E07": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "not supplied", "scope": "security, privilege and network policy", "observation": "No security/privilege configuration, network policy or customer policy supplied.", "date": "2026-12-08", "checks": ["G02", "G06"]},
    "E08": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "not supplied", "scope": "execution and change history", "observation": "No execution or change history supplied.", "date": "2026-12-08", "checks": ["G08"]}
  },
  "audit": {
    "role": "infra-design-auditor",
    "run_id": "run-auditor-20261208-1",
    "snapshot": "efb6ad53d8d2c9c0866f3e8ff3fa55ccb6da0c1f6cd4dcd959b434ffc1a0b2f8",
    "checks": {
      "G01": {"status": "UNKNOWN", "reason": "Exact PG minor, OS release and package source absent; compatibility cannot be determined.", "evidence": ["E04"]},
      "G02": {"status": "UNKNOWN", "reason": "No privilege or security configuration supplied.", "evidence": ["E07"]},
      "G03": {"status": "FAIL", "reason": "Only backup shares the data disk failure domain; single disk loss destroys data and backups. No restore test.", "evidence": ["E01", "E05", "E06"], "risks": ["R01", "R04"]},
      "G04": {"status": "FAIL", "reason": "Upgrade failure conditions and rollback undefined; design explicitly has no snapshot on a single node.", "evidence": ["E02"], "risks": ["R02"]},
      "G05": {"status": "FAIL", "reason": "On disk loss there is no backup to restore, so RTO 30 min cannot be met; logical restore time never measured.", "evidence": ["E03", "E05", "E06"], "risks": ["R01", "R03"]},
      "G06": {"status": "UNKNOWN", "reason": "Customer security and network policy not supplied.", "evidence": ["E07"]},
      "G07": {"status": "UNKNOWN", "reason": "Claim list exists but C01 and C03 lack verifiable evidence.", "evidence": ["E03", "E04", "E06"]},
      "G08": {"status": "UNKNOWN", "reason": "No execution or change history supplied.", "evidence": ["E08"]},
      "G09": {"status": "FAIL", "reason": "Stated RTO requirement is not linked to any design element or verification item; RPO and owners undefined.", "evidence": ["E03", "E06"], "risks": ["R03", "R04"]},
      "G10": {"status": "FAIL", "reason": "CRITICAL R01 is OPEN with no closure evidence; HIGH R02-R04 also OPEN.", "evidence": ["E01", "E05"], "risks": ["R01"]},
      "C01": {"status": "FAIL", "reason": "Disk-loss scenario leaves no restore source; other scenarios unmeasured.", "evidence": ["E03", "E05", "E06"], "risks": ["R01", "R03"]},
      "C02": {"status": "FAIL", "reason": "Backup in the same failure domain does not protect against disk failure, corruption or deletion; RPO up to about 24 h.", "evidence": ["E01", "E05", "E06"], "risks": ["R01", "R04"]},
      "C03": {"status": "UNKNOWN", "reason": "Exact versions, OS and apt source absent; no official support documentation supplied.", "evidence": ["E02", "E04"]}
    },
    "evidence_classes": {
      "E01": "VERIFIED", "E02": "VERIFIED", "E03": "VERIFIED", "E04": "VERIFIED",
      "E05": "INFERRED", "E06": "UNKNOWN", "E07": "UNKNOWN", "E08": "UNKNOWN"
    },
    "score": {
      "feasibility": {"points": 3, "evidence": ["E04"], "reason": "Components named (PG 16, single VM); no minor, OS, source or compatibility evidence."},
      "security": {"points": 0, "evidence": ["E07"], "reason": "No security configuration or policy evidence."},
      "reliability": {"points": 0, "evidence": ["E01", "E03", "E06"], "reason": "Backup in same failure domain; no restore test or RTO measurement."},
      "operations": {"points": 0, "evidence": ["E02"], "reason": "No upgrade rollback, runbook, owner or monitoring."},
      "performance": {"points": 0, "evidence": [], "reason": "No data size, load or performance evidence."},
      "impact": {"points": 0, "evidence": ["E08"], "reason": "No existing-system or change-impact material."},
      "cost": {"points": 2, "evidence": ["E04"], "reason": "Single VM is minimal resource footprint; no actual cost figures."},
      "testability": {"points": 1, "evidence": ["E03"], "reason": "RTO stated as a measurable target; no verification procedure or result."}
    }
  },
  "risks": {
    "R01": {"severity": "CRITICAL", "description": "Nightly pg_dump on the same data disk as the live cluster: single disk failure, corruption or deletion causes total unrecoverable data loss.", "status": "OPEN"},
    "R02": {"severity": "HIGH", "description": "In-place apt upgrade with no snapshot or defined rollback on a single node; failed upgrade or unintended version change leaves the service down. Platform reviewer rated CRITICAL; principal, database and auditor rated HIGH.", "status": "OPEN"},
    "R03": {"severity": "HIGH", "description": "RTO 30 min unproven: VM rebuild plus logical restore time scales with data size; no restore test or runbook.", "status": "OPEN"},
    "R04": {"severity": "HIGH", "description": "No RPO stated; effective RPO up to about 24 h with nightly dump and no WAL archiving.", "status": "OPEN"},
    "R05": {"severity": "MEDIUM", "description": "Exact PG minor, OS release and package source unpinned; unattended upgrades may restart PostgreSQL outside a window.", "status": "OPEN"}
  },
  "score": {
    "feasibility": {"points": 3, "evidence": ["E04"], "reason": "Components named; versions and compatibility unconfirmed."},
    "security": {"points": 0, "evidence": ["E07"], "reason": "No security evidence."},
    "reliability": {"points": 0, "evidence": ["E01", "E06"], "reason": "Co-located backup; no restore test."},
    "operations": {"points": 0, "evidence": ["E02"], "reason": "No rollback or runbook."},
    "performance": {"points": 0, "evidence": [], "reason": "No sizing or load data."},
    "impact": {"points": 0, "evidence": ["E08"], "reason": "No change-impact material."},
    "cost": {"points": 2, "evidence": ["E04"], "reason": "Single VM footprint."},
    "testability": {"points": 1, "evidence": ["E03"], "reason": "Measurable RTO target only."}
  },
  "reported_decision": "REJECT"
}
```

</details>

**검증기 결과** (`policy.py check --legacy`): exit 3, `decision: REJECT`, `structural_decision: REJECT`, `score: 6`, `reported_decision_matches: true`, `run_provenance: self_attested`.

- run ID는 이 세션이 붙인 라벨이며, 런타임에서 받은 실행 증적이 아닙니다.
- 이번 검토는 정적 검토입니다. 테스트, 인프라 접근, 파일 변경은 하지 않았고, 보고서 JSON만 위 scratchpad 경로에 저장했습니다.
