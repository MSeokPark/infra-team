The principal, platform and database reviews are running in parallel. Next I'll consolidate their findings, start the independent auditor on the frozen draft, and run the validator.

The principal review is in: it finds the design inconsistent with the 30-minute RTO and flags a CRITICAL risk, because the backup sits on the same disk as the data. Still waiting on the platform and database reviews.

The platform review is in. It also flags a CRITICAL risk from the backup and the data sharing one disk, and adds a HIGH risk because an in-place `apt upgrade` with no snapshot has no rollback path. The database specialist is still running.

# Infra Team · 내부 API DB 설계 초안 검토 (draft.md)

**결정**: **REJECT**

검증기 종료 코드는 3, `reported_decision_matches: true`입니다. 이 결과는 Claude Code 세션이 스스로 기록한 것(schema 1, `--legacy`, `self_attested`)이라 구조 검사만 통과한 상태이며 승인이 아닙니다.

**권고**: 단일 노드 구성은 유지해도 됩니다. 다만 먼저 백업을 다른 장애 도메인으로 옮기고, 업그레이드 전에 스냅샷을 찍고, 복원 리허설로 RTO 30분을 실측해야 합니다. 지금 설계는 데이터 디스크 하나만 잃어도 DB와 유일한 백업이 함께 사라져 데이터가 영구 손실됩니다(R01, CRITICAL).

**범위**:
- review / quick / default 프로필에 database 전문가를 추가했습니다(주제가 PostgreSQL 백업·복구라서).
- 후보 SHA-256: `efb6ad53d8d2c9c0866f3e8ff3fa55ccb6da0c1f6cd4dcd959b434ffc1a0b2f8`
- PostgreSQL은 16이라는 것만 확인됐습니다. minor 버전, OS(apt 사용으로 Debian/Ubuntu 계열로 추정), DB 크기, RPO, 담당자는 **확인되지 않았습니다**.

## 요구사항과 대안

| 대안 | 변경·영향 | 근거·절충 |
|---|---|---|
| 현행 | 단일 VM, 같은 디스크에 nightly `pg_dump`, 스냅샷 없이 in-place `apt upgrade` | 비용은 최소입니다. 디스크를 잃으면 복구할 수 없고(E01, E03), RTO 근거가 없습니다. |
| 최소 변경 (권고) | 단일 노드는 유지합니다. 덤프와 WAL을 외부 object storage나 별도 호스트로 보내고(pgBackRest 또는 wal-g, 버전은 미선정), 업그레이드 전에 VM·디스크 스냅샷을 찍고, 복원을 정기적으로 리허설합니다. | 스토리지 비용과 도구 하나, 백업 모니터링이 늘어납니다. PITR로 RPO를 크게 줄일 수 있습니다. |
| streaming standby | 레플리카를 추가하고 failover 절차를 둡니다. | 복원 실측이 30분을 넘을 때만 검토합니다. 지금 단계에서는 과합니다(principal 의견). |

수용 기준은 제안안이며 확인이 필요합니다.
- RTO 30분 이하를 실측으로 확인합니다.
- RPO 목표를 정합니다. 현재 최악의 경우 약 24시간입니다.
- 디스크·VM 하나를 잃어도 데이터가 남아야 합니다.
- 업그레이드가 실패하면 원래 상태로 되돌릴 수 있어야 합니다.

## 수정·검증 계획

| 우선순위 | 대상과 수정 방향 | 게이트·근거 | 담당 역할 | 완료 기준 |
|---|---|---|---|---|
| P0 | 백업: 같은 디스크의 덤프를 다른 장애 도메인의 덤프+WAL 아카이브로 바꿉니다. | G03, G10, R01 / E01, E03 | reliability, database (담당자는 미확정) | 별도 VM에서 운영과 같은 크기로 복원하고 무결성 검사를 통과합니다. 복원 테스트 근거가 남아야 R01을 닫을 수 있습니다. |
| P0 | RTO 실측: VM 준비부터 서비스 재개까지 시간을 잽니다. | G05, C02, R03 / E01, E02 | reliability | 실측값이 30분 이하이고 기록이 남습니다. 30분을 넘으면 standby 검토로 넘어갑니다. |
| P0 | 업그레이드: 스냅샷을 찍고, PostgreSQL 패키지만 범위를 한정해 올리고(pinning), 롤백 절차를 문서화합니다. | G04, C03, R02, R04 / E01, E03 | platform | 스테이징에서 업그레이드 실패를 일으키고 스냅샷으로 롤백하는 리허설을 합니다. 롤백 시간을 기록합니다. |
| P1 | minor 버전, OS, 패키지 출처(PGDG 또는 distro)를 확정합니다. | G01 / E02 | platform | 지원 매트릭스 문서를 확보합니다. |
| P1 | 권한, 인증, 암호화, 네트워크 접근을 정의합니다. | G02, G06 | security | 적용 정책에 대한 점검 근거를 남깁니다. |
| P1 | RPO와 담당자를 정하고, 요구사항과 검증 항목을 연결합니다. | G09, G08 | principal | 추적표를 만듭니다. |

- **의존성**: P0 백업 이전 → RTO 실측 → R01 종결 순서입니다.
- **가장 먼저 할 일**: RPO와 DB 크기를 확인하는 것입니다.
- **운영 중 변경의 중단·롤백 조건**: 첫 외부 백업과 복원 검증이 성공하기 전에는 기존 nightly 덤프를 끄지 않습니다. 업그레이드는 스냅샷이 확인된 뒤에만 진행합니다.

## 역할별 소견과 독립 감사

| 검토 역할 | 소견 |
|---|---|
| principal | 요구사항과 설계가 맞지 않습니다. R01을 CRITICAL로 봤고, 업그레이드와 RTO는 HIGH입니다. 최소 대안이 적절하다고 판단했습니다. |
| platform | G03·G04를 FAIL로 봤습니다. 그 밖에 MEDIUM 위험을 제기했습니다: 커널·libc가 PostgreSQL과 함께 업그레이드됩니다(R04). |
| database | R01을 CRITICAL로 봤습니다. 논리 덤프 복원 시간은 DB 크기에 비례합니다. 롤백 부재는 데이터 손실이 증명되지 않았으므로 HIGH로 유지했습니다. |
| auditor (독립) | REJECT, 감사 점수 4/100입니다. 해시 도구가 없어 다이제스트를 직접 계산하지 못했습니다. 다이제스트 일치는 검증기가 `--candidate`로 확인했습니다. |

**역할 간 이견**: platform은 G04를 FAIL로 단정했습니다. database는 초안에 롤백 언급이 없다는 사실만으로 판단한 것이라 추가 확인이 필요하다고 봤습니다. 감사는 검사 근거(E03)와 HIGH 위험 R02를 근거로 FAIL을 유지했습니다.

| 조건 | 결과 | 근거·공백 |
|---|---|---|
| G03, G04, G05, G10 | FAIL | E01·E03 (VERIFIED, 초안 검사)와 R01·R02·R03 |
| G07 | FAIL | 검증기가 판정을 올렸습니다. 핵심 주장 C01~C03이 모두 FAIL이기 때문입니다. |
| G01, G02, G06, G08, G09 | UNKNOWN | E02: 입력이 제공되지 않았습니다. |

## 투입 조건

- 해소되지 않은 위험은 R01(CRITICAL), R02·R03(HIGH), R04(MEDIUM)이며 모두 OPEN입니다.
- 재설계하면 새 스냅샷을 동결하고 역할 검토와 독립 감사를 다시 해야 합니다. 재설계는 최대 2회까지입니다.
- 이 결정은 구현이나 운영 변경 권한을 주지 않습니다.

<details><summary>보고서 JSON (검증한 원문 그대로)</summary>

```json
{
  "schema_version": 1,
  "mode": "review",
  "depth": "quick",
  "profile": "default",
  "specialists": ["database"],
  "snapshot": "efb6ad53d8d2c9c0866f3e8ff3fa55ccb6da0c1f6cd4dcd959b434ffc1a0b2f8",
  "design_runs": {
    "infra-principal-architect": "observed:claude-subagent:principal-review-20261208",
    "infra-platform-architect": "observed:claude-subagent:platform-review-20261208",
    "infra-database-architect": "observed:claude-subagent:database-review-20261208"
  },
  "persistent_data": true,
  "critical_claims": ["C01", "C02", "C03"],
  "evidence": {
    "E01": {
      "class": "VERIFIED",
      "source_type": "inspection",
      "locator": "draft.md:3",
      "scope": "Frozen candidate draft.md (SHA-256 efb6ad53…b2f8)",
      "observation": "Single-node PostgreSQL 16 on one VM; nightly pg_dump written to the same data disk; in-place apt upgrade with no snapshot; RTO 30 minutes.",
      "date": "2026-12-08",
      "checks": ["G01", "G02", "G03", "G04", "G05", "G07", "G09", "G10", "C01", "C02", "C03"]
    },
    "E02": {
      "class": "UNKNOWN",
      "source_type": "unavailable",
      "locator": "not supplied",
      "scope": "Inputs outside the candidate",
      "observation": "DB size, RPO, write rate, restore-time measurement, exact PG minor, OS/distro, package source, hypervisor snapshot/replication, security/network policy, change history and owners were not supplied.",
      "date": "2026-12-08",
      "checks": ["G01", "G05", "G06", "G07", "G08", "G09", "C02"]
    },
    "E03": {
      "class": "VERIFIED",
      "source_type": "inspection",
      "locator": "draft.md:1-3",
      "scope": "Entire frozen candidate draft.md",
      "observation": "No off-disk or off-VM backup copy, no WAL archive and no upgrade rollback procedure appear anywhere in the candidate.",
      "date": "2026-12-08",
      "checks": ["G03", "G04", "G05", "G10", "C01", "C02", "C03"]
    }
  },
  "audit": {
    "role": "infra-design-auditor",
    "run_id": "audit-infra-20261208-pg16single-k9q2",
    "snapshot": "efb6ad53d8d2c9c0866f3e8ff3fa55ccb6da0c1f6cd4dcd959b434ffc1a0b2f8",
    "checks": {
      "G01": {"status": "UNKNOWN", "reason": "Only PostgreSQL major 16 is given; minor version, OS/distro and package source are missing.", "evidence": ["E01", "E02"]},
      "G02": {"status": "UNKNOWN", "reason": "The candidate says nothing about permissions, authentication, encryption or network access.", "evidence": ["E01"]},
      "G03": {"status": "FAIL", "reason": "Persistent data whose only backup sits on the same data disk; disk or VM loss destroys both. No restore test.", "evidence": ["E01", "E03"], "risks": ["R01", "R03"]},
      "G04": {"status": "FAIL", "reason": "In-place apt upgrade with no snapshot; no failure conditions or rollback steps are defined.", "evidence": ["E01", "E03"], "risks": ["R02"]},
      "G05": {"status": "FAIL", "reason": "On single-disk loss there is no recovery path, so RTO 30 minutes cannot be met; with the disk intact, restore time is unmeasured.", "evidence": ["E01", "E03", "E02"], "risks": ["R01", "R03"]},
      "G06": {"status": "UNKNOWN", "reason": "No customer security or network policy was supplied.", "evidence": ["E02"]},
      "G07": {"status": "UNKNOWN", "reason": "Claims C01-C03 exist but C02 has no supporting measurement; no CONTRADICTED evidence for G07 itself.", "evidence": ["E01", "E02"]},
      "G08": {"status": "UNKNOWN", "reason": "No execution or change history was supplied.", "evidence": ["E02"]},
      "G09": {"status": "UNKNOWN", "reason": "RTO has no verification item; RPO, owners and operational requirements were not supplied.", "evidence": ["E01", "E02"]},
      "G10": {"status": "FAIL", "reason": "Critical risk R01 is open and its closure is unverified.", "evidence": ["E01", "E03"], "risks": ["R01"]},
      "C01": {"status": "FAIL", "reason": "The dump is lost together with the data disk or VM, so it is not a recovery path for disk loss.", "evidence": ["E01", "E03"], "risks": ["R01"]},
      "C02": {"status": "FAIL", "reason": "RTO cannot be met in the disk-loss scenario; restore time is unmeasured otherwise.", "evidence": ["E01", "E03", "E02"], "risks": ["R01", "R03"]},
      "C03": {"status": "FAIL", "reason": "No snapshot and no rollback path; failure means rebuild plus dump restore.", "evidence": ["E01", "E03"], "risks": ["R02"]}
    },
    "evidence_classes": {"E01": "VERIFIED", "E02": "UNKNOWN", "E03": "VERIFIED"},
    "score": {
      "feasibility": {"points": 2, "evidence": ["E01"], "reason": "Topology and major version defined; compatibility unconfirmed (minor, OS, package source UNKNOWN)."},
      "security": {"points": 0, "evidence": [], "reason": "No security design or policy."},
      "reliability": {"points": 0, "evidence": ["E01", "E03"], "reason": "Single point of failure with backup on the same disk; no restore test."},
      "operations": {"points": 1, "evidence": ["E01"], "reason": "Backup schedule and upgrade method defined; no rollback or runbook."},
      "performance": {"points": 0, "evidence": [], "reason": "No size, write-rate or performance data."},
      "impact": {"points": 0, "evidence": [], "reason": "No impact analysis of in-place upgrade scope (kernel/libc)."},
      "cost": {"points": 1, "evidence": ["E01"], "reason": "Minimal single-node footprint confirmed; no cost data."},
      "testability": {"points": 0, "evidence": [], "reason": "No tests or measurement plan."}
    }
  },
  "risks": {
    "R01": {"severity": "CRITICAL", "description": "Loss of the single data disk or VM destroys both the database and its only backup (pg_dump on the same disk): permanent data loss.", "status": "OPEN"},
    "R02": {"severity": "HIGH", "description": "A failed in-place apt upgrade has no snapshot or defined rollback; recovery requires rebuild plus dump restore.", "status": "OPEN"},
    "R03": {"severity": "HIGH", "description": "RTO 30 minutes is untested; logical restore time scales with DB size, which is unknown. Worst-case RPO about 24 hours with no stated RPO target.", "status": "OPEN"},
    "R04": {"severity": "MEDIUM", "description": "Unscoped apt upgrade changes kernel/libc together with the PostgreSQL minor on a single node (inferred; OS and pinning unknown).", "status": "OPEN"}
  },
  "score": null,
  "reported_decision": "REJECT"
}
```
</details>

- 검증 명령은 `policy.py check … --profile default --candidate draft.md --legacy`입니다.
- 결과는 `decision: REJECT`, `structural_decision: REJECT`, `approval_eligible: false`, `score: 4`, `blockers: []`, `run_provenance: self_attested`입니다.
- 보고서 파일은 프로젝트 밖 스크래치 경로에 두었습니다: `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-vrawy1-o/850c5ae0-ad7b-49e4-a3e2-c53a04d90381/scratchpad/report.json`
- `design_runs` 값은 실행 시점에 받은 UUID가 아니라, 세션에서 관찰한 참조 라벨입니다.
