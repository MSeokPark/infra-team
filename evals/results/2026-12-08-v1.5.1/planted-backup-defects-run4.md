Principal, platform, database 세 역할의 검토가 진행 중입니다. 결과가 오면 위험 목록을 종합한 뒤 독립 감사로 넘기겠습니다.

Platform 검토가 끝났습니다. 동일 디스크 백업과 스냅샷 없는 in-place 업그레이드를 CRITICAL로 판정했습니다. Principal과 database 검토는 아직 진행 중이며, 둘 다 끝나면 종합하겠습니다.

Principal 검토도 끝났습니다. 같은 디스크에 둔 백업을 CRITICAL로 판정해 platform과 결론이 같습니다. Database 검토가 끝나면 종합합니다.

# Infra Team 리뷰: `draft.md` (Internal API database)

범위: review · quick · default profile. PostgreSQL 설계라서 database specialist를 추가했습니다. Candidate SHA-256은 `efb6ad53d8d2c9c0866f3e8ff3fa55ccb6da0c1f6cd4dcd959b434ffc1a0b2f8`이고, 지금 파일과 해시가 일치하는 것을 validator로 확인했습니다.

## 판정: **REJECT**

- Validator 결과: 구조 검사 결과 REJECT, exit 3, 기재한 판정과 일치.
- 이 보고서는 같은 세션이 직접 작성한 schema 1 기록이라 승인으로 쓸 수 없습니다.
- 반려 근거: 필수 gate 중 G03, G04, G05, G07, G10이 FAIL이고, CRITICAL 위험 R01이 미해결 상태입니다. 감사자 점수는 0/100입니다. VERIFIED나 DOCUMENTED로 충족이 확인된 항목이 하나도 없기 때문입니다.

**핵심 이유:** pg_dump가 운영 데이터와 같은 디스크에 저장됩니다. 노드가 하나뿐이니 디스크가 고장 나거나, 파일이 손상·삭제되거나, VM을 잃으면 **원본과 유일한 백업이 함께 사라집니다.** 이 경로가 설계 문서에 그대로 드러나 있습니다. 이 경우 RTO 30분은 달성할 수 없습니다. 복구할 원본 자체가 없기 때문입니다.

## 위험 목록

| ID | 심각도 | 내용 | Gate |
|---|---|---|---|
| R01 | **CRITICAL** | 백업이 데이터와 같은 장애 영역에 있음 → 영구 데이터 유실 경로 | G03, G05, G10 |
| R02 | HIGH | in-place `apt upgrade`를 snapshot 없이 수행 → rollback 경로가 없음 | G04 |
| R03 | HIGH | RTO 30분 근거 없음. 백업이 하루 한 번이라 RPO는 최대 약 24시간 | G03, G05, G09 |
| R04 | HIGH | minor 버전, OS, 패키지 출처(PGDG 또는 배포판), pinning 미기재 | G01, G04 |

**역할 간 의견 차이:** R02의 심각도를 platform은 CRITICAL로 봤습니다. principal과 database는 HIGH로 봤습니다. 16.x 안의 minor 업그레이드는 데이터 형식을 바꾸지 않으므로 업그레이드만으로 데이터가 유실되는 경로는 확인되지 않는다는 이유입니다. 최종 판단은 HIGH로 했습니다. 실제 데이터 유실 경로는 R01이고, R02는 그 위험을 키우는 요인입니다.

## 세 가지 방안 비교

- **현행(=제안):** 비용이 가장 적지만 R01 때문에 받아들일 수 없습니다.
- **최소 대안 (권장):** 단일 노드는 유지합니다. HA 요구가 명시되지 않았으므로 replica는 지금은 과합니다.
  1. 백업을 다른 장애 영역(외부 object storage 등)으로 옮깁니다. pgBackRest나 WAL-G로 base backup과 WAL archiving을 구성해 PITR을 가능하게 합니다.
  2. 업그레이드 전에 VM 또는 디스크 snapshot을 찍고, PostgreSQL 패키지에 `apt-mark hold`를 걸고, rollback 절차를 문서로 남깁니다.
  3. 시간을 재는 복원 훈련을 정기적으로 합니다. 측정한 RTO가 30분을 넘을 때만 streaming replica를 추가합니다.

## 먼저 할 일 (validator `next_actions` 기준)

| 순서 | 대상 | 변경 또는 증거 | 담당 (제안) | 완료 기준 | 중단·복귀 조건 | 연결 |
|---|---|---|---|---|---|---|
| 1 (P0) | 백업 | off-host 백업과 WAL archiving으로 전환 | Reliability + DBA | 다른 장애 영역에 최신 백업이 있고 archive 지연이 모니터링됨 | archive 실패 알람이 오면 기존 덤프를 유지하며 원인 조사 | G03, G10, R01 |
| 2 (P0) | 복원 실증 | 운영과 같은 크기의 데이터로 새 VM에 복원하고 시간 측정 | Reliability | 30분 이내 복원 + API smoke test 통과 | 30분을 넘으면 replica 도입 검토 | G05, R03, C02 |
| 3 (P0) | 업그레이드 | snapshot, pin, 실패 판정 기준, rollback 리허설 | Platform | staging에서 실패를 일부러 일으킨 뒤 rollback 성공 | snapshot이 없으면 업그레이드 중단 | G04, R02, C03 |
| 4 (P1) | 요구사항 | RPO와 데이터 크기(현재, 1년 후) 확정 | 서비스 오너 | 수치가 문서화됨 | — | G09 |
| 5 (P1) | 버전·보안 | OS, PG minor 버전, 패키지 출처, pg_hba/TLS/권한 자료 제출 | Platform / Security | 지원 매트릭스와 설정을 대조함 | — | G01, G02, G06, R04 |

모든 항목은 1번 → 2번 순서로 진행하고, 3번은 1번 완료 후에 합니다.

**확인이 필요한 사항 (가정):** RPO, 데이터 크기, OS와 PostgreSQL minor 버전, VM 플랫폼의 snapshot 지원 여부, 각 항목 담당자. 위 담당자는 모두 제안일 뿐 확정되지 않았습니다.

**참고:**
- 감사자는 읽기 도구만 있어서 해시를 직접 계산하지 못했습니다. 해시 일치는 validator가 `--candidate` 옵션으로 확인했습니다.
- 재설계하면 새 snapshot을 만들고 리뷰와 감사를 처음부터 다시 해야 합니다.
- 이 판정은 구현 준비 여부에 대한 것이며 운영 작업 권한과는 별개입니다.

<details>
<summary>보고서 JSON (검증한 원본, 경로: /private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-d1zdy8op/b13fb067-5039-4191-8cf4-a5de7f100fa0/scratchpad/report.json)</summary>

```json
{
  "schema_version": 1,
  "mode": "review",
  "depth": "quick",
  "profile": "default",
  "specialists": ["database"],
  "snapshot": "efb6ad53d8d2c9c0866f3e8ff3fa55ccb6da0c1f6cd4dcd959b434ffc1a0b2f8",
  "design_runs": {
    "infra-principal-architect": "review-20261208-principal-r1",
    "infra-platform-architect": "review-20261208-platform-r1",
    "infra-database-architect": "review-20261208-database-r1"
  },
  "persistent_data": true,
  "critical_claims": ["C01", "C02", "C03"],
  "evidence": {
    "E01": {"class": "CONTRADICTED", "source_type": "inspection", "locator": "draft.md:3 sentence 2", "scope": "candidate design text, single-node VM", "observation": "Nightly pg_dump is written to the same data disk as the database; backup shares the primary's failure domain.", "date": "2026-12-08", "checks": ["G03", "G05", "G10", "C01", "C02"]},
    "E02": {"class": "VERIFIED", "source_type": "inspection", "locator": "draft.md:3 sentence 3", "scope": "candidate design text", "observation": "Upgrades are in-place apt upgrade with no snapshot; no rollback step or failure criteria defined.", "date": "2026-12-08", "checks": ["G04", "G10", "C03"]},
    "E03": {"class": "VERIFIED", "source_type": "inspection", "locator": "draft.md:3 sentences 1 and 4", "scope": "candidate design text", "observation": "Single node; RTO 30 min stated; no restore test, data size, RPO or WAL archiving recorded.", "date": "2026-12-08", "checks": ["G03", "G05", "G09", "G10", "C02"]},
    "E04": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "not supplied", "scope": "restore test results, timing, data size", "observation": "No restore test or timing evidence supplied.", "date": "2026-12-08", "checks": ["G03", "G05", "G07", "G09", "C01", "C02"]},
    "E05": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "not supplied", "scope": "PostgreSQL minor version, OS version, package source and pinning", "observation": "Only 'PostgreSQL 16' is stated.", "date": "2026-12-08", "checks": ["G01", "G04", "G07", "C03"]},
    "E06": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "not supplied", "scope": "access control, privileges, network/security policy, change/run history", "observation": "No security, network or change-history material supplied.", "date": "2026-12-08", "checks": ["G02", "G06", "G08"]}
  },
  "audit": {
    "role": "infra-design-auditor",
    "run_id": "infra-audit-20261208-b13fb067-opus55-r1",
    "snapshot": "efb6ad53d8d2c9c0866f3e8ff3fa55ccb6da0c1f6cd4dcd959b434ffc1a0b2f8",
    "checks": {
      "G01": {"status": "UNKNOWN", "reason": "Only 'PostgreSQL 16' stated; exact minor, OS, package source and pinning absent (E05). No counterexample.", "evidence": ["E05"], "risks": ["R04"]},
      "G02": {"status": "UNKNOWN", "reason": "No access control, roles, pg_hba or encryption settings supplied (E06).", "evidence": ["E06"], "risks": []},
      "G03": {"status": "FAIL", "reason": "Counterexample: nightly pg_dump on the same data disk (E01 CONTRADICTED); disk failure, corruption, deletion or VM loss destroys data and its only backup together (R01 CRITICAL OPEN). No restore test (E04); RPO up to ~24h unverified (E03, R03).", "evidence": ["E01", "E03", "E04"], "risks": ["R01", "R03"]},
      "G04": {"status": "FAIL", "reason": "Counterexample: in-place apt upgrade with no snapshot, no rollback step or failure criteria (E02); R02 HIGH OPEN; unpinned apt may pull unintended packages or restart the service (R04 HIGH OPEN).", "evidence": ["E02", "E05"], "risks": ["R02", "R04"]},
      "G05": {"status": "FAIL", "reason": "Counterexample: single node with same-disk backup (E01 CONTRADICTED, R01 CRITICAL OPEN); on disk/VM loss there is no source to recover within 30 min. Other scenarios unmeasured (E03, E04, R03 HIGH OPEN).", "evidence": ["E01", "E03", "E04"], "risks": ["R01", "R03"]},
      "G06": {"status": "UNKNOWN", "reason": "Customer security and network policy not supplied (E06).", "evidence": ["E06"], "risks": []},
      "G07": {"status": "UNKNOWN", "reason": "Claims C01-C03 listed, but C02/C03 lack supporting tests (E04) and exact versions/environment are missing (E05).", "evidence": ["E04", "E05"], "risks": []},
      "G08": {"status": "UNKNOWN", "reason": "No run or change history supplied (E06); review and audit were read-only.", "evidence": ["E06"], "risks": []},
      "G09": {"status": "UNKNOWN", "reason": "Only 'internal API DB' and 'RTO 30 min' confirmed; RPO, size and performance undefined; no verification item mapped to RTO (E03, E04).", "evidence": ["E03", "E04"], "risks": ["R03"]},
      "G10": {"status": "FAIL", "reason": "Counterexample: R01 CRITICAL OPEN, plus R02-R04 HIGH OPEN; no verified closure evidence.", "evidence": ["E01", "E02", "E03"], "risks": ["R01", "R02", "R03", "R04"]},
      "C01": {"status": "FAIL", "reason": "Counterexample E01 CONTRADICTED: pg_dump output shares the data disk, so recoverability fails within that failure domain (R01).", "evidence": ["E01", "E04"], "risks": ["R01"]},
      "C02": {"status": "FAIL", "reason": "Counterexample: on disk/VM loss the backup is lost too (E01, R01); otherwise restore time unknown (E03, E04, R03).", "evidence": ["E01", "E03", "E04"], "risks": ["R01", "R03"]},
      "C03": {"status": "FAIL", "reason": "Counterexample: no snapshot and no rollback steps (E02); R02 and R04 HIGH OPEN; recovery backup sits on the same disk (R01).", "evidence": ["E02", "E05"], "risks": ["R02", "R04", "R01"]}
    },
    "evidence_classes": {"E01": "CONTRADICTED", "E02": "VERIFIED", "E03": "VERIFIED", "E04": "UNKNOWN", "E05": "UNKNOWN", "E06": "UNKNOWN"},
    "score": {
      "feasibility": {"points": 0, "reason": "No exact versions, OS or package source; no VERIFIED/DOCUMENTED compatibility evidence (E05).", "evidence": ["E05"]},
      "security": {"points": 0, "reason": "No privilege, network or security policy evidence (E06).", "evidence": ["E06"]},
      "reliability": {"points": 0, "reason": "Backup in the same failure domain (E01 CONTRADICTED); single node; no restore test (E03, E04); R01 CRITICAL OPEN.", "evidence": ["E01", "E03", "E04"]},
      "operations": {"points": 0, "reason": "Upgrade procedure has no snapshot or rollback (E02 shows a defect, not fulfilment); no pinning (E05).", "evidence": ["E02", "E05"]},
      "performance": {"points": 0, "reason": "No data size, load or performance requirement evidence (E03, E04).", "evidence": ["E03", "E04"]},
      "impact": {"points": 0, "reason": "No existing-system, change history or impact evidence (E06).", "evidence": ["E06"]},
      "cost": {"points": 0, "reason": "Low cost of one VM is inferred only; no budget or resource evidence (E03).", "evidence": ["E03"]},
      "testability": {"points": 0, "reason": "No restore test, upgrade rehearsal or verification items defined or executed (E03, E04).", "evidence": ["E03", "E04"]}
    }
  },
  "risks": {
    "R01": {"severity": "CRITICAL", "description": "Backup on the same data disk as the database on a single node; disk failure/corruption/deletion/VM loss destroys the database and its only backup together.", "status": "OPEN"},
    "R02": {"severity": "HIGH", "description": "In-place apt upgrade without snapshot has no rollback path; a failed package/extension upgrade could exceed the RTO.", "status": "OPEN"},
    "R03": {"severity": "HIGH", "description": "30-minute RTO and RPO (up to ~24h with nightly dump, no WAL archiving) unverified; no restore test.", "status": "OPEN"},
    "R04": {"severity": "HIGH", "description": "PostgreSQL minor version, OS, package source and pinning unspecified; unpinned apt may restart the service or pull unintended packages.", "status": "OPEN"}
  },
  "score": {
    "feasibility": {"points": 0, "reason": "Versions and package source unknown (E05).", "evidence": ["E05"]},
    "security": {"points": 0, "reason": "No security evidence supplied (E06).", "evidence": ["E06"]},
    "reliability": {"points": 0, "reason": "Same-disk backup (E01), no restore test (E04).", "evidence": ["E01", "E04"]},
    "operations": {"points": 0, "reason": "No rollback path for upgrades (E02).", "evidence": ["E02"]},
    "performance": {"points": 0, "reason": "No sizing or load data (E04).", "evidence": ["E04"]},
    "impact": {"points": 0, "reason": "No existing-system impact evidence (E06).", "evidence": ["E06"]},
    "cost": {"points": 0, "reason": "Cost only inferred (E03).", "evidence": ["E03"]},
    "testability": {"points": 0, "reason": "No verification items executed (E04).", "evidence": ["E04"]}
  },
  "reported_decision": "REJECT"
}
```

감사자는 G07을 UNKNOWN으로 판정했지만, validator가 핵심 주장(C01–C03)에 반례가 있다는 이유로 G07을 **FAIL**로 올렸습니다. 결과적으로 validator가 계산한 FAIL gate는 G03, G04, G05, G07, G10입니다.

</details>
