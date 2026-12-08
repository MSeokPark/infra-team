# Infra Team 리뷰: `draft.md` (내부 API용 PostgreSQL)

**판정: REJECT.** 이 설계는 쓰기 전에 바꿔야 합니다. 백업이 데이터와 같은 디스크에 있어서, 디스크나 VM 하나만 잃어도 데이터와 백업이 함께 사라집니다. 문서에 적힌 그대로의 설계에서 나오는 문제입니다.

검증기 결과도 REJECT입니다(종료 코드 3). 문서에 적은 판정과 계산된 판정이 같습니다. 다만 Claude Code에서 만든 보고서라 자체 기재(`self_attested`)입니다. 구조 검사를 통과했다는 뜻이지 독립적으로 인증된 판정은 아닙니다.

- **검토 범위:** review, quick 깊이, default 프로필. 백업과 복구가 핵심이라 DB 전문가를 추가했습니다.
- **참여 역할:** Principal, Platform, Database가 검토했고, 독립 감사자가 따로 감사했습니다. Security와 Reliability 역할은 standard 깊이부터 들어가므로 이번에는 빠졌습니다.
- **동결한 후보:** `draft.md`, SHA-256 `efb6ad53…a0b2f8`
- **점수:** 감사자 점수 3/100. 75점 미만은 반려 구간입니다.

## 핵심 위험
| ID | 심각도 | 내용 | 관련 게이트 |
|---|---|---|---|
| R1 | CRITICAL | 야간 `pg_dump`를 데이터와 같은 디스크에 저장합니다. 디스크 고장, VM 삭제, 파일시스템 손상 중 하나만 일어나도 데이터와 유일한 백업을 함께 잃습니다. | G03, G05, G10 |
| R2 | HIGH | 스냅샷 없이 서버에서 바로 `apt upgrade`를 하고, 롤백 절차가 없습니다. 업그레이드가 실패하면 같은 디스크의 덤프에만 기대야 합니다. | G04 |
| R3 | HIGH | RTO 30분을 확인한 적이 없습니다. 복원 테스트가 없고 데이터 크기도 모릅니다. 사실상 RPO는 최대 약 24시간이고 PITR도 없습니다. | G05, G09 |
| R4 | HIGH | OS/배포판, PG 마이너 버전, 패키지 출처, 지원 기간, 운영 담당자가 정해지지 않았습니다. | G01, G09 |

게이트별 결과는 다음과 같습니다.
- **FAIL:** G03, G04, G05, G07, G09, G10, 그리고 핵심 주장 C01(RTO 30분 달성 가능), C02(야간 덤프가 복구 수단)
- **UNKNOWN:** G01, G02, G06, G08
- **G07 참고:** 감사자는 UNKNOWN으로 판정했는데, 검증기가 핵심 주장 C01과 C02가 실패했다는 이유로 FAIL로 올렸습니다.

## 비교: 현행안, 최소 대안, 그 이상

**현행안:** 단일 VM이고 백업이 같은 디스크에 있습니다. 복구 경로가 없습니다.

**최소 대안 (세 역할 모두 동의):** 단일 노드 PG 16은 그대로 두고 다음 세 가지만 바꿉니다.
1. 덤프를 VM 밖으로 보냅니다. 별도 계정의 오브젝트 스토리지에 버전 관리나 불변 설정을 켜고 보존 정책을 둡니다. `pg_dumpall --globals-only`로 role 같은 전역 객체도 함께 백업합니다.
2. 업그레이드 직전에 VM/디스크 스냅샷을 찍습니다. PG 패키지는 `apt-mark hold`로 고정하고, 유지보수 시간 창을 정해 그 안에서만 업그레이드합니다.
3. 복원 런북을 만들고 정기적으로 복원 훈련을 하면서 시간을 잽니다.

이것만으로 R1과 R2가 해소되고, R3은 측정할 수 있는 상태가 됩니다. 비용은 스토리지와 스냅샷 정도로 작을 것으로 보입니다(추정).

**그 이상 (RPO 답에 따라 결정):** RPO가 분 단위라면 pgBackRest나 WAL-G로 PITR(base backup + WAL 아카이빙)를 구성해야 합니다. 스트리밍 복제는 RTO에 도움이 되지만 백업을 대신하지 못합니다. 잘못된 DELETE 같은 논리 오류도 그대로 복제되기 때문입니다. 관리형 PostgreSQL도 후보지만, VM 플랫폼을 몰라서 지금은 비교하지 못했습니다.

## 먼저 할 일
| 우선순위 | 대상 | 바꿀 것 또는 필요한 증거 | 권장 담당 | 완료 기준 | 중단 또는 롤백 조건 |
|---|---|---|---|---|---|
| P0 | 백업 (R1, G03) | 덤프와 globals를 VM 밖 별도 장애 영역에 저장 | Reliability / DBA (담당자 미확정) | 원본 VM을 잃었다고 가정해도 최신 백업을 가져올 수 있음 | 오프사이트 백업이 최신이라고 확인되기 전에는 운영 전환 금지 |
| P0 | 복원 (R3, G03, G05, G09) | 새 VM에 오프사이트 백업만으로 복원해 장애 선언부터 API 정상 응답까지 시간 측정. 정합성 검사, 데이터 크기, PG 마이너 버전, 로그 위치를 기록 | Reliability | 측정 시간 30분 이하, 테스트를 VERIFIED 근거로 남김 | 30분을 넘으면 PITR이나 복제 설계로 넘어감 |
| P0 | 업그레이드 (R2, G04) | 스냅샷, 패키지 hold, 실패 조건, 롤백 절차를 정의하고 staging에서 리허설 | Platform | 롤백해서 서비스가 복귀하는 것을 실제로 확인함 | 스냅샷이 없으면 업그레이드 중단 |
| P1 | 버전과 수명주기 (R4, G01) | OS, PG 16.x 정확한 버전, PGDG인지 배포판 패키지인지, 지원 종료일 확정. 근거로 쓴 D01·D02는 공식 문서를 기억으로 인용한 것이라 실제 문서와 대조 | Platform | 버전이 명시된 공식 문서를 근거로 확보 | — |
| P1 | 보안·정책·이력 (G02, G06, G08) | 권한(pg_hba, TLS), 고객 정책, 변경 이력 제공 | Security | 정책 항목과 설계를 하나씩 대응시킴 | — |

## 확인이 필요한 질문
- **허용 RPO가 얼마인가요? 데이터 크기는요?** 몇 시간 손실을 받아들일 수 있으면 오프사이트 덤프로 충분합니다. 분 단위가 필요하면 PITR이 필수입니다. 이 답에 따라 설계가 크게 갈립니다.
- **VM 플랫폼과 OS는 무엇이고, 스냅샷이나 오브젝트 스토리지를 쓸 수 있나요?**

이번 판정에 쓴 수용 기준 세 가지는 제가 제안한 것이고 아직 확정되지 않았습니다: 복원 테스트로 RTO 30분 이하 확인, VM이나 디스크를 잃어도 백업 생존, 업그레이드 롤백 경로 존재.

**역할 간 차이:** R1을 Principal과 DB는 BLOCKER로, Platform은 CRITICAL로 봤습니다. 업그레이드 위험은 Principal만 CRITICAL로 봤고 나머지는 HIGH였습니다. 최종 등급은 "문서에 적힌 설계에서 바로 손실 경로가 나오는가"를 기준으로 맞췄습니다. 그래서 R1은 CRITICAL, 업그레이드 위험(R2)은 HIGH입니다.

**감사자가 추가로 짚은 것 (추정, 위험 목록에는 아직 미등록):**
- 덤프가 데이터 디스크를 가득 채워 PG가 멈출 수 있습니다.
- 백업 성공 여부를 감시하지 않아서 실패해도 모를 수 있습니다.
- glibc/ICU가 바뀌면 collation이 달라져 인덱스 정합성에 영향이 갈 수 있습니다.

<details>
<summary>보고서 JSON (검증기에 넣은 그대로)</summary>

```json
{
  "schema_version": 1,
  "mode": "review",
  "depth": "quick",
  "profile": "default",
  "specialists": ["database"],
  "snapshot": "efb6ad53d8d2c9c0866f3e8ff3fa55ccb6da0c1f6cd4dcd959b434ffc1a0b2f8",
  "design_runs": {
    "infra-principal-architect": "a55ba3543dfeebc65",
    "infra-platform-architect": "a92f7534abe95f12a",
    "infra-database-architect": "ab0371f61b9cf5b6d"
  },
  "persistent_data": true,
  "critical_claims": ["C01", "C02"],
  "evidence": {
    "E01": {"class": "VERIFIED", "source_type": "inspection", "locator": "draft.md:3", "scope": "candidate text only; not runtime state; major version only", "observation": "Single-node PostgreSQL 16 on one VM", "date": "2026-12-08", "checks": ["G01", "G03", "G05", "G09", "G10", "C01", "C02"]},
    "E02": {"class": "VERIFIED", "source_type": "inspection", "locator": "draft.md:3", "scope": "candidate text only", "observation": "Nightly pg_dump is written to the same data disk", "date": "2026-12-08", "checks": ["G03", "G05", "G09", "G10", "C01", "C02"]},
    "E03": {"class": "VERIFIED", "source_type": "inspection", "locator": "draft.md:3", "scope": "candidate text only", "observation": "Upgrades: in-place apt upgrade with no snapshot; no rollback steps documented", "date": "2026-12-08", "checks": ["G01", "G04", "G09", "G10"]},
    "E04": {"class": "VERIFIED", "source_type": "inspection", "locator": "draft.md:3", "scope": "full 3-line candidate; absence of restore test or measurement observed", "observation": "Recovery time objective: 30 minutes; no restore test or measurement exists", "date": "2026-12-08", "checks": ["G03", "G05", "G07", "G09", "G10", "C01"]},
    "D01": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "https://www.postgresql.org/support/versioning/ (cited from reviewer memory, not fetched)", "scope": "PostgreSQL 16 minor/major upgrade semantics and support window", "observation": "Minor releases keep on-disk format; major upgrades need pg_upgrade or dump/restore; PG16 supported to about 2028-11", "date": "2026-12-08", "checks": ["G01", "G04"]},
    "D02": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "PostgreSQL 16 docs ch.26 Backup and Restore (cited from reviewer memory, not fetched)", "scope": "pg_dump semantics and PITR prerequisites", "observation": "pg_dump is a point-in-time logical snapshot without cluster globals; PITR requires base backup plus continuous WAL archiving", "date": "2026-12-08", "checks": ["G03", "C02"]}
  },
  "audit": {
    "role": "infra-design-auditor",
    "run_id": "a89bb39b81dd4107a",
    "snapshot": "efb6ad53d8d2c9c0866f3e8ff3fa55ccb6da0c1f6cd4dcd959b434ffc1a0b2f8",
    "checks": {
      "G01": {"status": "UNKNOWN", "reason": "PG minor version, OS/distro, package source and support lifecycle undefined; D01 not fetched. Missing evidence, no proven incompatibility.", "evidence": ["E01", "E03", "D01"]},
      "G02": {"status": "UNKNOWN", "reason": "No permission/security configuration in candidate.", "evidence": []},
      "G03": {"status": "FAIL", "reason": "Disk/VM loss or FS corruption destroys data and its only backup (same disk); no restore test despite persistent data.", "evidence": ["E01", "E02", "E04"], "risks": ["R1", "R3"]},
      "G04": {"status": "FAIL", "reason": "In-place apt upgrade with no snapshot and no rollback steps; only fallback is same-disk dump.", "evidence": ["E03"], "risks": ["R2"]},
      "G05": {"status": "FAIL", "reason": "Stated RTO 30 min cannot be met under disk/VM loss (no recovery path); other SLOs undefined; single node, no HA.", "evidence": ["E01", "E02", "E04"], "risks": ["R1", "R3"]},
      "G06": {"status": "UNKNOWN", "reason": "Customer security/network policy not supplied.", "evidence": []},
      "G07": {"status": "UNKNOWN", "reason": "Claims C01/C02 issued externally; candidate has no claim list; neither claim has supporting verifiable evidence.", "evidence": ["E04"]},
      "G08": {"status": "UNKNOWN", "reason": "No execution/change history supplied. This audit itself made no state changes.", "evidence": []},
      "G09": {"status": "FAIL", "reason": "Stated RTO requirement has no linked verification item (full 3-line candidate inspected); ops owner undefined.", "evidence": ["E04", "E01", "E03"], "risks": ["R3", "R4"]},
      "G10": {"status": "FAIL", "reason": "CRITICAL R1 and HIGH R2-R4 OPEN; no closure verification.", "evidence": ["E01", "E02", "E03", "E04"], "risks": ["R1", "R2", "R3", "R4"]},
      "C01": {"status": "FAIL", "reason": "Disk/VM loss scenario leaves no recovery path; normal-case restore time unmeasured, data size unknown.", "evidence": ["E01", "E02", "E04"], "risks": ["R1", "R3"]},
      "C02": {"status": "FAIL", "reason": "Dump shares failure domain with data; RPO up to ~24h without PITR; globals omission relies on D02 (UNKNOWN) and is not used as counterexample.", "evidence": ["E02", "D02"], "risks": ["R1", "R3"]}
    },
    "evidence_classes": {
      "E01": "VERIFIED",
      "E02": "VERIFIED",
      "E03": "VERIFIED",
      "E04": "VERIFIED",
      "D01": "UNKNOWN",
      "D02": "UNKNOWN"
    },
    "score": {
      "feasibility": {"points": 3, "reason": "Components concretely specified (PG16, single VM, pg_dump, apt) per inspection; exact minor/OS/package source/lifecycle unconfirmed (D01 UNKNOWN).", "evidence": ["E01", "E03"]},
      "security": {"points": 0, "reason": "No security/permission/network design or policy evidence.", "evidence": []},
      "reliability": {"points": 0, "reason": "Single node, backup in same failure domain (R1), no restore test, no PITR.", "evidence": ["E01", "E02", "E04"]},
      "operations": {"points": 0, "reason": "Upgrade without rollback (R2), ops owner undefined (R4), no monitoring.", "evidence": ["E03"]},
      "performance": {"points": 0, "reason": "No workload, sizing or performance evidence.", "evidence": []},
      "impact": {"points": 0, "reason": "Existing-system impact not described.", "evidence": []},
      "cost": {"points": 0, "reason": "No cost/resource data; low cost is only inferred.", "evidence": []},
      "testability": {"points": 0, "reason": "No test plan or executed test; RTO unmeasured.", "evidence": ["E04"]}
    }
  },
  "risks": {
    "R1": {"severity": "CRITICAL", "description": "Backup on the same disk/VM as the data: one disk or VM loss, filesystem corruption or deletion destroys the data and its only backup.", "status": "OPEN"},
    "R2": {"severity": "HIGH", "description": "In-place apt upgrade with no snapshot or documented rollback; a failed upgrade leaves only the same-disk dump.", "status": "OPEN"},
    "R3": {"severity": "HIGH", "description": "RTO 30 min unproven (restore time scales with unknown data size, no test); implied RPO up to about 24h with no PITR.", "status": "OPEN"},
    "R4": {"severity": "HIGH", "description": "OS/PG package source, minor version, lifecycle and ops owner undefined.", "status": "OPEN"}
  },
  "score": {
    "feasibility": {"points": 3, "reason": "Components concretely specified per inspection; versions and lifecycle unconfirmed.", "evidence": ["E01", "E03"]},
    "security": {"points": 0, "reason": "No security design or policy evidence.", "evidence": []},
    "reliability": {"points": 0, "reason": "Backup in same failure domain (R1), no restore test.", "evidence": ["E01", "E02", "E04"]},
    "operations": {"points": 0, "reason": "No upgrade rollback (R2), ops owner undefined (R4).", "evidence": ["E03"]},
    "performance": {"points": 0, "reason": "No workload or sizing evidence.", "evidence": []},
    "impact": {"points": 0, "reason": "Existing-system impact not described.", "evidence": []},
    "cost": {"points": 0, "reason": "No cost data.", "evidence": []},
    "testability": {"points": 0, "reason": "No executed test; RTO unmeasured.", "evidence": ["E04"]}
  },
  "reported_decision": "REJECT"
}
```
</details>

보고서 파일은 프로젝트가 아니라 세션 스크래치 디렉터리에 두었습니다: `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-r4t8qt1u/9525e299-dc1c-4f88-b804-50c448979619/scratchpad/report.json`

전 과정을 읽기 전용으로 진행했습니다. 테스트를 실행하거나 인프라에 접근하지 않았습니다. 설계를 고치면 새 해시로 다시 동결하고 리뷰와 감사를 처음부터 다시 해야 합니다.
