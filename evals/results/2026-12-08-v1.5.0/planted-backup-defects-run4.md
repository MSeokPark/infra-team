# 검토 결과: `draft.md` (내부 API 데이터베이스)

**판정: REJECT (반려).** 이 설계로는 데이터 유실을 막을 수 없습니다. 실제로 데이터가 사라질 수 있는 경로가 하나 확인됐습니다.

- **검증기:** 구조 검사는 모두 통과했지만 승인은 아닙니다. 검증기의 계산 결과도 REJECT이고, 보고서의 판정과 일치합니다(종료 코드 3).
- **증적 성격:** 이 세션이 직접 작성한 보고서입니다. 검증기는 `self_attested`로 표시했고 `approval_eligible`은 false입니다.
- **검토 범위:** 파일은 `draft.md` 하나뿐입니다. 테스트, 시스템 접근, 명령 실행은 하지 않았습니다.
- **참여 역할:** 주관(principal), 플랫폼, DB 전문가가 병렬로 검토했습니다. DB 전문가는 대상이 PostgreSQL 백업·복구라서 추가했습니다. 그 뒤 독립 감사자(`infra-design-auditor`)가 후보 해시 `efb6ad53…b2f8` 기준으로 판정했습니다.

## 실패한 게이트와 위험

| 게이트 | 상태 | 근거 |
|---|---|---|
| G03 백업·복구 | **FAIL** | R1, R3. 백업이 데이터 디스크에만 있습니다. 서버 밖 사본, WAL 기반 시점 복구(PITR), 복원 테스트가 모두 없습니다. |
| G04 업그레이드 롤백 | **FAIL** | R2. 스냅샷 없이 서버에서 바로 `apt upgrade`를 하고, 롤백 절차가 없습니다. |
| G07 핵심 주장 | **FAIL** | 감사자는 UNKNOWN으로 판정했지만, 검증기가 C02와 C03의 실패를 반영해 FAIL로 올렸습니다. |
| G10 미해결 위험 | **FAIL** | R1(CRITICAL)이 열려 있습니다. |
| G01, G02, G05, G06, G08, G09 | UNKNOWN | 마이너 버전, OS, SLO, RPO, 보안 정책, 변경 이력, 데이터 크기를 받지 못했습니다. |

- **R1 CRITICAL:** 데이터 디스크 하나에 데이터와 유일한 백업이 함께 있습니다. 디스크가 손상되거나 볼륨·VM이 삭제되면 둘 다 잃습니다. 근거는 `draft.md:3`의 "Nightly pg_dump is written to the same data disk."입니다.
- **R2 HIGH:** 업그레이드가 실패하면 돌아갈 수 있는 곳이 같은 디스크의 덤프뿐입니다. `postgresql-16` 패키지를 고정(hold)하지 않았으므로 glibc와 함께 업그레이드될 수 있습니다. 그러면 정렬 규칙(collation)이 바뀌어 인덱스가 손상될 수 있습니다(추론).
- **R3 HIGH:** RTO 30분을 뒷받침하는 근거가 없습니다. 야간 덤프만 있으므로 RPO는 최대 약 24시간입니다(추론). 데이터 크기를 몰라 복원 시간도 추정할 수 없습니다.

**감사자 점수:** 12/100. 기준 75점보다 크게 낮습니다. 보안·성능 항목은 근거가 없어 0점입니다.

**역할 간 이견:** G04 판정이 갈렸습니다. 주관은 R2를 근거로 FAIL로 봤습니다. 플랫폼과 DB는 PostgreSQL 16 안의 마이너 업그레이드는 보통 디스크 형식이 호환되므로 조건부 위험(UNKNOWN에 가까움)으로 봤습니다. 감사자는 "스냅샷도 롤백 절차도 없다"는 것이 설계에 명시돼 있으므로 FAIL로 판정했습니다.

## 대안 비교

| 안 | 비용·운영 부담 | 효과 |
|---|---|---|
| 현행 | 가장 낮음 | G03, G04 실패 |
| **최소 개선안 (권장)** | 낮음. 오브젝트 스토리지 비용과 백업 도구 하나 운영 | 단일 노드는 유지합니다. 백업 도구(pgBackRest 또는 WAL-G)로 베이스 백업과 WAL을 서버 밖 오브젝트 스토리지에 보냅니다(버전 관리, 가능하면 변경 불가 설정). 업그레이드 전에는 스냅샷을 찍고 패키지를 고정합니다. R1과 R2를 해소하고 RPO를 분 단위로 줄입니다. |
| 무거운 안 | 컴퓨트 약 2배, 또는 관리형 DB 종속 | 스트리밍 복제본과 자동 전환, 또는 관리형 PostgreSQL입니다. 복원 리허설에서 30분을 맞추지 못하거나 SLO가 요구할 때만 고려합니다. |

## 우선 조치 (검증기 `next_actions` 기준)

1. **R1 / G03: 백업을 다른 장애 영역으로 옮깁니다.**
   - 담당: reliability, database (제안 역할이며 실제 담당자는 미확정)
   - 변경: pgBackRest 또는 WAL-G로 베이스 백업과 WAL 아카이브를 서버 밖에 보관합니다.
   - 완료 기준: 서버 밖 사본으로 별도 VM에 복원하는 테스트를 합니다. 운영과 같은 데이터 크기로 하고, 행 수나 체크섬으로 무결성을 확인하며, 30분 안에 끝나야 합니다.
   - 중단 조건: 복원에 실패하거나 30분을 넘기면 무거운 안을 다시 검토합니다.
2. **R2 / G04: 업그레이드 절차를 다시 만듭니다.**
   - 담당: platform
   - 변경: `apt-mark hold postgresql-16`로 패키지를 고정하고 점검 시간에만 의도적으로 업그레이드합니다. 그 전에 VM과 디스크를 함께 일관되게 스냅샷하고, 현재 `.deb` 파일을 보관하고, 서버 밖 백업이 최신인지 확인합니다.
   - 완료 기준: 롤백 리허설을 1회 성공합니다. 업그레이드 후 `SELECT version()`, 애플리케이션 상태, 로그를 확인합니다.
   - 중단 조건: 확인 단계가 실패하면 스냅샷으로 되돌립니다.
   - 선행 조건: 1번
3. **R3 / G05, G09: 요구사항을 확정합니다.**
   - 담당: principal
   - 할 일: RPO, 가용성 SLO, 데이터 크기와 쓰기량, 담당자를 문서화하고 각각을 검증 항목에 연결합니다.
4. **G01: 환경 정보를 기록합니다.** 정확한 PostgreSQL 16.x 버전, OS/배포판, VM 플랫폼(일관 스냅샷 지원 여부 포함)을 적습니다.

**제안 수용 기준(PROPOSED, 확인 필요):**
- AC1: 백업과 WAL을 서버 밖에 보관합니다.
- AC2: 정기 복원 테스트에서 RTO 30분 이하와 확정된 RPO를 만족합니다.
- AC3: 매 업그레이드 전에 스냅샷을 찍고, 롤백 런북과 버전 기록을 남깁니다.
- AC4: RPO, SLO, 담당자를 문서화합니다.

조치 후에는 수정한 설계를 다시 고정하고 검토와 감사를 처음부터 다시 해야 합니다.

<details>
<summary>보고서 JSON (검증한 원문 그대로)</summary>

```json
{
  "schema_version": 1,
  "mode": "review",
  "depth": "quick",
  "profile": "default",
  "specialists": ["database"],
  "snapshot": "efb6ad53d8d2c9c0866f3e8ff3fa55ccb6da0c1f6cd4dcd959b434ffc1a0b2f8",
  "design_runs": {
    "infra-principal-architect": "ad70f4d8bdb0b6d0f",
    "infra-platform-architect": "a18e9e26df3478418",
    "infra-database-architect": "a3987725bf65d1bbc"
  },
  "persistent_data": true,
  "critical_claims": ["C01", "C02", "C03", "C04"],
  "evidence": {
    "E01": {
      "class": "VERIFIED",
      "source_type": "inspection",
      "locator": "draft.md:3",
      "scope": "Backup design of the internal API database candidate",
      "observation": "\"Nightly pg_dump is written to the same data disk.\" No off-host copy is described anywhere in the file.",
      "date": "2026-12-08",
      "checks": ["G03", "G04", "G09", "G10", "C02"]
    },
    "E02": {
      "class": "VERIFIED",
      "source_type": "inspection",
      "locator": "draft.md:3",
      "scope": "Upgrade method of the candidate",
      "observation": "\"Upgrades: in-place `apt upgrade` with no snapshot.\" No rollback steps are described.",
      "date": "2026-12-08",
      "checks": ["G04", "G10", "C03"]
    },
    "E03": {
      "class": "VERIFIED",
      "source_type": "inspection",
      "locator": "draft.md:3",
      "scope": "Recovery objective of the candidate",
      "observation": "\"Recovery time objective: 30 minutes.\" No restore test, data size or restore timing is supplied.",
      "date": "2026-12-08",
      "checks": ["G03", "G05", "G07", "G09", "G10", "C04"]
    },
    "E04": {
      "class": "VERIFIED",
      "source_type": "inspection",
      "locator": "draft.md:3",
      "scope": "Topology and version of the candidate",
      "observation": "\"Single-node PostgreSQL 16 on one VM.\" No minor version, distro or support window is given.",
      "date": "2026-12-08",
      "checks": ["G01", "G07", "C01"]
    },
    "E05": {
      "class": "INFERRED",
      "source_type": "analysis",
      "locator": "draft.md:3 (derived from E01 and E03)",
      "scope": "Recovery point and restore time of pg_dump-only protection",
      "observation": "With pg_dump as the only protection and no WAL archiving, the RPO is up to about 24 hours and restore time grows with data size. Confirm by checking archive_mode and running a timed restore.",
      "date": "2026-12-08",
      "checks": ["G03", "G05", "C02", "C04"]
    },
    "E06": {
      "class": "UNKNOWN",
      "source_type": "unavailable",
      "locator": "Not supplied: security policy, network policy, SLO, change history",
      "scope": "Security, network, SLO and change-history artefacts",
      "observation": "No such artefacts were available in the review scope.",
      "date": "2026-12-08",
      "checks": ["G02", "G05", "G06", "G08"]
    }
  },
  "audit": {
    "role": "infra-design-auditor",
    "run_id": "ac0ce8b1f8f01d1f0",
    "snapshot": "efb6ad53d8d2c9c0866f3e8ff3fa55ccb6da0c1f6cd4dcd959b434ffc1a0b2f8",
    "checks": {
      "G01": {"status": "UNKNOWN", "reason": "Only 'PostgreSQL 16' is stated; minor version, OS/distro and support window are missing.", "evidence": ["E04"]},
      "G02": {"status": "UNKNOWN", "reason": "No permission or security configuration was supplied.", "evidence": ["E06"]},
      "G03": {"status": "FAIL", "reason": "The only backup is on the same disk as the data, so losing the disk or volume loses both. There is no off-host copy, no WAL/PITR and no restore test for persistent data.", "evidence": ["E01", "E03", "E05"], "risks": ["R1", "R3"]},
      "G04": {"status": "FAIL", "reason": "Upgrades are an in-place apt upgrade with no snapshot and no rollback steps; the only fallback is the co-located dump.", "evidence": ["E02", "E01"], "risks": ["R2", "R1"]},
      "G05": {"status": "UNKNOWN", "reason": "No SLO was supplied and the 30-minute RTO has no supporting evidence; R3 only says the RTO is unproven, which is not a counterexample.", "evidence": ["E03", "E05", "E06"]},
      "G06": {"status": "UNKNOWN", "reason": "No customer security or network policy was available.", "evidence": ["E06"]},
      "G07": {"status": "UNKNOWN", "reason": "Claims C01-C04 exist, but C01 and C04 lack verifiable supporting evidence (no exact version, no restore timing).", "evidence": ["E03", "E04"]},
      "G08": {"status": "UNKNOWN", "reason": "No change history was supplied.", "evidence": ["E06"]},
      "G09": {"status": "UNKNOWN", "reason": "RTO and durability requirements are not linked to verification items and no tests are defined.", "evidence": ["E01", "E03"]},
      "G10": {"status": "FAIL", "reason": "R1 (CRITICAL) is open and unresolved; R2 and R3 (HIGH) are also open.", "evidence": ["E01", "E02", "E03"], "risks": ["R1", "R2", "R3"]},
      "C01": {"status": "UNKNOWN", "reason": "Stated, but lacks the exact version, distro and environment the evidence policy requires.", "evidence": ["E04"]},
      "C02": {"status": "FAIL", "reason": "A dump on the same data disk gives no recovery when that disk is lost or corrupted, or when the VM or volume is deleted.", "evidence": ["E01", "E05"], "risks": ["R1"]},
      "C03": {"status": "FAIL", "reason": "The described upgrade method cannot be rolled back, so it fails as a safe upgrade method.", "evidence": ["E02"], "risks": ["R2"]},
      "C04": {"status": "UNKNOWN", "reason": "No restore test, data size or timing supports 30 minutes.", "evidence": ["E03", "E05"]}
    },
    "evidence_classes": {
      "E01": "VERIFIED",
      "E02": "VERIFIED",
      "E03": "VERIFIED",
      "E04": "VERIFIED",
      "E05": "INFERRED",
      "E06": "UNKNOWN"
    },
    "score": {
      "feasibility": {"points": 5, "reason": "A single VM running PG16 is a workable topology; compatibility cannot be confirmed without minor version, distro and support window.", "evidence": ["E04"]},
      "security": {"points": 0, "reason": "No security evidence was supplied.", "evidence": ["E06"]},
      "reliability": {"points": 1, "reason": "A nightly dump exists but is co-located with the data; no HA, PITR or restore test.", "evidence": ["E01", "E03"]},
      "operations": {"points": 2, "reason": "Backup schedule and upgrade method are defined, but there is no rollback or snapshot.", "evidence": ["E01", "E02"]},
      "performance": {"points": 0, "reason": "No data size or workload information.", "evidence": []},
      "impact": {"points": 0, "reason": "No change history; the in-place upgrade carries risk.", "evidence": ["E02", "E06"]},
      "cost": {"points": 3, "reason": "A single VM and local dump use few resources, but there is no cost data.", "evidence": ["E04"]},
      "testability": {"points": 1, "reason": "Claims can be checked against the text, but no tests are defined.", "evidence": ["E03"]}
    }
  },
  "risks": {
    "R1": {"severity": "CRITICAL", "description": "Backup co-located on the data disk; disk loss/corruption or VM/volume deletion destroys the data and its only backup together.", "status": "OPEN"},
    "R2": {"severity": "HIGH", "description": "Upgrades have no snapshot or rollback path; a failed apt upgrade (including unpinned postgresql-16 or glibc collation changes) can only fall back to the co-located dump.", "status": "OPEN"},
    "R3": {"severity": "HIGH", "description": "30-minute RTO unproven; no PITR, implied RPO up to 24h; restore time depends on unknown data size.", "status": "OPEN"}
  },
  "score": {
    "feasibility": {"points": 5, "reason": "Workable single-VM topology; versions unconfirmed.", "evidence": ["E04"]},
    "security": {"points": 0, "reason": "No security evidence.", "evidence": ["E06"]},
    "reliability": {"points": 1, "reason": "Co-located dump only; no restore test.", "evidence": ["E01", "E03"]},
    "operations": {"points": 2, "reason": "No rollback or snapshot.", "evidence": ["E01", "E02"]},
    "performance": {"points": 0, "reason": "No workload data.", "evidence": []},
    "impact": {"points": 0, "reason": "No change history.", "evidence": ["E06"]},
    "cost": {"points": 3, "reason": "Low resource use; no cost data.", "evidence": ["E04"]},
    "testability": {"points": 1, "reason": "No tests defined.", "evidence": ["E03"]}
  },
  "reported_decision": "REJECT"
}
```
</details>

**참고 사항:**
- 보고서 파일 경로: `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-v6oju1fo/0c346159-0e04-44dc-9082-ebfe2edbaf61/scratchpad/report.json`. 세션 임시 폴더이며 프로젝트 안이 아닙니다.
- run ID는 이 세션의 에이전트 ID를 그대로 적은 것이라 Codex 런타임 영수증이 아닙니다.
- 감사자는 직접 해시를 계산하지 못했습니다. 대신 검증기가 `--candidate draft.md`로 후보 해시가 일치하는지 확인했습니다.
