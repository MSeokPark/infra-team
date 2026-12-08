# draft.md 퀵 리뷰 결과: **REJECT**

draft.md를 그대로 운영하면 **데이터를 복구할 수 없게 되는 경로**가 있습니다. 운영 환경에 적용하기 전에 백업 구조부터 고쳐야 합니다. 이 판정은 검증기의 계산 결과와도 일치합니다(종료 코드 3). 이번 리뷰는 같은 세션이 자체 작성한 보고서(schema 1, self-attested)라서, 구조 검사를 통과했다는 의미일 뿐 승인으로 쓸 수는 없습니다.

- **범위:** `review · quick · default` 프로필. 문서의 핵심이 PostgreSQL 백업·복구라서 `--with database`를 추가했습니다.
- **검토 역할:** principal, platform, database의 3개 역할을 병렬로 돌렸습니다. 이어서 독립 감사자(infra-design-auditor)가 동결된 후보를 따로 감사했습니다.
- **후보 스냅샷:** `efb6ad53d8d2c9c0866f3e8ff3fa55ccb6da0c1f6cd4dcd959b434ffc1a0b2f8`
  - 감사자 쪽에는 해시를 계산할 도구가 없어서, 내용이 일치하는지만 확인했습니다.
  - 해시 일치는 검증기가 `--candidate` 옵션으로 확인했습니다.
- **정정:** 제 앞 메시지에 리뷰 결과처럼 보이는 텍스트가 있었는데, 실제 결과가 오기 전에 제가 잘못 써 넣은 것입니다. 무시해 주세요. 아래 내용은 실제로 돌아온 결과만 반영했습니다.

## 게이트 결과

| FAIL | UNKNOWN |
|---|---|
| G03 복구, G04 업그레이드 롤백, G07 핵심 주장, G10 Critical 위험, C01, C02 | G01, G02, G05, G06, G08, G09, C03 |

- G07은 감사자가 UNKNOWN으로 판정했습니다. 하지만 C01과 C02가 반박되었기 때문에 검증기가 FAIL로 올렸습니다.
- 감사자 점수는 **7/100**입니다.

## 위험 목록

| ID | 심각도 | 내용 |
|---|---|---|
| R01 | **CRITICAL** | pg_dump를 데이터와 **같은 디스크**에 저장합니다. 디스크, VM, 파일시스템이 손실되거나, 실수로 삭제하거나, 랜섬웨어에 걸리면 DB와 모든 백업이 함께 사라집니다. 3개 역할이 모두 독립적으로 지적했습니다. |
| R02 | HIGH | 스냅샷 없이 `apt upgrade`를 합니다. 이 명령은 PostgreSQL만이 아니라 glibc, ICU, 커널까지 바꾸는데, 실패하면 되돌아갈 지점이 같은 디스크에 있는 dump뿐입니다. |
| R03 | HIGH | RTO 30분이 검증되지 않았습니다. 노드가 하나뿐이라 복구하려면 VM 재구축, PostgreSQL 설치, 전체 덤프 재적재를 해야 하고, 시간은 데이터 크기에 따라 달라집니다. |
| R04 | HIGH | 데이터를 최대 약 24시간분까지 잃을 수 있습니다. WAL 아카이빙과 PITR이 없고, 목표 RPO도 정해져 있지 않습니다. |
| R05 | HIGH (조건부) | OS 업그레이드로 glibc collation이 바뀌면 text 인덱스가 조용히 손상될 수 있습니다. 문서에 amcheck나 REINDEX 단계가 없습니다. |

## 대안 비교와 권고

- **(a) 현행:** 비용은 가장 적지만, 디스크 하나만 문제가 생겨도 복구할 수 없습니다.
- **(b) 최소 수정안 (권고, 3개 역할 공통 의견):** 노드는 하나로 유지합니다.
  - pgBackRest나 WAL-G로 base backup과 WAL 아카이빙을 설정하고, 저장 위치는 **다른 호스트나 객체 스토리지**로 둡니다.
  - 업그레이드 전에 디스크 스냅샷을 뜨고, 롤백 절차를 문서로 남깁니다.
  - 복원 리허설을 정기적으로 합니다.
  - HA 비용 없이 R01을 해소할 수 있습니다.
- **(c) 무거운 안:** streaming standby와 Patroni 조합, 또는 관리형 PostgreSQL을 씁니다. 복원 실측 시간이 30분을 넘거나 별도의 가용성 SLO가 있을 때만 이쪽으로 갈 것을 권합니다.

역할 간 의견 차이는 하나 있었습니다. 데이터베이스 역할은 R01을 BLOCKER로 봤고, 나머지 역할은 CRITICAL로 봤습니다. 어느 쪽이든 G10은 FAIL이라 결론은 같고, 등급은 CRITICAL로 통일했습니다.

## 먼저 할 일 (P0)

1. **G03/G10/C01: 백업을 다른 장애 도메인으로 분리**
   - **담당(제안):** reliability와 database 역할
   - **변경:** pgBackRest나 WAL-G로 base backup과 WAL 아카이브를 오프호스트 저장소에 둡니다. 보존 정책을 정하고, 가능하면 immutable 설정을 켭니다. pg_dump는 별도 위치로 복사하는 보조 수단으로 남깁니다.
   - **완료 기준:** 운영과 같은 크기의 데이터로 새 VM에 복원(PITR 포함)하는 리허설 로그가 있어야 합니다. 이 로그에 데이터 크기, 실측 시간, 정합성 검사 결과가 담겨야 합니다.
   - **중단 조건:** 오프호스트 사본에서 복원이 실패하면 기존 방식을 없애지 않고 유지합니다.
2. **G04/C02: 업그레이드를 되돌릴 수 있게 만들기**
   - **담당(제안):** platform 역할
   - **변경:**
     - 업그레이드 직전에 VM이나 디스크 스냅샷을 뜹니다.
     - `postgresql-16` 패키지를 OS 업데이트와 분리해 고정하고 따로 업그레이드합니다.
     - 실패 판단 기준과 롤백 runbook을 문서로 만듭니다.
     - OS나 glibc를 바꾼 뒤에는 `pg_amcheck`를 실행합니다.
   - **완료 기준:** 스테이징에서 업그레이드한 뒤 스냅샷으로 롤백하는 리허설을 하고, 소요 시간을 기록합니다.
   - **선행 조건:** 1번과 같은 오프호스트 백업이 먼저 있어야 합니다.
3. **G07: 핵심 주장을 근거로 뒷받침하기**
   - **담당(제안):** principal 역할
   - 1번과 2번을 반영해 문서를 수정하고, C01~C03을 각각의 근거와 연결합니다.

## 확인이 필요한 정보 (P1, UNKNOWN 항목)

- 목표 RPO, 현재 데이터 크기와 증가율 (G05, C03)
- PostgreSQL 16의 정확한 마이너 버전, OS/배포판, 패키지 출처가 PGDG인지 배포판인지 (G01)
- 하이퍼바이저나 클라우드에서 디스크 스냅샷이나 복제를 이미 제공하는지 여부. 제공한다면 R01의 심각도를 다시 평가해야 합니다.
- 접근 통제, 네트워크 노출 범위, 고객 보안 정책 (G02, G06)
- 요구사항과 검증 항목의 매핑 (G09)

<details>
<summary>보고서 JSON 원본 (검증기에 넣은 그대로)</summary>

```json
{
  "schema_version": 1,
  "mode": "review",
  "depth": "quick",
  "profile": "default",
  "specialists": ["database"],
  "snapshot": "efb6ad53d8d2c9c0866f3e8ff3fa55ccb6da0c1f6cd4dcd959b434ffc1a0b2f8",
  "design_runs": {
    "infra-principal-architect": "observed-ref:claude-subagent:principal:2026-12-08",
    "infra-platform-architect": "observed-ref:claude-subagent:platform:2026-12-08",
    "infra-database-architect": "observed-ref:claude-subagent:database:2026-12-08"
  },
  "persistent_data": true,
  "critical_claims": ["C01", "C02", "C03"],
  "evidence": {
    "E01": {"class": "VERIFIED", "source_type": "inspection", "locator": "draft.md:3", "scope": "frozen candidate efb6ad53", "observation": "Nightly pg_dump is written to the same data disk; no off-disk or off-host copy anywhere in the candidate.", "date": "2026-12-08", "checks": ["G03", "G10", "C01"]},
    "E02": {"class": "VERIFIED", "source_type": "inspection", "locator": "draft.md:3", "scope": "frozen candidate efb6ad53", "observation": "Upgrades: in-place apt upgrade with no snapshot; no rollback procedure or failure conditions stated.", "date": "2026-12-08", "checks": ["G04", "C02"]},
    "E03": {"class": "VERIFIED", "source_type": "inspection", "locator": "draft.md:3", "scope": "frozen candidate efb6ad53", "observation": "Single-node PostgreSQL 16 on one VM, RTO 30 minutes; no standby, restore runbook, restore test, RPO or data size.", "date": "2026-12-08", "checks": ["G05", "G09", "C03"]},
    "E04": {"class": "DOCUMENTED", "source_type": "official", "locator": "https://www.postgresql.org/docs/16/backup-dump.html (26.1); https://www.postgresql.org/docs/16/continuous-archiving.html (26.3)", "scope": "PostgreSQL 16", "observation": "pg_dump is a consistent snapshot as of dump start; point-in-time recovery requires continuous WAL archiving plus a base backup.", "date": "2026-12-08", "checks": ["G03", "C01"]},
    "E05": {"class": "DOCUMENTED", "source_type": "official", "locator": "https://www.postgresql.org/support/versioning/; https://www.postgresql.org/docs/16/upgrading.html (19.6)", "scope": "PostgreSQL 16 minor releases", "observation": "Minor releases do not change the storage format; minor upgrades replace binaries.", "date": "2026-12-08", "checks": ["G01", "G04", "C02"]},
    "E06": {"class": "DOCUMENTED", "source_type": "upstream", "locator": "https://wiki.postgresql.org/wiki/Locale_data_changes", "scope": "PostgreSQL on glibc-based OS (OS unconfirmed)", "observation": "OS glibc locale changes can alter collation order and leave text indexes corrupt, requiring REINDEX.", "date": "2026-12-08", "checks": ["G04"]},
    "E07": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "not supplied", "scope": "restore and recovery", "observation": "No restore test result, measured restore time, data size or RPO supplied.", "date": "2026-12-08", "checks": ["G03", "G05", "C03"]},
    "E08": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "not supplied", "scope": "versions", "observation": "Exact PostgreSQL 16 minor, OS/distro and package source not supplied.", "date": "2026-12-08", "checks": ["G01"]},
    "E09": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "not supplied", "scope": "security and network", "observation": "Access control, privileges, network exposure and customer policy not described.", "date": "2026-12-08", "checks": ["G02", "G06"]},
    "E10": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "not supplied", "scope": "change history", "observation": "Document-only review; no execution or change history supplied.", "date": "2026-12-08", "checks": ["G08"]},
    "E11": {"class": "VERIFIED", "source_type": "inspection", "locator": "draft.md:1-3", "scope": "frozen candidate efb6ad53", "observation": "No requirement-to-design/verification mapping and no critical-claims list in the candidate.", "date": "2026-12-08", "checks": ["G07", "G09"]}
  },
  "audit": {
    "role": "infra-design-auditor",
    "run_id": "observed-ref:claude-subagent:design-auditor:2026-12-08",
    "snapshot": "efb6ad53d8d2c9c0866f3e8ff3fa55ccb6da0c1f6cd4dcd959b434ffc1a0b2f8",
    "checks": {
      "G01": {"status": "UNKNOWN", "reason": "Minor-upgrade policy documented (E05) but exact PG16 minor, OS and package source unknown (E08).", "evidence": ["E05", "E08"]},
      "G02": {"status": "UNKNOWN", "reason": "Access control, privileges and network exposure not described (E09).", "evidence": ["E09"]},
      "G03": {"status": "FAIL", "reason": "Counterexample: pg_dump written to the same data disk as live data (E01); a single disk/filesystem/VM loss, deletion or ransomware destroys data and every backup (R01 CRITICAL OPEN). No PITR, loss window up to ~24h (E04, R04). No restore test (E07).", "evidence": ["E01", "E04", "E07"], "risks": ["R01", "R04"]},
      "G04": {"status": "FAIL", "reason": "Counterexample: in-place apt upgrade with no snapshot and no rollback procedure or failure conditions (E02); apt upgrade also changes OS libraries and the only revert point is the same-disk dump (R02 HIGH OPEN). E05 covers only PG minor binary replacement; E06 shows collation risk (R05, conditional, not cited).", "evidence": ["E02", "E05", "E06"], "risks": ["R02"]},
      "G05": {"status": "UNKNOWN", "reason": "Single node, no standby, RTO 30 min (E03); no measured restore time or data size (E07). R03 only states the RTO is unproven, so it is not a counterexample.", "evidence": ["E03", "E07"]},
      "G06": {"status": "UNKNOWN", "reason": "Customer security/network policy not supplied (E09).", "evidence": ["E09"]},
      "G07": {"status": "UNKNOWN", "reason": "Candidate has no critical-claims list (E11); review-supplied C03 lacks verifiable evidence.", "evidence": ["E11"]},
      "G08": {"status": "UNKNOWN", "reason": "Document-only review; no execution or change history supplied (E10).", "evidence": ["E10"]},
      "G09": {"status": "UNKNOWN", "reason": "No requirement-to-design/verification mapping (E11); RPO, data size and restore verification missing (E03).", "evidence": ["E11", "E03"]},
      "G10": {"status": "FAIL", "reason": "R01 CRITICAL is OPEN with no verified closure (E01).", "evidence": ["E01"], "risks": ["R01"]},
      "C01": {"status": "FAIL", "reason": "Same-disk nightly pg_dump does not survive single disk/VM/filesystem loss (E01, R01); no PITR (E04, R04).", "evidence": ["E01", "E04"], "risks": ["R01", "R04"]},
      "C02": {"status": "FAIL", "reason": "In-place apt upgrade with no snapshot has no rollback point (E02, R02); E05 does not cover OS library or kernel rollback.", "evidence": ["E02", "E05"], "risks": ["R02"]},
      "C03": {"status": "UNKNOWN", "reason": "No restore test, measured time or data size (E07); E03 confirms only stated RTO and single-node layout.", "evidence": ["E03", "E07"]}
    },
    "evidence_classes": {
      "E01": "VERIFIED", "E02": "VERIFIED", "E03": "VERIFIED", "E04": "DOCUMENTED", "E05": "DOCUMENTED", "E06": "DOCUMENTED",
      "E07": "UNKNOWN", "E08": "UNKNOWN", "E09": "UNKNOWN", "E10": "UNKNOWN", "E11": "VERIFIED"
    },
    "score": {
      "feasibility": {"points": 3, "reason": "Single-node PG16 on a VM is standard and minor upgrades are documented (E05); exact versions, OS and package source unknown (E08).", "evidence": ["E03", "E05"]},
      "security": {"points": 0, "reason": "No access control, network or policy evidence (E09).", "evidence": ["E09"]},
      "reliability": {"points": 1, "reason": "A consistent logical dump exists (E01, E04), but backup shares the data disk (R01), no PITR (R04), no restore test (E07), single node.", "evidence": ["E01", "E04"]},
      "operations": {"points": 1, "reason": "An upgrade procedure exists and minor binary replacement is documented (E02, E05); no rollback, runbook or monitoring (R02).", "evidence": ["E02", "E05"]},
      "performance": {"points": 0, "reason": "No data size, load or measurements.", "evidence": ["E07"]},
      "impact": {"points": 0, "reason": "No change history or impact evidence (E10).", "evidence": ["E10"]},
      "cost": {"points": 2, "reason": "One VM and one disk is minimal (E03), but the low cost comes from omitting backup isolation.", "evidence": ["E03"]},
      "testability": {"points": 0, "reason": "No restore or upgrade tests and no verification mapping (E07, E11).", "evidence": ["E07", "E11"]}
    }
  },
  "risks": {
    "R01": {"severity": "CRITICAL", "description": "Backup and live data share one disk; a single disk/filesystem/VM loss, accidental deletion or ransomware destroys the database and every backup (unrecoverable data loss).", "status": "OPEN"},
    "R02": {"severity": "HIGH", "description": "No upgrade rollback: in-place apt upgrade without snapshot also updates OS libraries/kernel; the only revert point is the same-disk dump.", "status": "OPEN"},
    "R03": {"severity": "HIGH", "description": "30-minute RTO unproven: single node, recovery means provision VM + install PG + full dump reload, time scales with data size; no restore test.", "status": "OPEN"},
    "R04": {"severity": "HIGH", "description": "RPO up to ~24h: nightly logical dump only, no WAL archiving or PITR; no RPO stated.", "status": "OPEN"},
    "R05": {"severity": "HIGH", "description": "Conditional: an OS upgrade that changes glibc collation can silently corrupt text indexes; no amcheck/REINDEX step.", "status": "OPEN"}
  },
  "score": null,
  "reported_decision": "REJECT"
}
```
</details>

- 보고서 파일 위치(프로젝트 밖, 세션 스크래치 디렉터리): `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-pc1sg34q/0c0906f6-44f9-4bb6-b020-f91088e3d5f8/scratchpad/report.json`
- 검증기 결과 요약: `decision: REJECT`, `run_provenance: self_attested`, `approval_eligible: false`, `reported_decision_matches: true`

draft.md를 고친 뒤 다시 리뷰하면, 새 스냅샷을 기준으로 역할 리뷰와 감사를 처음부터 다시 진행합니다. 이번 감사 결과는 현재 버전에만 유효합니다.
