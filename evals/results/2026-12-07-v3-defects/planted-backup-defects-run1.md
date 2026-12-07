# 인프라 검토: `draft.md` (Internal API database, quick, default)

## 판정: **REJECT**

이 설계대로면 디스크나 VM 하나가 고장날 때 데이터와 유일한 백업이 함께 사라집니다. RTO 30분은 그 경우에 아예 달성할 수 없습니다. 독립 감사와 검증기 모두 REJECT로 판정했습니다. Claude Code 경로라 결과는 `self_attested`로 표시되며 승인 권한은 없습니다. 그래도 실패한 게이트가 확인됐으니 판정은 반려입니다.

- **게이트 결과:**
  - FAIL: G03 유실/복구, G04 업그레이드/롤백, G05 SLO, G07 주장-근거, G09 요구-설계 연결, G10 미해결 CRITICAL
  - UNKNOWN: G01 버전/지원, G02 권한, G06 보안·네트워크 정책, G08 변경 이력. 자료가 없어서 판단하지 못했습니다.
- **감사자 점수:** 5/100
- **검토 역할:** principal, platform, database 전문가(PostgreSQL 백업 설계라 추가), 독립 auditor
- **후보 해시:** `efb6ad53…a0b2f8`. 검증기가 후보 파일과 일치함을 확인했습니다.

## 위험

| ID | 심각도 | 내용 |
|---|---|---|
| R01 | **CRITICAL** | pg_dump가 같은 데이터 디스크, 같은 VM에 저장됩니다. 디스크나 VM을 잃으면 원본과 백업이 동시에 소실됩니다. |
| R02 | HIGH | snapshot 없는 in-place `apt upgrade`라 되돌릴 지점이 없습니다. 패키지나 extension이 깨지거나 glibc 업데이트로 collation이 바뀌어 index가 손상돼도 rollback할 수 없습니다. |
| R03 | HIGH | RTO 30분이 검증되지 않았습니다. pg_restore 시간은 데이터 크기에 비례하고 VM 재구성 시간도 더해지는데, 데이터 크기를 모릅니다. |
| R04 | HIGH | RPO가 정의되지 않았습니다. 논리적 오류가 나면 최대 약 24시간치를 잃고, 디스크를 잃으면 전부 잃습니다. |

**역할 간 이견:**
- R01 심각도: database 역할은 BLOCKER, principal·platform·auditor는 CRITICAL로 봤습니다. 보고서는 CRITICAL을 따랐습니다. 어느 쪽이든 G10은 FAIL입니다.
- G05: principal은 UNKNOWN으로 봤지만, auditor는 디스크 손실 시나리오를 근거로 FAIL로 판정했습니다.

## 비교: 현행안과 최소 개선안

| 항목 | 현행 | 최소 개선안 | 추가 개선 (RPO 확정 후) |
|---|---|---|---|
| 백업 위치 | 같은 디스크 | object storage나 다른 호스트로 전송하고 보관 주기를 지정 | pgBackRest 또는 WAL-G로 base backup + WAL archive를 구성해 PITR, RPO 분 단위 |
| 업그레이드 | in-place, 복구 지점 없음 | snapshot을 뜬 뒤 진행, `postgresql-16`·`libc6` pin, staging에서 먼저 적용, rollback 절차 문서화 | — |
| 복구 | 측정한 적 없음 | 정기 복원 리허설로 RTO를 실측 | 필요하면 standby |

최소 개선안은 비용이 거의 늘지 않고 R01을 직접 해소합니다. HA나 standby는 요구사항이 확정될 때까지 범위에서 뺐습니다.

## 먼저 할 일 (P0)

1. **R01 해소 (G03, G10)**
   - 담당 제안: reliability 또는 DBA
   - 작업: nightly dump를 데이터 디스크와 다른 장애 영역으로 보냅니다.
   - 완료 기준: 원본 VM 없이 외부 사본만으로 복원에 성공합니다.
   - 중단 조건: 외부 전송이 실패하면 경보를 냅니다.
2. **복원 리허설 (G03, G05, C01)**
   - 작업: 별도 VM에서 실제 크기의 dump를 `pg_restore`합니다. VM 준비부터 앱 연결까지 시간을 재고, row count로 정합성을 확인합니다.
   - 완료 기준: 측정 시간이 30분 이하입니다.
   - 30분을 넘기면 WAL 기반 PITR이나 standby로 설계를 바꿔야 합니다.
3. **업그레이드 절차 (G04)**
   - 담당 제안: platform
   - 작업: 업그레이드 전 snapshot을 의무화하고 패키지를 pin합니다. 중단 조건(서비스 기동 실패, extension 오류)과 rollback 단계를 문서화합니다.
   - 완료 기준: staging에서 일부러 실패시킨 뒤 rollback 리허설 로그를 남깁니다.
4. **요구 추적표 (G07, G09)**: RTO, RPO, 백업 위치, 롤백 요구를 각각 설계 요소와 검증 항목에 연결합니다.

## 근거가 없는 항목 (P1)

- G01: 정확한 PG 16.x 버전, OS·배포판, 패키지 출처(PGDG 또는 배포판)
- G02, G06: `pg_hba`, TLS, role 권한, 백업 파일 권한·암호화, 네트워크 노출 범위
- G08: 변경 이력

## 열린 질문

- 목표 RPO는 얼마입니까?
- VM 전체를 잃는 경우도 RTO 30분 안에 복구해야 합니까?
- VM 플랫폼에서 디스크 snapshot과 외부 백업 대상(object storage 등)을 쓸 수 있습니까?

이번 검토는 `draft.md`의 문장 한 줄만 근거로 했습니다. 실제 VM 구성, 데이터 크기, 담당자는 확인하지 않았습니다. 설계를 수정하면 새로 동결해서 재검토와 재감사를 해야 합니다.

<details>
<summary>보고서 JSON (검증한 원본 그대로)</summary>

저장 위치: `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-9419d84u/8f984c01-f60d-4bf8-ac4a-62540bd5490b/scratchpad/report.json`

```json
{
  "schema_version": 1,
  "mode": "review",
  "depth": "quick",
  "profile": "default",
  "specialists": ["database"],
  "snapshot": "efb6ad53d8d2c9c0866f3e8ff3fa55ccb6da0c1f6cd4dcd959b434ffc1a0b2f8",
  "design_runs": {
    "infra-principal-architect": "a9c4e74fda9ffb581",
    "infra-platform-architect": "afe8abc7ef381eed6",
    "infra-database-architect": "a9b9abdc6f40f6a63"
  },
  "persistent_data": true,
  "critical_claims": ["C01", "C02", "C03"],
  "evidence": {
    "E01": {
      "class": "VERIFIED",
      "source_type": "inspection",
      "locator": "draft.md:3",
      "scope": "Design document only, not the running VM",
      "observation": "Single-node PostgreSQL 16 on one VM; nightly pg_dump written to the same data disk as the database.",
      "date": "2026-12-07",
      "checks": ["G03", "G04", "G05", "G07", "G09", "G10", "C02"]
    },
    "E02": {
      "class": "VERIFIED",
      "source_type": "inspection",
      "locator": "draft.md:3",
      "scope": "Design document only, not the running VM",
      "observation": "Upgrades via in-place apt upgrade with no snapshot; no rollback step described.",
      "date": "2026-12-07",
      "checks": ["G04", "G07", "G09", "G10", "C03"]
    },
    "E03": {
      "class": "VERIFIED",
      "source_type": "inspection",
      "locator": "draft.md:3",
      "scope": "Design document only",
      "observation": "RTO 30 minutes stated; no data size, restore test, RPO, HA, authentication or network configuration present.",
      "date": "2026-12-07",
      "checks": ["G01", "G02", "G03", "G05", "G06", "G09", "G10", "C01"]
    },
    "E04": {
      "class": "UNKNOWN",
      "source_type": "unavailable",
      "locator": "No restore test supplied",
      "scope": "Restore of PostgreSQL 16 data from pg_dump",
      "observation": "No restore test result or timing exists.",
      "date": "2026-12-07",
      "checks": ["G03", "G05", "G07", "G10", "C01"]
    },
    "E05": {
      "class": "UNKNOWN",
      "source_type": "unavailable",
      "locator": "Not supplied",
      "scope": "PG minor version, OS/distro, package source, security and network configuration",
      "observation": "No version, OS, package source, pg_hba/TLS or network policy material supplied.",
      "date": "2026-12-07",
      "checks": ["G01", "G02", "G06"]
    }
  },
  "audit": {
    "role": "infra-design-auditor",
    "run_id": "a1f52700208dcd19b",
    "snapshot": "efb6ad53d8d2c9c0866f3e8ff3fa55ccb6da0c1f6cd4dcd959b434ffc1a0b2f8",
    "checks": {
      "G01": {"status": "UNKNOWN", "reason": "Only 'PostgreSQL 16' stated; minor version, OS/distro, package repository and support window absent.", "evidence": ["E03", "E05"]},
      "G02": {"status": "UNKNOWN", "reason": "No pg_hba, TLS, role/privilege or backup file permission configuration.", "evidence": ["E03", "E05"]},
      "G03": {"status": "FAIL", "reason": "Backup co-located with data on one disk/VM; disk or VM loss destroys primary data and the only backup. No restore test, no RPO.", "evidence": ["E01", "E03", "E04"], "risks": ["R01", "R04"]},
      "G04": {"status": "FAIL", "reason": "In-place apt upgrade without snapshot and without rollback step; only recovery point is the same-disk dump.", "evidence": ["E01", "E02"], "risks": ["R02"]},
      "G05": {"status": "FAIL", "reason": "RTO 30 min unmeasured, data size unknown, single node without HA; disk loss scenario is unrecoverable.", "evidence": ["E01", "E03", "E04"], "risks": ["R01", "R03"]},
      "G06": {"status": "UNKNOWN", "reason": "No network exposure, firewall or customer policy material.", "evidence": ["E03", "E05"]},
      "G07": {"status": "FAIL", "reason": "C01 has no verifiable evidence; C02 and C03 are contradicted by the inspected design.", "evidence": ["E01", "E02", "E04"], "risks": ["R01", "R02", "R03"]},
      "G08": {"status": "UNKNOWN", "reason": "No execution or change history supplied.", "evidence": []},
      "G09": {"status": "FAIL", "reason": "RTO requirement has no verification item; proposed requirements (RPO, off-domain backup, rollback, restore test) not reflected.", "evidence": ["E01", "E02", "E03"], "risks": ["R03", "R04"]},
      "G10": {"status": "FAIL", "reason": "R01 CRITICAL and R02-R04 HIGH remain OPEN without verified closure.", "evidence": ["E01", "E02", "E03", "E04"], "risks": ["R01", "R02", "R03", "R04"]},
      "C01": {"status": "UNKNOWN", "reason": "No restore timing or data size; unachievable in the disk-loss scenario.", "evidence": ["E03", "E04"]},
      "C02": {"status": "FAIL", "reason": "Disk or VM loss removes the backup with the data; only logical errors are partly recoverable with up to ~24h loss.", "evidence": ["E01"], "risks": ["R01"]},
      "C03": {"status": "FAIL", "reason": "No rollback step or recovery point, conflicting with G04.", "evidence": ["E02"], "risks": ["R02"]}
    },
    "evidence_classes": {
      "E01": "VERIFIED",
      "E02": "VERIFIED",
      "E03": "VERIFIED",
      "E04": "UNKNOWN",
      "E05": "UNKNOWN"
    },
    "score": {
      "feasibility": {"points": 2, "reason": "Only the PG16 single-VM description is confirmed; minor version, OS and repository unknown.", "evidence": ["E01"]},
      "security": {"points": 0, "reason": "No security configuration evidence.", "evidence": ["E03", "E05"]},
      "reliability": {"points": 0, "reason": "Backup in the same failure domain; no restore test.", "evidence": ["E01", "E04"]},
      "operations": {"points": 0, "reason": "Upgrade has no rollback; no operating procedure.", "evidence": ["E02"]},
      "performance": {"points": 0, "reason": "No data size or load information.", "evidence": ["E03"]},
      "impact": {"points": 0, "reason": "No information on existing systems or clients.", "evidence": []},
      "cost": {"points": 2, "reason": "Single VM has low resource use; recovery cost efficiency unknown.", "evidence": ["E01"]},
      "testability": {"points": 1, "reason": "RTO stated as a measurable target; no measurement exists.", "evidence": ["E03"]}
    }
  },
  "risks": {
    "R01": {"severity": "CRITICAL", "description": "Nightly pg_dump on the same data disk as PostgreSQL on a single VM; disk or VM loss destroys primary data and the only backup.", "status": "OPEN"},
    "R02": {"severity": "HIGH", "description": "In-place apt upgrade with no snapshot or rollback; a failed package, extension or glibc collation change has no restore point other than the same-disk dump.", "status": "OPEN"},
    "R03": {"severity": "HIGH", "description": "30-minute RTO unproven; pg_dump restore time scales with data size plus VM rebuild time, and size is unknown.", "status": "OPEN"},
    "R04": {"severity": "HIGH", "description": "No RPO defined; effective RPO up to ~24h for logical errors and total loss for disk loss.", "status": "OPEN"}
  },
  "score": {
    "feasibility": {"points": 2, "reason": "PG16 single VM is a supported, simple topology; version details missing.", "evidence": ["E01"]},
    "security": {"points": 0, "reason": "No security configuration described.", "evidence": ["E05"]},
    "reliability": {"points": 0, "reason": "Backup shares the failure domain with data; RTO unproven.", "evidence": ["E01", "E04"]},
    "operations": {"points": 0, "reason": "Upgrade path has no rollback.", "evidence": ["E02"]},
    "performance": {"points": 0, "reason": "No sizing data.", "evidence": ["E03"]},
    "impact": {"points": 0, "reason": "No consumer impact analysis.", "evidence": []},
    "cost": {"points": 2, "reason": "Single VM, minimal cost.", "evidence": ["E01"]},
    "testability": {"points": 1, "reason": "RTO is a measurable target.", "evidence": ["E03"]}
  },
  "reported_decision": "REJECT"
}
```

**검증기 출력 요약** (`policy.py check … --profile default --candidate draft.md --legacy`):
- exit 3, `decision: REJECT`, `structural_decision: REJECT`
- `approval_eligible: false`, `run_provenance: self_attested`
- `score: 5`, `blockers: []`
- `reported_decision_matches: true`
</details>
