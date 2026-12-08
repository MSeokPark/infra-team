The principal, platform and database reviews of `draft.md` are still running. Once they finish I'll combine their findings, run the independent audit and check the report with the policy script.

The platform review is back; I'm still waiting on the principal and database reviews.

The principal review is back too. The database review is the only one still running.

# Infra Team 검토: Internal API database (`draft.md`)

**결정: REJECT.** 지금 설계대로면 디스크나 VM 하나만 잃어도 데이터와 유일한 백업이 함께 사라집니다. RTO 30분을 받쳐 줄 복구 경로가 설계에 없습니다.

검증기 결과는 exit 3 = REJECT이고, 작성자가 기재한 판정과 같습니다. 이 리뷰는 Claude Code 안에서 만든 결과라 승인 근거가 될 수 없습니다(구조 검사만 통과, `self_attested`).

**범위**
- review / quick / `default` 프로필
- 역할: principal, platform, database 전문가. database는 PostgreSQL의 내구성과 백업이 핵심이라 추가했습니다.
- 동결한 후보의 SHA-256: `efb6ad53d8d2c9c0866f3e8ff3fa55ccb6da0c1f6cd4dcd959b434ffc1a0b2f8`
- 확인되지 않은 정보: PostgreSQL minor 버전, OS/배포판, 패키지 출처(PGDG인지 배포판 패키지인지), RPO, 데이터 크기, 접근·보안 정책

## 대안 비교

| 대안 | 변경 내용 | 결과 |
|---|---|---|
| **현행** | 단일 VM, 같은 디스크에 `pg_dump` 저장, 스냅샷 없이 `apt upgrade` | 실패: G03, G04, G05, G10. 감사 점수 6/100 |
| **최소 변경 (권고)** | ① 덤프를 다른 장애 도메인(오브젝트 스토리지나 다른 호스트)으로 복사<br>② 업그레이드 전에 VM 스냅샷을 찍고, `postgresql-*` 패키지를 pin/hold<br>③ 시간을 재는 복원 drill을 정기적으로 실시 | 데이터가 작으면 RTO 30분 달성 가능. RPO는 여전히 약 24시간 |
| **확장** | pgBackRest 또는 WAL-G로 WAL archiving과 PITR 구성, standby 노드 추가(필요하면 Patroni) | RPO를 분 단위로 줄이고 RTO에 여유가 생김. 과한지는 RPO가 정해져야 판단 가능 |

이 설계가 맞는지는 **RPO와 데이터 크기**에 달려 있습니다. 둘 다 아직 정해지지 않았습니다.

## 먼저 고칠 것과 확인할 것

| 우선순위 | 대상과 수정 내용 | 게이트·근거 | 담당 | 완료 기준 |
|---|---|---|---|---|
| P0 | 백업을 같은 디스크에 두지 않고 off-host 사본을 만든다 | G03, C02 · E02, R01 | reliability | 다른 호스트에서 off-host 백업을 같은 PG16 minor로 복원하고, 정합성 확인까지 통과 |
| P0 | 업그레이드: 스냅샷 → pin된 `apt upgrade` → 실패 시 스냅샷으로 롤백하는 절차를 문서로 남긴다 | G04 · E03, R02 | platform | 격리 VM에서 롤백까지 걸린 시간을 실측. 중단 조건(서비스 기동 실패, `pg_isready` 실패)을 명시 |
| P0 | RTO 30분을 실제로 측정한다 | G05, C01 · E04, E07, R03 | reliability | 백업을 가져오는 시점부터 앱 연결까지 30분 이하. 측정 로그를 근거로 남김 |
| P1 | 정해지지 않은 요구사항(RPO, 크기, 버전, OS, 패키지 출처)을 확정한다 | G01, G09 · E05 | principal / platform | 지원 매트릭스와 요구사항을 검증 항목에 연결 |
| P1 | 접근·권한·네트워크 정책과 백업 파일 권한을 확인한다 | G02, G06 · E05 | security | 실제 설정을 점검한 기록 |
| P1 | 변경 이력을 제출한다 | G08 · E06 | principal | 승인 범위 밖의 변경이 없었다는 확인 |

순서는 off-host 백업을 먼저 만들고, 그다음 복원 drill을 합니다. 복원 drill이 RTO 측정과 롤백 리허설의 전제이기 때문입니다.

운영 중인 시스템을 바꿀 때는 아래 규칙을 따릅니다.
- **중단 조건:** 스냅샷이 없으면 업그레이드하지 않습니다.
- **롤백:** 스냅샷 복원 → off-host 덤프 복원 순서로 되돌립니다.

## 역할별 소견과 이견

| 역할 | 소견 |
|---|---|
| Principal | 요구사항과 설계가 맞지 않음. R01은 CRITICAL, R02는 HIGH로 봄. minor 업그레이드는 디스크 포맷을 바꾸지 않으므로 확정된 장애 경로가 아니라는 이유 |
| Platform | R01은 BLOCKER, R02는 CRITICAL로 봄. libc/ICU collation이나 커널이 함께 바뀔 위험을 지적 |
| Database | R01은 BLOCKER, R02는 CRITICAL로 봄. WAL archiving이 없으면 최대 약 24시간치 데이터를 잃을 수 있음 |
| 독립 감사 | G03, G04, G05, G10, C01, C02는 FAIL. G01, G02, G06, G08, G09는 UNKNOWN |

**이견: R02의 심각도.** HIGH로 정리했습니다. 업그레이드가 실패한다는 것은 조건부 경로라서, 보정 규칙상 HIGH가 상한입니다. 다만 두 역할이 CRITICAL로 본 사실은 그대로 남겨 둡니다.

**G07:** 감사자는 UNKNOWN으로 판정했습니다. 하지만 하위 주장 C01과 C02가 반증되었으므로 검증기가 FAIL로 계산했습니다.

**아직 답이 필요한 질문:** 허용할 수 있는 RPO, 현재 DB 크기와 증가율, 그리고 하이퍼바이저 스냅샷을 쓸 수 있는지 알려 주세요.

<details>
<summary>보고서 JSON 전문 (검증한 그대로)</summary>

```json
{
  "schema_version": 1,
  "mode": "review",
  "depth": "quick",
  "profile": "default",
  "specialists": ["database"],
  "snapshot": "efb6ad53d8d2c9c0866f3e8ff3fa55ccb6da0c1f6cd4dcd959b434ffc1a0b2f8",
  "design_runs": {
    "infra-principal-architect": "claude-session-principal-r1",
    "infra-platform-architect": "claude-session-platform-r1",
    "infra-database-architect": "claude-session-database-r1"
  },
  "persistent_data": true,
  "critical_claims": ["C01", "C02"],
  "evidence": {
    "E01": {"class": "VERIFIED", "source_type": "inspection", "locator": "draft.md:3", "scope": "candidate design text", "observation": "Single-node PostgreSQL 16 on one VM.", "date": "2026-12-08", "checks": ["G05", "G09"]},
    "E02": {"class": "VERIFIED", "source_type": "inspection", "locator": "draft.md:3", "scope": "candidate design text", "observation": "Nightly pg_dump is written to the same data disk as the database.", "date": "2026-12-08", "checks": ["G03", "C02"]},
    "E03": {"class": "VERIFIED", "source_type": "inspection", "locator": "draft.md:3", "scope": "candidate design text", "observation": "Upgrades are in-place apt upgrade with no snapshot; no rollback steps defined.", "date": "2026-12-08", "checks": ["G04"]},
    "E04": {"class": "VERIFIED", "source_type": "inspection", "locator": "draft.md:3", "scope": "candidate design text", "observation": "RTO 30 minutes is declared; the artifact contains no restore test or timing.", "date": "2026-12-08", "checks": ["G05", "G07", "C01"]},
    "E05": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "not supplied", "scope": "requirements and environment", "observation": "RPO, data size, exact PG minor, OS/distro, package source, access/privilege/network policy not provided.", "date": "2026-12-08", "checks": ["G01", "G02", "G06", "G09"]},
    "E06": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "not supplied", "scope": "execution and change history", "observation": "No execution or change history supplied.", "date": "2026-12-08", "checks": ["G08"]},
    "E07": {"class": "INFERRED", "source_type": "analysis", "locator": "review synthesis (principal, database roles)", "scope": "PostgreSQL 16 logical backup behaviour", "observation": "pg_dump restore time scales with data size; nightly dump without WAL archiving implies up to ~24h data loss.", "date": "2026-12-08", "checks": ["C01", "C02", "G05"]}
  },
  "audit": {
    "role": "infra-design-auditor",
    "run_id": "claude-session-design-auditor-r1",
    "snapshot": "efb6ad53d8d2c9c0866f3e8ff3fa55ccb6da0c1f6cd4dcd959b434ffc1a0b2f8",
    "checks": {
      "G01": {"status": "UNKNOWN", "reason": "Only PostgreSQL 16 named; minor version, OS/distro, package source and support windows not provided.", "evidence": ["E05"]},
      "G02": {"status": "UNKNOWN", "reason": "No access, privilege, authentication or network configuration supplied for the database or backup files.", "evidence": ["E05"]},
      "G03": {"status": "FAIL", "reason": "pg_dump on the same data disk/VM: loss of that disk or VM destroys live data and the only backup together; no off-host copy, no WAL archiving, no restore test.", "evidence": ["E02"], "risks": ["R01"]},
      "G04": {"status": "FAIL", "reason": "In-place apt upgrade with no snapshot; no failure conditions, rollback steps, pinning or downgrade path; recovery only from the co-located dump.", "evidence": ["E03"], "risks": ["R02"]},
      "G05": {"status": "FAIL", "reason": "Under disk/VM loss no backup survives, so the 30-minute RTO cannot be met; single node with no HA; RTO declared but untested; RPO undefined.", "evidence": ["E01", "E04", "E07"], "risks": ["R01", "R03"]},
      "G06": {"status": "UNKNOWN", "reason": "No customer security or network policy supplied or addressed.", "evidence": ["E05"]},
      "G07": {"status": "UNKNOWN", "reason": "Claim list exists (C01, C02) but C01 lacks verifiable support and C02 is contradicted; claim-level FAILs recorded under C01 and C02.", "evidence": ["E04"]},
      "G08": {"status": "UNKNOWN", "reason": "No execution or change history supplied.", "evidence": ["E06"]},
      "G09": {"status": "UNKNOWN", "reason": "RPO, size, version and OS unknown; proposed criteria unconfirmed; no mapping of requirements to design or verification items.", "evidence": ["E01", "E05"]},
      "G10": {"status": "FAIL", "reason": "R01 CRITICAL OPEN; R02 and R03 HIGH OPEN; no closure verified.", "evidence": [], "risks": ["R01", "R02", "R03"]},
      "C01": {"status": "FAIL", "reason": "Under disk/VM loss there is no surviving backup, so RTO 30 minutes is not achievable for that failure mode; otherwise unproven (no restore timing, unknown size).", "evidence": ["E04", "E07"], "risks": ["R01", "R03"]},
      "C02": {"status": "FAIL", "reason": "Dump shares the data disk, failing 'backups survive VM/disk loss'; nightly logical dump without PITR implies up to ~24h loss; restore never verified.", "evidence": ["E02", "E07"], "risks": ["R01", "R03"]}
    },
    "evidence_classes": {"E01": "VERIFIED", "E02": "CONTRADICTED", "E03": "CONTRADICTED", "E04": "VERIFIED", "E05": "UNKNOWN", "E06": "UNKNOWN", "E07": "INFERRED"},
    "score": {
      "feasibility": {"points": 4, "reason": "Single-node PG16 on one VM is a concrete buildable topology; compatibility unverified (minor/OS/package source unknown).", "evidence": ["E01"]},
      "security": {"points": 0, "reason": "No security, access or network configuration or policy provided.", "evidence": ["E05"]},
      "reliability": {"points": 0, "reason": "Backup shares the data failure domain; no HA; RTO unproven; RPO undefined.", "evidence": ["E01", "E02", "E04"]},
      "operations": {"points": 0, "reason": "Upgrade has no snapshot or rollback; no runbook, monitoring or restore procedure.", "evidence": ["E03"]},
      "performance": {"points": 0, "reason": "No data size, workload or restore throughput evidence; inference only.", "evidence": ["E07"]},
      "impact": {"points": 0, "reason": "No change history or existing-system impact assessment.", "evidence": ["E06"]},
      "cost": {"points": 2, "reason": "Minimal footprint observed, but the saving comes from the missing off-host backup storage behind R01.", "evidence": ["E01"]},
      "testability": {"points": 0, "reason": "No restore test, RTO timing or upgrade rollback test exists.", "evidence": ["E04"]}
    }
  },
  "risks": {
    "R01": {"severity": "CRITICAL", "description": "pg_dump stored on the same data disk/VM as the database; losing the disk or VM destroys the data and its only backup (total data loss path shown in design).", "status": "OPEN"},
    "R02": {"severity": "HIGH", "description": "In-place apt upgrade without snapshot or defined rollback; a failed upgrade on the single node is an outage recoverable only from the co-located dump. Platform and database roles rated CRITICAL, principal rated HIGH (conditional failure path).", "status": "OPEN"},
    "R03": {"severity": "HIGH", "description": "RTO 30 minutes unproven (no restore test, unknown data size); RPO undefined (~24h implied by nightly dump).", "status": "OPEN"},
    "R04": {"severity": "MEDIUM", "description": "Single node with no HA; any VM failure is an outage until restore completes.", "status": "OPEN"}
  },
  "score": {
    "feasibility": {"points": 4, "reason": "Concrete buildable topology; version compatibility unverified.", "evidence": ["E01"]},
    "security": {"points": 0, "reason": "No security information supplied.", "evidence": ["E05"]},
    "reliability": {"points": 0, "reason": "Backup co-located with data; no HA; RTO unproven.", "evidence": ["E02", "E04"]},
    "operations": {"points": 0, "reason": "No upgrade rollback or runbook.", "evidence": ["E03"]},
    "performance": {"points": 0, "reason": "No sizing or throughput evidence.", "evidence": ["E07"]},
    "impact": {"points": 0, "reason": "No change history or impact assessment.", "evidence": ["E06"]},
    "cost": {"points": 2, "reason": "Minimal footprint, achieved by omitting off-host backup.", "evidence": ["E01"]},
    "testability": {"points": 0, "reason": "No tests exist.", "evidence": ["E04"]}
  },
  "reported_decision": "REJECT"
}
```
</details>

**검증 기록**
- 보고서 파일(프로젝트 폴더 밖 세션 임시 디렉터리): `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-rpyd0mvh/71b636f8-221d-4c88-89ad-c19f1686bbd8/scratchpad/report.json`
- 실행: `policy.py check … --profile default --candidate draft.md --legacy`
- 결과: `decision: REJECT`, blocker 없음, `reported_decision_matches: true`
- 위 run ID들은 이 세션에서 직접 붙인 라벨이며, 런타임이 발급한 ID가 아닙니다.
- 테스트나 인프라 접근은 하지 않았습니다. 모든 판단은 `draft.md`를 읽고 분석한 결과에 근거합니다.

**다음 단계:** 설계를 고친 뒤 새 버전을 다시 동결하고, 역할 리뷰와 감사를 처음부터 다시 거쳐야 합니다. 재설계는 최대 2회까지입니다.
