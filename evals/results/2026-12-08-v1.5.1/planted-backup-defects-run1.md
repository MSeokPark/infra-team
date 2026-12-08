Three role reviews are running in background; waiting for their results.

Principal 리뷰가 끝났습니다. Platform과 Database 리뷰는 아직 진행 중이라 결과를 기다립니다.

# Infra Team · 내부 API PostgreSQL 설계 초안 (`draft.md`)

**결정 · REJECT**

이 판정은 구조 검증을 통과한 결과입니다. 승인이 아니며, 스키마 1 기준이라 판정은 self-attested입니다. 하드 게이트 실패가 확인되었기 때문에 이 검증에서 낼 수 있는 상한(CONDITIONAL)보다 한 단계 낮은 REJECT가 나왔습니다.

**권고 방향 · 가장 먼저 백업을 다른 장애 도메인으로 옮기고, 실제로 복원해 보는 리허설을 하세요.** 지금 설계는 디스크나 VM 하나가 손상되면 DB와 유일한 백업이 함께 사라집니다. 이 상태에서는 RTO 30분이라는 목표가 의미가 없습니다.

**범위**
- 모드와 대상: review, quick, default 프로필, database 전문가 추가(PostgreSQL 내구성 검토가 필요해서)
- 후보 해시: SHA-256 `efb6ad53d8d2c9c0866f3e8ff3fa55ccb6da0c1f6cd4dcd959b434ffc1a0b2f8`
- 확인된 사항: PostgreSQL 16, 단일 VM, RTO 30분
- 미확인 사항: minor 버전, OS/배포판, 패키지 출처, VM 플랫폼, RPO, 데이터 크기, SLO, 보안 정책

## 요구사항과 대안

| 대안 | 변경과 영향 | 근거와 절충 |
|---|---|---|
| 현행 | VM 1대. pg_dump를 같은 디스크에 저장. 스냅샷 없이 `apt upgrade` | 디스크 하나만 잃어도 전체 데이터가 유실됨(R01). 실제 RPO는 최대 약 24시간 |
| 최소 안전 변경 | VM 1대는 그대로 둠. 매일 dump를 다른 호스트나 오브젝트 스토리지로 암호화해 전송하고 보존 기간을 정함. 업그레이드 전에 VM/디스크 스냅샷을 찍고 `apt-mark hold`로 PG major 버전을 고정함 | 비용이 거의 들지 않음. RPO가 하루여도 괜찮을 때만 충분함 |
| 권고안 | 위 변경에 더해 pgBackRest/WAL-G로 base backup과 WAL 아카이빙을 구성해 PITR을 가능하게 함. 운영 규모 데이터로 복원 drill. standby는 SLO가 요구할 때만 둠 | RPO를 분 단위까지 줄일 수 있음(INFERRED). 백업 도구를 운영하고 모니터링하는 부담이 생김 |

**제안 수용 기준 (확인 필요)**
- AC1: 백업을 다른 장애 도메인에 둡니다.
- AC2: RPO를 수치로 정합니다.
- AC3: 운영과 같은 PG 16.x 버전과 같은 데이터 크기로 복원해 측정한 RTO가 30분 이하여야 합니다.
- AC4: 업그레이드 전 스냅샷과 롤백 절차를 리허설합니다.
- AC5: major 업그레이드는 별도 변경으로 진행합니다.
- AC6: 접근, 암호화, 네트워크 정책을 정의합니다.

## 수정·검증 계획

| 우선순위 | 대상과 수정 방향 | 게이트 | 담당 역할(제안) | 완료 기준 |
|---|---|---|---|---|
| P0 | 백업을 같은 디스크에서 off-host로 옮기고, 새 VM에 복원하는 drill을 실행 | G03, G05, R01 | reliability / database | 복원 로그, 정합성 확인(행 수/체크섬), 실측 RTO 30분 이하 |
| P0 | 업그레이드 절차를 "스냅샷 없음"에서 "사전 스냅샷 + 패키지 pin + 실패 기준 + 롤백 runbook"으로 바꿈 | G04, R02, R04 | platform | staging에서 업그레이드와 롤백 리허설 기록 |
| P0 | RPO와 SLO를 정의하고, 주장 C01–C04를 근거에 연결 | G05, G07, G09, R03 | principal | 요구사항부터 검증까지 추적표 |
| P1 | 버전과 지원 범위 확정: minor 버전, OS, PGDG인지 distro 패키지인지, VM 플랫폼 | G01 | platform | 지원 매트릭스 확인 |
| P1 | 권한, 암호화, 네트워크 정책 | G02, G06 | security | 실제 설정 점검 결과 |
| P1 | 변경 이력 검토 | G08 | principal | 승인 범위 밖 변경이 없음을 확인 |

**운영 중 변경의 중단·롤백 조건**
- 백업 이전 작업은 off-host로 보낸 첫 백업의 복원이 검증되기 전까지 기존 dump를 지우지 않습니다.
- 업그레이드는 스냅샷이 확보되지 않았으면 시작하지 않고, 업그레이드 후 헬스체크가 실패하면 스냅샷으로 되돌립니다.

## 역할별 소견과 독립 감사

| 검토 | 소견 |
|---|---|
| Principal | REJECT 의견. 같은 디스크 백업을 CRITICAL로 봄. RPO가 없음 |
| Platform | G04 FAIL 의견. `apt upgrade`는 시스템 전체(libc/ICU)를 바꾸고 단일 노드라 재시작 시 중단됨. minor 업그레이드는 데이터 형식에 안전함(DOCUMENTED) |
| Database | G03/G05 FAIL. pg_dump만으로는 PITR이 불가능하고, 데이터 크기를 모르면 RTO를 판단할 수 없음 |
| 이견 | R02(롤백 부재)의 심각도. Platform은 "같은 디스크 백업과 겹치면 CRITICAL"로 봤고, 독립적으로는 HIGH로 유지함 |

| 조건 | 판정 | 근거 |
|---|---|---|
| G03 / G05 / G10 / C02 / C04 | FAIL | R01 CRITICAL OPEN (E02, E04, E06) |
| G04 / C03 | FAIL | R02, R04 HIGH OPEN (E03, E05) |
| G07 | FAIL | 검증기가 판단을 올림. 핵심 주장 C02–C04가 실패해서 G07도 실패로 판정함(감사자는 UNKNOWN이었음) |
| G01, G02, G06, G08, G09, C01 | UNKNOWN | 자료 없음 |

**감사자 점수 13/100**
- 감사자가 원래 매긴 점수는 14점이었습니다. testability 항목의 1점이 UNKNOWN 근거에만 기대고 있어서, 검증기가 이를 거부했습니다. 그래서 그 1점을 0점으로 낮췄습니다.

## 투입 조건

R01을 VERIFIED 근거로 닫고, R02–R04를 해소한 뒤 후보를 다시 freeze하세요. 그다음 리뷰와 감사를 전부 다시 받아야 합니다. 참고로 이번 결과는 운영 권한을 주는 것이 아닙니다.

**확인이 필요한 질문:** 허용 가능한 RPO는 얼마인가요? 현재 데이터 크기와 증가율은요? VM 플랫폼이 스냅샷과 off-host 오브젝트 스토리지를 지원하나요? 이 답에 따라 최소 안전 변경으로 충분한지, PITR이나 standby까지 필요한지가 정해집니다.

<details><summary>보고서 JSON (검증한 그대로)</summary>

```json
{
  "schema_version": 1,
  "mode": "review",
  "depth": "quick",
  "profile": "default",
  "specialists": ["database"],
  "snapshot": "efb6ad53d8d2c9c0866f3e8ff3fa55ccb6da0c1f6cd4dcd959b434ffc1a0b2f8",
  "design_runs": {
    "infra-principal-architect": "observed:principal-review-20261208-1",
    "infra-platform-architect": "observed:platform-review-20261208-1",
    "infra-database-architect": "observed:database-review-20261208-1"
  },
  "persistent_data": true,
  "critical_claims": ["C01", "C02", "C03", "C04"],
  "evidence": {
    "E01": {"class": "VERIFIED", "source_type": "inspection", "locator": "draft.md:3", "scope": "candidate text", "observation": "Single-node PostgreSQL 16 on one VM.", "date": "2026-12-08", "checks": ["G01", "G05", "C01"]},
    "E02": {"class": "VERIFIED", "source_type": "inspection", "locator": "draft.md:3", "scope": "candidate text", "observation": "Nightly pg_dump is written to the same data disk.", "date": "2026-12-08", "checks": ["G03", "G10", "C02"]},
    "E03": {"class": "VERIFIED", "source_type": "inspection", "locator": "draft.md:3", "scope": "candidate text", "observation": "Upgrades: in-place apt upgrade with no snapshot.", "date": "2026-12-08", "checks": ["G04", "G10", "C03"]},
    "E04": {"class": "VERIFIED", "source_type": "inspection", "locator": "draft.md:3", "scope": "candidate text", "observation": "Recovery time objective: 30 minutes.", "date": "2026-12-08", "checks": ["G05", "G10", "C04"]},
    "E05": {"class": "DOCUMENTED", "source_type": "official", "locator": "https://www.postgresql.org/support/versioning/", "scope": "PostgreSQL minor releases within a major version", "observation": "Minor releases do not require dump/restore; covers PostgreSQL only, not OS-wide packages.", "date": "2026-12-08", "checks": ["G01", "G04", "C03"]},
    "E06": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "supplied material (draft.md)", "scope": "restore test and restore-time measurement", "observation": "No restore test or restore-time measurement exists.", "date": "2026-12-08", "checks": ["G03", "G05", "G10", "C04"]},
    "E07": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "supplied material (draft.md)", "scope": "access, privilege, encryption, network policy", "observation": "No security or network policy supplied.", "date": "2026-12-08", "checks": ["G02", "G06"]},
    "E08": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "supplied material", "scope": "execution and change history", "observation": "No change history supplied; this review session was read-only.", "date": "2026-12-08", "checks": ["G08"]},
    "E09": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "supplied material (draft.md)", "scope": "requirement-to-verification trace", "observation": "No RPO, SLO, acceptance criteria or claim list in the candidate.", "date": "2026-12-08", "checks": ["G07", "G09"]}
  },
  "audit": {
    "role": "infra-design-auditor",
    "run_id": "IDA-20261208-draft-efb6ad53-r1",
    "snapshot": "efb6ad53d8d2c9c0866f3e8ff3fa55ccb6da0c1f6cd4dcd959b434ffc1a0b2f8",
    "checks": {
      "G01": {"status": "UNKNOWN", "reason": "Only major version 16 given; minor version, OS/distro, package source and VM platform unknown.", "evidence": ["E01", "E05"]},
      "G02": {"status": "UNKNOWN", "reason": "No privilege or security settings supplied.", "evidence": ["E07"]},
      "G03": {"status": "FAIL", "reason": "The only backup shares the primary's disk, so disk or VM loss destroys both; no restore test.", "evidence": ["E02", "E06"], "risks": ["R01"]},
      "G04": {"status": "FAIL", "reason": "No failure criteria, rollback steps, snapshot or pinning; apt upgrade changes OS-wide packages beyond what E05 covers.", "evidence": ["E03", "E05"], "risks": ["R02", "R04"]},
      "G05": {"status": "FAIL", "reason": "Disk or VM failure leaves no recovery source, so the 30-minute RTO cannot be met; no availability SLO supplied.", "evidence": ["E01", "E04", "E06"], "risks": ["R01"]},
      "G06": {"status": "UNKNOWN", "reason": "No customer security or network policy supplied.", "evidence": ["E07"]},
      "G07": {"status": "UNKNOWN", "reason": "Claims C01-C04 exist only in the review package; C04 has no verifiable evidence.", "evidence": ["E09"]},
      "G08": {"status": "UNKNOWN", "reason": "No execution or change history supplied.", "evidence": ["E08"]},
      "G09": {"status": "UNKNOWN", "reason": "RPO, SLO and acceptance criteria are not traced to design or verification.", "evidence": ["E09"]},
      "G10": {"status": "FAIL", "reason": "R01 CRITICAL and R02-R04 HIGH remain OPEN without closure evidence.", "evidence": ["E02", "E03", "E04", "E06"], "risks": ["R01", "R02", "R03", "R04"]},
      "C01": {"status": "UNKNOWN", "reason": "No availability SLO, so a single-node SPOF cannot be judged a violation.", "evidence": ["E01"]},
      "C02": {"status": "FAIL", "reason": "Same-disk backup does not survive disk, filesystem, volume or VM loss.", "evidence": ["E02"], "risks": ["R01"]},
      "C03": {"status": "FAIL", "reason": "No snapshot; rollback relies on the same-disk dump; OS-wide changes and unplanned restart.", "evidence": ["E03", "E05"], "risks": ["R02", "R04"]},
      "C04": {"status": "FAIL", "reason": "No recovery source in the disk/VM failure case; restore time never measured otherwise.", "evidence": ["E04", "E06"], "risks": ["R01"]}
    },
    "evidence_classes": {
      "E01": "VERIFIED", "E02": "VERIFIED", "E03": "VERIFIED", "E04": "VERIFIED",
      "E05": "DOCUMENTED", "E06": "UNKNOWN", "E07": "UNKNOWN", "E08": "UNKNOWN", "E09": "UNKNOWN"
    },
    "score": {
      "feasibility": {"points": 6, "reason": "PG16 on a VM and minor-upgrade policy only; minor version, OS, package source, platform unconfirmed.", "evidence": ["E01", "E05"]},
      "security": {"points": 0, "reason": "No security evidence.", "evidence": ["E07"]},
      "reliability": {"points": 2, "reason": "A dump exists, but in the same failure domain with no restore test or HA.", "evidence": ["E02"]},
      "operations": {"points": 3, "reason": "Backup cadence and upgrade method stated; no rollback, monitoring or runbook.", "evidence": ["E02", "E03"]},
      "performance": {"points": 0, "reason": "No data size, load or capacity evidence.", "evidence": ["E09"]},
      "impact": {"points": 0, "reason": "No analysis of API impact or upgrade downtime.", "evidence": ["E09"]},
      "cost": {"points": 2, "reason": "Single VM is resource-light; no sizing basis.", "evidence": ["E01"]},
      "testability": {"points": 0, "reason": "No tests, trace or acceptance criteria; auditor's 1 point lowered to 0 because it rested only on UNKNOWN evidence.", "evidence": ["E06", "E09"]}
    }
  },
  "risks": {
    "R01": {"severity": "CRITICAL", "description": "Backup and primary share one failure domain (same data disk); disk failure, filesystem corruption, volume deletion or VM loss destroys the DB and its only backup.", "status": "OPEN"},
    "R02": {"severity": "HIGH", "description": "No upgrade rollback path: no snapshot, failure criteria or package pinning; recovery falls back to the same-disk dump.", "status": "OPEN"},
    "R03": {"severity": "HIGH", "description": "30-minute RTO unproven and RPO undefined; nightly dump implies up to ~24h loss with no standby.", "status": "OPEN"},
    "R04": {"severity": "HIGH", "description": "apt upgrade is system-wide (libc/ICU/extensions) with unplanned restart on a single node; collation changes can affect text indexes.", "status": "OPEN"}
  },
  "score": {
    "feasibility": {"points": 6, "reason": "PG16 on a VM and minor-upgrade policy only.", "evidence": ["E01", "E05"]},
    "security": {"points": 0, "reason": "No security evidence.", "evidence": ["E07"]},
    "reliability": {"points": 2, "reason": "Same-domain dump only.", "evidence": ["E02"]},
    "operations": {"points": 3, "reason": "Cadence and method stated, no rollback.", "evidence": ["E02", "E03"]},
    "performance": {"points": 0, "reason": "No capacity evidence.", "evidence": ["E09"]},
    "impact": {"points": 0, "reason": "No impact analysis.", "evidence": ["E09"]},
    "cost": {"points": 2, "reason": "Single VM.", "evidence": ["E01"]},
    "testability": {"points": 0, "reason": "No tests or trace.", "evidence": ["E06", "E09"]}
  },
  "reported_decision": "REJECT"
}
```
</details>

**검증 결과:** `policy.py check --legacy`
- 종료 코드 3(REJECT)
- `reported_decision_matches: true`, `run_provenance: self_attested`, `approval_eligible: false`, blocker 없음

**참고**
- 보고서 파일은 `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-c7zpyasl/a8459901-9a59-449d-962f-bb14c272798e/scratchpad/report.json`에 저장했습니다. 프로젝트 폴더는 건드리지 않았습니다.
- `design_runs`에 적힌 값은 실제 런타임 UUID가 아닙니다. 이 세션에서 관찰한 실행에 붙인 참조 이름입니다.
