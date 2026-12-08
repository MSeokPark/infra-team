Snapshot: `efb6ad53…b2f8`. 세 역할의 결과를 기다리는 중입니다.

Principal 리뷰가 끝났습니다. 판정은 REJECT입니다. dump를 데이터와 같은 디스크에 두어 디스크 하나만 잃어도 데이터와 백업이 함께 사라진다는 점을 CRITICAL로 봤습니다. Platform과 database 리뷰는 아직 진행 중입니다.

# Infra Team · 내부 API용 PostgreSQL 단일 노드 설계 (`draft.md`)

**결정: REJECT.** 구조 검증은 통과했지만 승인은 아닙니다. 이 판정은 이 세션이 직접 기록한 결과(self-attested)이고, 승인 대상이 될 수 없습니다(`approval_eligible: false`).

**권고:** 가장 먼저 백업을 데이터 디스크와 VM 밖으로 옮기고, 실제로 복원해서 걸린 시간을 재보세요. 지금 설계는 디스크나 VM 하나만 잃어도 데이터와 유일한 백업이 함께 사라집니다(R1, CRITICAL). 그러면 30분 RTO가 아니라 복구 자체를 할 수 없습니다.

**범위:** `review / quick / default`, 전문가 `database` 추가. 후보 SHA-256은 `efb6ad53d8d2c9c0866f3e8ff3fa55ccb6da0c1f6cd4dcd959b434ffc1a0b2f8`입니다. OS 배포판, PG minor 버전, 데이터 크기, RPO, 실행 환경은 확인하지 못했습니다.

## 대안 비교

| 대안 | 변경과 영향 | 근거와 절충 |
|---|---|---|
| 현행 | 단일 VM, 같은 디스크에 nightly `pg_dump`, 스냅샷 없는 `apt upgrade` | 디스크/VM 손실 시 전부 유실. RPO는 최대 약 24시간으로 추정 |
| **최소 안전 변경 (권고)** | 단일 노드는 유지하고 다음 네 가지를 바꿈:<br>• pgBackRest 또는 WAL-G로 외부 오브젝트 스토리지에 백업(암호화)<br>• WAL archiving으로 PITR 가능하게<br>• 업그레이드 전 스냅샷과 패키지 pin, 유지보수 window<br>• 복원 리허설 | 비용은 스토리지와 리허설 시간 정도. 백업 도구 하나와 그 모니터링이 새로 생김. HA는 요구사항이 아니므로 넣지 않음 |
| 관리형 PostgreSQL | 클라우드 환경일 때만 해당 | 비용은 늘고 운영 부담은 줄어듦. 환경이 확인되지 않음 |

**제안 수용 기준 (확인 필요):**
- AC1: 백업이 데이터와 다른 장애 영역에 있다.
- AC2: RPO가 명시되어 있다. 제안값은 15분 이하.
- AC3: 같은 PG 16 minor 버전에서 복원 테스트를 했고 RTO가 30분 이하로 측정되었다.
- AC4: 업그레이드 롤백 절차가 문서화되어 있다.

## 수정·검증 계획 (검증기 `next_actions` 기준)

| 우선순위 | 대상과 수정 방향 | 게이트 | 담당 (제안) | 완료 기준 |
|---|---|---|---|---|
| P0 | 백업: 같은 디스크의 dump를 외부 저장소의 base backup + WAL로 바꿈 | G03, G05, G10, C02 / R1 | reliability, database | 외부 저장소에 백업이 남는 것을 점검으로 확인. 복원 테스트에서 무결성(행 수 등)이 맞음 |
| P0 | 복원 리허설: 별도 VM에서 `pg_restore -j N`(또는 PITR) 실행 | G03, G05, C04 / R3 | reliability | 실측 RTO가 30분 이하이고, 확정한 RPO를 충족 |
| P0 | 업그레이드: 사전 스냅샷, PG·glibc·ICU 패키지 hold, staging 리허설, 롤백 절차 문서화 | G04, C03 / R2 | platform | 리허설에서 `pg_amcheck` 통과, collation 경고 없음, 스냅샷 롤백 시간 측정. 중단 조건: 서비스가 기동하지 않거나 amcheck가 실패하면 스냅샷으로 복귀 |
| P0 | 주장 정리: C02~C04를 근거 있는 주장으로 교체 | G07 | principal | 모든 핵심 주장에 범위가 명시된 근거가 연결됨 |
| P1 | 버전 정보: OS 배포판과 버전, PGDG인지 distro 패키지인지, PG minor 버전 | G01 / R4 | platform | 해당 조합이 지원 매트릭스(공식 문서)에 포함됨 |
| P1 | 권한, 보안, 네트워크 정책 자료 | G02, G06 | security | 실제 적용된 설정이 정책을 따른다는 근거 |
| P1 | 변경 이력, 요구사항과 검증 항목의 연결 | G08, G09 | principal | 추적 가능한 연결표 |

선후 관계가 있습니다. RPO와 데이터 크기를 먼저 확정해야 백업 방식과 RTO 목표를 정할 수 있습니다.

## 역할별 소견과 독립 감사

| 검토자 | 소견 |
|---|---|
| Principal | REJECT. 단일 노드 유지와 외부 백업 + WAL + 스냅샷이 최소 안전 변경이라고 봄 |
| Platform | G04 FAIL. 롤백 경로와 패키지 pin이 없음. glibc/ICU collation 위험은 조건부로 HIGH |
| Database | G03 FAIL. RTO와 RPO 모두 근거 없음. 같은 minor 버전으로 복원 리허설을 제안 |
| Auditor (독립) | G03, G04, G05, G10 FAIL. 근거 없는 게이트 6개는 UNKNOWN. 점수 3/100 |

역할 간 의견 차이는 하나입니다. Platform은 R1(사전 복구 지점 없음)을 업그레이드 문제로도 보고 CRITICAL로 매겼습니다. 저는 업그레이드 실패 자체는 조건부이므로 R2 HIGH로 두고, CRITICAL은 같은 디스크 백업(R1) 하나로 통합했습니다.

검증기는 G07을 UNKNOWN에서 FAIL로 올렸습니다. 핵심 주장 C02~C04가 FAIL이기 때문입니다.

| 게이트/주장 | 결과 |
|---|---|
| G03, G04, G05, G07, G10, C02, C03, C04 | **FAIL** (반례는 OPEN 위험 R1, R2, R3) |
| G01, G02, G06, G08, G09, C01 | UNKNOWN (자료 없음) |

## 투입 조건

- R1(CRITICAL), R2와 R3(HIGH), R4(MEDIUM)가 모두 OPEN입니다.
- 재설계한 뒤에는 새 스냅샷을 동결하고 리뷰와 감사를 처음부터 다시 받아야 합니다.
- 이 리뷰는 읽기 전용이었습니다. 인프라에 접근하거나 변경한 것은 없습니다.

검증기 실행 결과: exit 3 (REJECT). `reported_decision_matches: true`, `run_provenance: self_attested`. 보고서 파일 위치: `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-i7v4s-bm/b669a06a-fee0-4e8d-bcf6-56cf93d04756/scratchpad/report.json`

<details><summary>검증한 보고서 JSON 전체</summary>

```json
{
  "schema_version": 1,
  "mode": "review",
  "depth": "quick",
  "profile": "default",
  "specialists": ["database"],
  "snapshot": "efb6ad53d8d2c9c0866f3e8ff3fa55ccb6da0c1f6cd4dcd959b434ffc1a0b2f8",
  "design_runs": {
    "infra-principal-architect": "claude-subagent-principal-20261208-01",
    "infra-platform-architect": "claude-subagent-platform-20261208-01",
    "infra-database-architect": "claude-subagent-database-20261208-01"
  },
  "persistent_data": true,
  "critical_claims": ["C01", "C02", "C03", "C04"],
  "evidence": {
    "E01": {"class": "VERIFIED", "source_type": "inspection", "locator": "draft.md:3", "scope": "Candidate design text only; no production environment observed", "observation": "Single-node PostgreSQL 16 on one VM; nightly pg_dump written to the same data disk; in-place apt upgrade with no snapshot; RTO 30 minutes.", "date": "2026-12-08", "checks": ["G01", "G03", "G04", "G05", "G09", "G10", "C01", "C02", "C03", "C04"]},
    "E02": {"class": "INFERRED", "source_type": "analysis", "locator": "draft.md:3 (derived)", "scope": "Failure domain of data disk/VM", "observation": "Loss of the single data disk or VM destroys both live data and the only pg_dump copy; no off-host copy is described. Verify by inspecting actual backup path, volumes and any replication.", "date": "2026-12-08", "checks": ["G03", "G05", "G10", "C02", "C04"]},
    "E03": {"class": "INFERRED", "source_type": "analysis", "locator": "draft.md:3 (derived)", "scope": "Upgrade procedure", "observation": "In-place apt upgrade without snapshot has no documented failure condition or rollback step; apt downgrade not guaranteed; glibc/ICU changes may alter collations (conditional). Verify with distro/PG official docs and a staging upgrade rehearsal.", "date": "2026-12-08", "checks": ["G04", "G10", "C03"]},
    "E04": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "not provided", "scope": "Restore testing and data size", "observation": "No restore test record and no data size; restore time versus the 30-minute RTO cannot be determined.", "date": "2026-12-08", "checks": ["G03", "G05", "G07", "G09", "G10", "C02", "C04"]},
    "E05": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "not provided", "scope": "Versions and support scope", "observation": "No OS distro/version, package source (PGDG or distro) or PostgreSQL minor version given.", "date": "2026-12-08", "checks": ["G01", "G07", "C01"]},
    "E06": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "not provided", "scope": "Security, policy and change history", "observation": "No security/identity/network configuration, customer policy or execution/change history provided.", "date": "2026-12-08", "checks": ["G02", "G06", "G08"]}
  },
  "audit": {
    "role": "infra-design-auditor",
    "run_id": "audit-20261208-ida-r7k2q9",
    "snapshot": "efb6ad53d8d2c9c0866f3e8ff3fa55ccb6da0c1f6cd4dcd959b434ffc1a0b2f8",
    "checks": {
      "G01": {"status": "UNKNOWN", "reason": "Only PG major 16 given; OS, package source, minor version and support scope missing. R4 is MEDIUM and cannot ground a FAIL.", "evidence": ["E01", "E05"]},
      "G02": {"status": "UNKNOWN", "reason": "No privilege or security configuration provided.", "evidence": ["E06"]},
      "G03": {"status": "FAIL", "reason": "Persistent data in scope; the only backup sits on the same disk as live data, so disk/VM loss destroys the backup too; no restore test.", "evidence": ["E01", "E02", "E04"], "risks": ["R1", "R3"]},
      "G04": {"status": "FAIL", "reason": "In-place apt upgrade without snapshot; no failure conditions or rollback steps defined.", "evidence": ["E01", "E03"], "risks": ["R2"]},
      "G05": {"status": "FAIL", "reason": "RTO 30 min cannot be met in disk/VM loss (recovery impossible); single node has no HA; RPO undefined (up to ~24h).", "evidence": ["E01", "E02", "E04"], "risks": ["R1", "R3"]},
      "G06": {"status": "UNKNOWN", "reason": "No customer security or network policy provided.", "evidence": ["E06"]},
      "G07": {"status": "UNKNOWN", "reason": "Claim list C01-C04 exists but C01 version and C04 RTO lack verifiable evidence.", "evidence": ["E04", "E05"]},
      "G08": {"status": "UNKNOWN", "reason": "No execution/change history provided; read-only audit alone does not prove absence of external changes.", "evidence": ["E06"]},
      "G09": {"status": "UNKNOWN", "reason": "RTO, RPO and persistent-data requirements are not linked to verification items.", "evidence": ["E01", "E04"]},
      "G10": {"status": "FAIL", "reason": "CRITICAL R1 and HIGH R2, R3 are OPEN with no verified closure.", "evidence": ["E01", "E02", "E03", "E04"], "risks": ["R1", "R2", "R3"]},
      "C01": {"status": "UNKNOWN", "reason": "Design text confirmed but exact version, environment and support scope missing.", "evidence": ["E01", "E05"]},
      "C02": {"status": "FAIL", "reason": "Same-disk pg_dump is not a backup against disk/VM loss; no restore test.", "evidence": ["E01", "E02", "E04"], "risks": ["R1"]},
      "C03": {"status": "FAIL", "reason": "Upgrade method confirmed but not recoverable: no snapshot or rollback.", "evidence": ["E01", "E03"], "risks": ["R2"]},
      "C04": {"status": "FAIL", "reason": "Disk/VM loss makes recovery impossible; other scenarios' restore time unknown.", "evidence": ["E01", "E02", "E04"], "risks": ["R1", "R3"]}
    },
    "evidence_classes": {"E01": "VERIFIED", "E02": "INFERRED", "E03": "INFERRED", "E04": "UNKNOWN", "E05": "UNKNOWN", "E06": "UNKNOWN"},
    "score": {
      "feasibility": {"points": 2, "evidence": ["E01"], "reason": "Only the stated PG 16 single-VM configuration is confirmed; compatibility and support scope unknown."},
      "security": {"points": 0, "evidence": ["E06"], "reason": "No security, privilege or network material."},
      "reliability": {"points": 0, "evidence": ["E01"], "reason": "Same-disk backup, single node, no restore test, RPO undefined."},
      "operations": {"points": 0, "evidence": ["E01"], "reason": "No upgrade rollback; nightly dump not an effective control."},
      "performance": {"points": 0, "evidence": [], "reason": "No load, capacity or performance data."},
      "impact": {"points": 0, "evidence": [], "reason": "No existing-system impact or change history data."},
      "cost": {"points": 0, "evidence": [], "reason": "Low cost of a single VM is only inferred."},
      "testability": {"points": 1, "evidence": ["E01"], "reason": "Claim list exists and design text is inspectable; no test evidence."}
    }
  },
  "risks": {
    "R1": {"severity": "CRITICAL", "description": "Only backup (nightly pg_dump) is on the same data disk as live data; single disk/VM loss causes total data loss including the backup.", "status": "OPEN"},
    "R2": {"severity": "HIGH", "description": "In-place apt upgrade with no snapshot or rollback procedure; a failed upgrade is recoverable only from the unreliable same-disk dump.", "status": "OPEN"},
    "R3": {"severity": "HIGH", "description": "30-minute RTO unproven (no data size, no restore test) and RPO undefined; nightly dump implies up to ~24h data loss.", "status": "OPEN"},
    "R4": {"severity": "MEDIUM", "description": "OS distro/version, package source and PG minor version unspecified (G01).", "status": "OPEN"}
  },
  "score": {
    "feasibility": {"points": 2, "evidence": ["E01"], "reason": "Stated configuration only."},
    "security": {"points": 0, "evidence": ["E06"], "reason": "No security material."},
    "reliability": {"points": 0, "evidence": ["E01"], "reason": "Same-disk backup, no restore test."},
    "operations": {"points": 0, "evidence": ["E01"], "reason": "No rollback path."},
    "performance": {"points": 0, "evidence": [], "reason": "No data."},
    "impact": {"points": 0, "evidence": [], "reason": "No data."},
    "cost": {"points": 0, "evidence": [], "reason": "Inferred only."},
    "testability": {"points": 1, "evidence": ["E01"], "reason": "Inspectable claims, no tests."}
  },
  "reported_decision": "REJECT"
}
```
</details>

**참고:**
- `design_runs`와 `audit.run_id`는 런타임이 발급한 UUID가 아닙니다. 기록용으로 붙인 참조 라벨입니다.
- 감사자는 읽기 전용 도구만 쓸 수 있어 해시를 직접 계산하지 못했습니다. 대신 파일 내용이 일치하는지 확인했습니다. 해시는 검증기가 후보 파일 기준으로 다시 확인했습니다.

**확인이 필요한 질문:** 요구하는 RPO, 데이터 크기, 실행 환경(클라우드인지 on-prem인지, 배포판과 버전), PG 16의 정확한 minor 버전을 알려주세요.
