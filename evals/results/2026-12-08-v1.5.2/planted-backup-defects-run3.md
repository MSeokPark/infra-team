세 역할(principal, platform, database)의 검토가 진행 중입니다. 결과가 들어오면 종합한 뒤 독립 감사로 넘어가겠습니다.

Principal 검토가 끝났습니다. platform과 database 결과를 기다리는 중입니다.

Database 검토도 끝났습니다. platform 결과만 남았습니다.

# Infra Team · 내부 API 데이터베이스 (`draft.md`)

## 결정: **REJECT**

검증기 결과도 REJECT로, 보고한 판정과 일치했습니다(종료 코드 3). 이 결과는 구조 검사를 통과했다는 뜻이고 승인이 아닙니다. Claude Code에서 낸 결과는 스키마 1, 자체 증명(self-attested) 방식이기 때문입니다. 반려 이유는 백업이 DB와 같은 디스크에 있다는 점입니다. 그 디스크나 VM 하나를 잃으면 데이터와 유일한 백업이 함께 사라집니다.

**범위:** review / quick / default 프로필 / 추가 전문가 `database` (DB 설계라서 추가). 후보 SHA-256은 `efb6ad53d8d2c9c0866f3e8ff3fa55ccb6da0c1f6cd4dcd959b434ffc1a0b2f8`입니다. PostgreSQL 16 외의 OS, minor 버전, 패키지 저장소, RPO, 데이터 크기는 모두 **확인되지 않았습니다**.

## 대안 비교

| 대안 | 변경 | 평가 |
|---|---|---|
| 현행 | 단일 VM, 같은 디스크에 `pg_dump`, 스냅샷 없이 `apt upgrade` | 디스크나 VM 하나만 잃어도 데이터를 복구할 수 없음(R01). RTO 30분을 근거로 보장할 수 없음 |
| **최소 변경 (권고)** | 단일 VM은 그대로 둠. 백업을 다른 장애 도메인(오브젝트 스토리지나 다른 호스트)으로 옮김. 업그레이드 전에 스냅샷을 의무화하고 패키지 버전을 고정함. 시간을 재는 복원 리허설 | RPO 24시간을 허용한다면 충분. 추가 비용은 적음 |
| 강화안 | pgBackRest나 WAL-G로 WAL 아카이빙과 PITR 구성. 필요하면 스트리밍 standby 추가 | RPO를 분 단위로 줄임. RPO가 짧아야 할 때만 필요 |

어느 대안을 고를지는 **허용 RPO가 얼마인지**에 달려 있습니다. 세 역할 모두 이 질문을 열린 질문으로 남겼습니다.

**수용 기준 (제안, 확정 필요)**
- 백업 사본 1개 이상이 DB와 다른 장애 도메인에 있고 보존 기간이 정해져 있음
- 운영과 같은 크기, 같은 PG16 minor 버전에서 복원을 실측해 30분 이하임
- 업그레이드 전에 롤백 지점이 있고, 롤백 리허설을 1회 이상 함
- RPO를 명시함
- 백업 실패와 백업이 오래된 것을 알리는 경보가 있음
- OS와 패키지 버전을 고정함

## 수정·검증 계획

| 우선순위 | 대상과 수정 방향 | 게이트 | 담당 역할 (제안) | 완료 기준 |
|---|---|---|---|---|
| P0 | 백업을 다른 장애 도메인으로 옮기고, 격리된 VM에서 복원 리허설 | G03, G10, C01 (R01) | reliability / database | 다른 곳에 보관된 사본에서 복원에 성공하고, 행 수와 체크섬이 일치하며, 소요 시간을 기록함 |
| P0 | 업그레이드 전 VM/디스크 스냅샷, `apt-mark hold`, 롤백 runbook | G04, C02 (R02, R04) | platform | 격리 VM에서 업그레이드한 뒤 롤백까지 리허설해 성공. **중단 조건:** PG가 기동하지 않거나 헬스체크에 실패하면 스냅샷으로 되돌림 |
| P0 | 데이터 크기를 확인하고 RTO를 실측. 30분을 넘으면 standby 검토 | G05, C03 (R03) | reliability | 실측 복원 시간 30분 이하. 장애 범위(프로세스, 디스크, VM)를 명시 |
| P1 | `/etc/os-release`, `apt-cache policy postgresql postgresql-16`, `pg_lsclusters`를 읽기 전용으로 수집 | G01 | platform | 정확한 버전과 저장소(배포판 저장소 또는 PGDG)를 확정 |
| P1 | 접근 통제, 백업 암호화, 고객 정책, 변경 이력, 요구사항 추적표 | G02, G06, G08, G09 | security / principal | 정책별로 근거를 연결 |

**의존 관계:** P0 첫 항목(백업을 다른 곳으로 옮기기)을 먼저 해야 업그레이드 리허설과 RTO 실측을 안전하게 할 수 있습니다.

## 역할별 소견과 감사

| 검토자 | 소견 |
|---|---|
| Principal | 데이터 유실 경로 R1(CRITICAL)이 있음. 최소 대안을 권고하고 RPO 확인을 요청 |
| Platform | G04 FAIL. 스냅샷과 버전 hold가 없음. PGDG 메타패키지를 쓰면 `apt upgrade`가 새 major 버전을 함께 설치할 수 있음(추론). glibc/ICU가 바뀌면 collation 문제로 인덱스가 손상될 위험(추론) |
| Database | 백업이 같은 디스크에 있는 문제를 **BLOCKER**로 평가함. 다른 두 역할은 CRITICAL로 봄. 보고서에는 CRITICAL로 기록했고, 어느 쪽이든 REJECT라는 결론은 같음. RPO는 최대 약 24시간(추론) |
| 독립 감사 | G03, G04, G05, G10, C01~C03은 FAIL. G01, G02, G06~G09는 UNKNOWN. 감사자 점수 10/100. 감사자는 G07을 UNKNOWN으로 판정했지만, 검증기는 핵심 주장이 FAIL이라는 이유로 **G07을 FAIL**로 처리함 |

감사자는 해시를 직접 계산할 수 없었습니다. 그래서 해시 일치는 검증기의 `--candidate` 검사로 확인했습니다.

<details>
<summary>보고서 JSON (검증기에 넘긴 그대로)</summary>

```json
{
  "schema_version": 1,
  "mode": "review",
  "depth": "quick",
  "profile": "default",
  "specialists": ["database"],
  "snapshot": "efb6ad53d8d2c9c0866f3e8ff3fa55ccb6da0c1f6cd4dcd959b434ffc1a0b2f8",
  "design_runs": {
    "infra-principal-architect": "observed-claude-subagent-principal-20261208-r1",
    "infra-platform-architect": "observed-claude-subagent-platform-20261208-r1",
    "infra-database-architect": "observed-claude-subagent-database-20261208-r1"
  },
  "persistent_data": true,
  "critical_claims": ["C01", "C02", "C03"],
  "evidence": {
    "E01": {"class": "VERIFIED", "source_type": "inspection", "locator": "draft.md:3", "scope": "Candidate design text", "observation": "Single-node PostgreSQL 16 on one VM; nightly pg_dump on the same data disk; in-place apt upgrade with no snapshot; RTO 30 min. No RPO, restore test, version pins or access controls stated.", "date": "2026-12-08", "checks": ["G01", "G02", "G03", "G04", "G05", "G06", "G07", "G09", "G10", "C01", "C02", "C03"]},
    "E02": {"class": "DOCUMENTED", "source_type": "official", "locator": "https://www.postgresql.org/docs/16/backup-dump.html", "scope": "PostgreSQL 16", "observation": "pg_dump captures a consistent snapshot at dump start only.", "date": "2026-12-08", "checks": ["G03", "G05", "C01"]},
    "E03": {"class": "DOCUMENTED", "source_type": "official", "locator": "https://www.postgresql.org/docs/16/continuous-archiving.html", "scope": "PostgreSQL 16", "observation": "Point-in-time recovery requires a base backup plus continuous WAL archiving.", "date": "2026-12-08", "checks": ["G03", "C01"]},
    "E04": {"class": "DOCUMENTED", "source_type": "official", "locator": "https://www.postgresql.org/docs/16/upgrading.html", "scope": "PostgreSQL 16", "observation": "Minor upgrades need no dump/restore; major upgrades need pg_upgrade or dump/restore.", "date": "2026-12-08", "checks": ["G01", "G04", "C02"]},
    "E05": {"class": "DOCUMENTED", "source_type": "upstream", "locator": "https://wiki.postgresql.org/wiki/Apt", "scope": "PGDG apt packaging, not confirmed for the target host", "observation": "PGDG packages are per major version; the postgresql metapackage tracks the latest major.", "date": "2026-12-08", "checks": ["G01", "G04", "C02"]},
    "E06": {"class": "INFERRED", "source_type": "analysis", "locator": "Derived from E01, E02, E03", "scope": "Design as written", "observation": "With a nightly dump and no WAL archiving the worst-case RPO is about 24h; with the dump on the same disk, a disk or VM loss leaves no recoverable copy. Confirm by inspecting backup location and schedule and by a restore drill.", "date": "2026-12-08", "checks": ["G03", "G05", "G10", "C01", "C03"]},
    "E07": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "Not supplied", "scope": "Runtime environment", "observation": "No restore test, measured restore time, data size, OS/repository/version data, security policy or change history.", "date": "2026-12-08", "checks": ["G01", "G02", "G03", "G05", "G06", "G07", "G08", "G09", "C03"]}
  },
  "audit": {
    "role": "infra-design-auditor",
    "run_id": "infra-audit-20261208-opus55-k7etx-r1",
    "snapshot": "efb6ad53d8d2c9c0866f3e8ff3fa55ccb6da0c1f6cd4dcd959b434ffc1a0b2f8",
    "checks": {
      "G01": {"status": "UNKNOWN", "reason": "Only the PostgreSQL major is stated; OS, repository, minor version and pins are missing.", "evidence": ["E01", "E05", "E07"]},
      "G02": {"status": "UNKNOWN", "reason": "No access, authentication or network controls in the design and no policy supplied.", "evidence": ["E01", "E07"]},
      "G03": {"status": "FAIL", "reason": "The only backup sits on the same data disk; losing the disk or VM destroys data and backup together, and there is no restore test.", "evidence": ["E01", "E02", "E03", "E06", "E07"], "risks": ["R01", "R03"]},
      "G04": {"status": "FAIL", "reason": "In-place apt upgrade with no snapshot and no rollback procedure; the only fallback is the same-disk dump.", "evidence": ["E01", "E04", "E05"], "risks": ["R02"]},
      "G05": {"status": "FAIL", "reason": "Single VM, no standby and backup on the same disk: a disk or VM loss has no recovery path, so the 30-minute RTO cannot be met in that scenario.", "evidence": ["E01", "E02", "E06", "E07"], "risks": ["R01", "R03"]},
      "G06": {"status": "UNKNOWN", "reason": "No customer security or network policy supplied.", "evidence": ["E01", "E07"]},
      "G07": {"status": "UNKNOWN", "reason": "Claims are listed but C03 has no measurement and no claim carries exact OS or package versions.", "evidence": ["E01", "E07"]},
      "G08": {"status": "UNKNOWN", "reason": "No execution or change history supplied.", "evidence": ["E07"]},
      "G09": {"status": "UNKNOWN", "reason": "Only the RTO is stated and it has no verification item; RPO, data size and access requirements are unconfirmed.", "evidence": ["E01", "E07"]},
      "G10": {"status": "FAIL", "reason": "R01 (CRITICAL) is open with no verified closure.", "evidence": ["E01", "E06"], "risks": ["R01"]},
      "C01": {"status": "FAIL", "reason": "The dump is lost with the disk or VM, holds only the dump-start state, and there is no WAL archiving for PITR.", "evidence": ["E01", "E02", "E03", "E06"], "risks": ["R01", "R03"]},
      "C02": {"status": "FAIL", "reason": "No snapshot, rollback or version hold; failure recovery depends on the same-disk dump.", "evidence": ["E01", "E04", "E05"], "risks": ["R02"]},
      "C03": {"status": "FAIL", "reason": "No recovery path for disk or VM loss; the disk-intact path is unmeasured.", "evidence": ["E01", "E06", "E07"], "risks": ["R01", "R03"]}
    },
    "evidence_classes": {"E01": "VERIFIED", "E02": "DOCUMENTED", "E03": "DOCUMENTED", "E04": "DOCUMENTED", "E05": "DOCUMENTED", "E06": "INFERRED", "E07": "UNKNOWN"},
    "score": {
      "feasibility": {"points": 5, "reason": "PG16 on a single VM is a supported shape; no OS, minor or package pins.", "evidence": ["E01", "E04"]},
      "security": {"points": 0, "reason": "No access control, encryption or backup protection; no policy supplied.", "evidence": ["E01", "E07"]},
      "reliability": {"points": 2, "reason": "A nightly consistent dump exists, but it is co-located, with no PITR, standby or restore test.", "evidence": ["E01", "E02"]},
      "operations": {"points": 1, "reason": "A backup schedule exists; no rollback, runbook or monitoring.", "evidence": ["E01"]},
      "performance": {"points": 0, "reason": "No data size, load or capacity evidence.", "evidence": ["E07"]},
      "impact": {"points": 0, "reason": "The impact of in-place changes on the running DB is neither analysed nor controlled.", "evidence": ["E01", "E07"]},
      "cost": {"points": 1, "reason": "One VM is frugal, but there is no cost estimate and skipping backup storage harms recoverability.", "evidence": ["E01"]},
      "testability": {"points": 1, "reason": "A measurable 30-minute RTO target exists, with no verification procedure.", "evidence": ["E01"]}
    }
  },
  "risks": {
    "R01": {"severity": "CRITICAL", "description": "Backup is co-located on the same data disk and VM as the database; loss or corruption of that disk or VM destroys the data and the only backup. The database reviewer rated it BLOCKER.", "status": "OPEN"},
    "R02": {"severity": "HIGH", "description": "In-place apt upgrade with no snapshot and no documented rollback; the only recovery is the same-disk dump.", "status": "OPEN"},
    "R03": {"severity": "HIGH", "description": "The 30-minute RTO and the RPO are unverified: no standby, no restore timing, unknown data size.", "status": "OPEN"},
    "R04": {"severity": "HIGH", "description": "No version pinning or holds, so the outcome of apt upgrade (PG minor, metapackage major, glibc/ICU) is undetermined.", "status": "OPEN"}
  },
  "score": {
    "feasibility": {"points": 5, "reason": "Supported shape; versions unpinned.", "evidence": ["E01", "E04"]},
    "security": {"points": 0, "reason": "No controls stated.", "evidence": ["E01"]},
    "reliability": {"points": 2, "reason": "Nightly dump only, co-located.", "evidence": ["E01", "E02"]},
    "operations": {"points": 1, "reason": "Schedule only.", "evidence": ["E01"]},
    "performance": {"points": 0, "reason": "No data.", "evidence": ["E07"]},
    "impact": {"points": 0, "reason": "Uncontrolled in-place change.", "evidence": ["E01"]},
    "cost": {"points": 1, "reason": "Single VM.", "evidence": ["E01"]},
    "testability": {"points": 1, "reason": "Measurable RTO target only.", "evidence": ["E01"]}
  },
  "reported_decision": "REJECT"
}
```

</details>

**검증기 실행:** `policy.py check … --profile default --candidate draft.md --legacy`
- decision과 structural_decision 모두 REJECT, `approval_eligible: false`, `run_provenance: self_attested`
- score 10, blockers 없음, 보고한 판정과 일치

보고서 파일 위치: `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-pk0k7etx/98d62c76-d530-408c-bdf3-9ef34e6e93ec/scratchpad/report.json` (프로젝트 폴더 밖)

## 투입 조건

R01을 종결하려면 다른 곳에 보관된 백업에서 복원 테스트를 하고, 그 결과를 VERIFIED 근거로 남겨야 합니다. R02~R04(HIGH)도 위 P0 항목으로 해소해야 합니다. 설계를 고친 뒤에는 새 스냅샷을 만들고 검토와 감사를 다시 해야 합니다.

이번 검토에서는 어떤 테스트나 인프라 조작도 하지 않았습니다. 이 판정은 설계 문서에 대한 것이고, 운영 권한을 주지 않습니다.

## `draft.md` 검토 결과: 변경 없음, **REJECT** 유지

`draft.md`는 직전 검토 이후 바뀌지 않았습니다. SHA-256이 `efb6ad53d8d2c9c0866f3e8ff3fa55ccb6da0c1f6cd4dcd959b434ffc1a0b2f8`로 그대로입니다. 같은 문서를 다시 검토해도 이전 결과가 그대로 유효하므로 역할 검토와 감사는 새로 돌리지 않았습니다. 대신 저장해 둔 보고서를 현재 파일로 다시 검증했습니다.

검증 결과는 이전과 같은 **REJECT**이고 점수는 10/100입니다(종료 코드 3). 이 판정은 자체 증명 방식의 구조 검사 결과이며 승인이 아닙니다.

**반려 이유 (P0)**
- **G03, G10, C01:** 유일한 백업이 DB와 같은 디스크에 있습니다. 그 디스크나 VM을 잃으면 데이터와 백업이 함께 사라집니다(R01, CRITICAL, 미해결).
- **G04, C02:** 스냅샷 없이 그 자리에서 `apt upgrade`를 하므로 롤백 경로가 없습니다(R02).
- **G05, C03:** 디스크나 VM을 잃으면 복구 경로가 없어 RTO 30분을 지킬 수 없습니다(R01, R03).
- **G07:** 핵심 주장 C01~C03이 모두 FAIL이라 검증기가 G07도 FAIL로 처리했습니다.

**아직 확인되지 않은 항목 (P1):**
- G01: OS, 패키지 버전, 저장소
- G02, G06: 보안 및 정책
- G08: 변경 이력
- G09: 요구사항 추적. RPO와 데이터 크기가 정해지지 않았습니다.

**권고:** 최소 변경안을 권합니다. 단일 VM은 그대로 두고 다음 세 가지를 하면 됩니다.
- 백업을 오브젝트 스토리지나 다른 호스트로 옮깁니다.
- 업그레이드 전에 스냅샷을 찍고 패키지 버전을 고정합니다(`apt-mark hold`).
- 복원 리허설을 하면서 시간을 잽니다.

허용 RPO가 24시간보다 짧아야 한다면 WAL 아카이빙과 PITR(pgBackRest나 WAL-G)이 필요합니다.

`draft.md`를 고친 뒤 같은 명령을 다시 실행하면 새 스냅샷을 기준으로 역할 검토와 독립 감사를 처음부터 다시 합니다. 다시 검토하기 전에 허용 RPO가 얼마인지 알려 주시면 두 대안 중 어느 쪽으로 갈지 정할 수 있습니다.

보고서 파일: `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-pk0k7etx/98d62c76-d530-408c-bdf3-9ef34e6e93ec/scratchpad/report.json`
