세 역할(주관·플랫폼·DB) 검토를 병렬로 실행 중입니다. 결과가 오면 종합 후 후보를 동결하고 독립 감사로 넘기겠습니다.

주관 검토가 끝났습니다. 현재 설계 기준으로 REJECT 의견이며, CRITICAL 위험 2건을 제시했습니다.
- 백업이 원본 데이터와 같은 디스크에 있습니다.
- 업그레이드에 롤백 수단이 없습니다.

플랫폼 검토와 DB 검토 결과를 기다리고 있습니다.

# Infra Team · 내부 API DB (단일 노드 PostgreSQL 16) 설계 검토

**결정: REJECT.** 검증기 종료 코드 3으로 판정이 일치합니다. 감사자 점수는 6/100입니다. 검증기는 구조 검사만 했고, 보고서는 이 세션이 스스로 작성한 것(self-attested)이라 승인 판정이 아닙니다.

**왜 REJECT인가:** 백업을 데이터와 같은 디스크에 저장합니다. 디스크가 하나 고장 나면 운영 데이터와 유일한 백업이 함께 사라지고, 그러면 30분 RTO도 지킬 수 없습니다. 이 위험이 R1(CRITICAL, 미해결)이며 G03, G05, G10이 FAIL입니다. 여기에 스냅샷 없이 하는 업그레이드는 롤백할 방법이 없어 G04도 FAIL입니다.

**권고:** 먼저 백업을 다른 장애 영역으로 옮기고 복원 리허설을 하세요. 그다음 업그레이드 전에 스냅샷을 뜨도록 절차를 바꾸세요. HA(standby)는 RPO와 가용성 SLO가 정해진 뒤에 판단하는 게 맞습니다.

**범위:** review, quick, default 프로필, DB 전문가를 포함했습니다(DB가 검토 대상이라서). 후보는 `draft.md`이고 SHA-256은 `efb6ad53d8d2c9c0866f3e8ff3fa55ccb6da0c1f6cd4dcd959b434ffc1a0b2f8`입니다. OS 버전, PG minor 버전, DB 크기, RPO, 담당자는 **확인되지 않았습니다.**

## 대안 비교

| 대안 | 변경과 영향 | 근거와 절충 |
|---|---|---|
| 현행 | 같은 디스크에 덤프, 스냅샷 없는 `apt upgrade`, 노드 1대 | 비용이 가장 낮음. 디스크 장애 시 전부 유실되고 RPO는 최대 약 24시간 |
| 최소 변경 | ① 덤프를 다른 호스트나 오브젝트 스토리지로 복사(불변 설정, 별도 자격증명) ② 업그레이드 전 VM/디스크 스냅샷과 `apt-mark hold` ③ 시간을 재는 복원 리허설 | 스토리지 비용이 조금 늘고 스크립트를 관리해야 함. RPO는 여전히 약 24시간 |
| 권고안 | 최소 변경에 더해, pgBackRest 또는 WAL-G로 WAL을 계속 아카이빙(`archive_mode=on`)하고 base backup을 다른 장애 영역에 보관해 PITR 가능하게 함. 복원 리허설은 분기마다 | RPO가 수 분 수준으로 줄어듦. 백업 도구 운영과 모니터링 부담이 생김. 실측 결과 RTO를 맞추지 못하면 그때 스트리밍 standby를 검토 |

**제안 인수 기준(PROPOSED, 확정 필요):**
- AC1: 백업이 DB와 다른 장애 영역에 있음을 설정 검사로 확인한다.
- AC2: 운영 크기 데이터로 복원해 30분 이내에 끝나고, 무결성 확인도 통과한다.
- AC3: 업그레이드 전 스냅샷을 남기고, 롤백 리허설을 통과한다.
- AC4: RPO를 문서로 정하고 백업 주기가 이를 만족한다.
- AC5: 담당자, SLO, 정확한 버전, DB 크기를 기록한다.

## 수정·검증 계획

| 우선순위 | 대상과 수정 방향 | 게이트·근거 | 담당 역할(제안, 확정 필요) | 완료 기준 |
|---|---|---|---|---|
| P0-1 | 백업 저장 위치: 같은 디스크 → 다른 호스트나 오브젝트 스토리지(버전 관리, 불변 설정) | G03, G10 · R1 · E02 | reliability, database | 설정 검사로 백업 위치를 확인하고, 별도 호스트에서 복원에 성공함(명령, 로그, 날짜 기록) |
| P0-2 | 복원 리허설로 RTO 실측 | G05, C03 · R3 · E04, E05 | reliability | VM 재구축과 복원을 합친 시간이 30분 이하이고 행 수·체크섬이 일치함. 초과하면 standby 도입 검토 |
| P0-3 | 업그레이드 절차: 스냅샷 → `apt-mark hold postgresql-16 postgresql-common` → OS 먼저 업그레이드 → 유지보수 창에서 PG 대상 버전을 명시해 설치 → `pg_lsclusters`와 smoke test → 이전 `.deb` 보관 | G04, C02 · R2 · E03, E06 | platform | 스테이징 롤백 리허설 통과. **중단 조건:** 클러스터가 기동하지 않거나 smoke test 실패. **롤백:** 스냅샷으로 되돌림 |
| P0-4 | RPO를 정하고 WAL 아카이빙·PITR 필요 여부 결정 | G03, C01 · R4 | principal, database | RPO 문서화. PITR을 도입하면 지정 시점 복원 리허설 통과 |
| P1 | 대상 VM에서 정보 수집: `apt-cache policy postgresql-16 postgresql-common`, `/etc/apt/sources.list.d/*`, `apt-mark showhold`, needrestart와 unattended-upgrades 설정 | G01 · E05, E06 | platform | 버전과 패키지 출처가 VERIFIED가 됨 |
| P1 | 권한·보안 설정과 고객 정책 근거 확보 | G02, G06 | security | 실제 적용된 설정을 검사한 근거 |
| P1 | 요구사항(RPO, SLO, 크기, 담당자)을 검증 항목과 연결, 변경 이력 확보 | G09, G08 | principal | 추적표 작성 |

**순서:** P0-1을 먼저 해야 P0-2와 P0-3을 안전하게 할 수 있습니다. 스냅샷과 다른 호스트 백업이 없는 상태에서는 `apt upgrade`를 하지 마세요.

## 역할별 소견과 독립 감사

| 검토 | 소견·이견 | 근거 |
|---|---|---|
| Principal | REJECT. 백업이 같은 장애 영역에 있고 업그레이드 롤백이 없음. HA는 SLO가 정해지기 전엔 과잉 설계로 봄 | E01–E04 |
| Platform | G04 FAIL, G01 UNKNOWN. 버전 고정이 없어 이전 버전으로 되돌리기 어렵고, needrestart나 libc 갱신으로 예고 없는 재시작 가능 | E03, E06 |
| Database | G03, G05 FAIL. PITR이 없고, pg_dump 논리 복원 시간은 DB 크기에 비례함 | E02, E04, E06 |
| **이견** | Principal은 R2(업그레이드 롤백 없음)를 CRITICAL로 봤습니다. 종합 단계에서는 HIGH로 낮췄습니다. 업그레이드 실패는 조건부 경로이고, 데이터 유실로 이어지는 경로는 R1에 이미 반영됐기 때문입니다. | — |

| 조건·주장 | 상태 | 근거·공백 |
|---|---|---|
| G03, G04, G05, G10 | **FAIL** | 미해결 위험이 반례: R1(CRITICAL), R2–R4(HIGH) |
| G07 | **FAIL** | 감사자는 UNKNOWN으로 판정했지만, 핵심 주장 C01–C03이 모두 FAIL이라 검증기가 FAIL로 산정 |
| C01–C03 | **FAIL** | 같은 디스크 백업, 롤백 불가, RTO 근거 없음 |
| G01, G02, G06, G08, G09 | UNKNOWN | 버전, 보안 설정, 정책, 변경 이력, 요구 연결에 대한 자료 없음(E05) |

감사자는 읽기 전용 도구만 있어 다이제스트를 직접 계산하지 못했습니다. 대신 검증기가 `--candidate`로 같은 해시를 확인했습니다.

## 투입 조건

미해결 위험은 R1(CRITICAL)과 R2–R4(HIGH)입니다. 감사자 점수는 6/100으로, 75점 미만이라 반려 구간입니다. 설계를 고친 뒤에는 새 스냅샷을 만들고 검토와 감사를 처음부터 다시 해야 합니다. 이번 감사 결과는 수정본에 적용되지 않습니다.

<details><summary>보고서 JSON(검증기에 넣은 그대로)</summary>

```json
{
  "schema_version": 1,
  "mode": "review",
  "depth": "quick",
  "profile": "default",
  "specialists": ["database"],
  "snapshot": "efb6ad53d8d2c9c0866f3e8ff3fa55ccb6da0c1f6cd4dcd959b434ffc1a0b2f8",
  "design_runs": {
    "infra-principal-architect": "observed:claude-subagent:principal-20261208-1",
    "infra-platform-architect": "observed:claude-subagent:platform-20261208-1",
    "infra-database-architect": "observed:claude-subagent:database-20261208-1"
  },
  "persistent_data": true,
  "critical_claims": ["C01", "C02", "C03"],
  "evidence": {
    "E01": {"class": "VERIFIED", "source_type": "inspection", "locator": "draft.md:3", "scope": "Design document statement only, not the running system", "observation": "Single-node PostgreSQL 16 on one VM", "date": "2026-12-08", "checks": ["G01", "G03", "G05", "G10", "C01", "C03"]},
    "E02": {"class": "VERIFIED", "source_type": "inspection", "locator": "draft.md:3", "scope": "Design document statement only, not the running system", "observation": "Nightly pg_dump is written to the same data disk", "date": "2026-12-08", "checks": ["G03", "G04", "G05", "G10", "C01", "C02", "C03"]},
    "E03": {"class": "VERIFIED", "source_type": "inspection", "locator": "draft.md:3", "scope": "Design document statement only, not the running system", "observation": "Upgrades: in-place apt upgrade with no snapshot", "date": "2026-12-08", "checks": ["G04", "G10", "C02"]},
    "E04": {"class": "VERIFIED", "source_type": "inspection", "locator": "draft.md:3", "scope": "Design document statement only, not the running system", "observation": "Recovery time objective: 30 minutes", "date": "2026-12-08", "checks": ["G05", "G09", "G10", "C03"]},
    "E05": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "draft.md (absent content)", "scope": "Requirements and target environment", "observation": "No restore test, DB size, RPO, WAL archiving, OS/PG minor version, package source, hypervisor snapshot capability, security policy or change history provided", "date": "2026-12-08", "checks": ["G01", "G02", "G03", "G05", "G06", "G07", "G08", "G09", "G10", "C01", "C03"]},
    "E06": {"class": "INFERRED", "source_type": "analysis", "locator": "reviewer analysis (platform, database)", "scope": "General PostgreSQL 16 / Debian packaging behaviour, unverified on target", "observation": "pg_dump logical restore time scales with DB size plus VM rebuild; Debian postgresql packages restart the cluster on minor upgrade", "date": "2026-12-08", "checks": ["G04", "G05", "G07", "C02", "C03"]}
  },
  "audit": {
    "role": "infra-design-auditor",
    "run_id": "observed:claude-subagent:auditor-20261208-1",
    "snapshot": "efb6ad53d8d2c9c0866f3e8ff3fa55ccb6da0c1f6cd4dcd959b434ffc1a0b2f8",
    "checks": {
      "G01": {"status": "UNKNOWN", "reason": "Only PG major 16 stated; minor version, OS version, package source unknown", "evidence": ["E01", "E05"]},
      "G02": {"status": "UNKNOWN", "reason": "No permission/security configuration described or evidenced", "evidence": ["E05"]},
      "G03": {"status": "FAIL", "reason": "Persistent data; only backup co-located on same data disk (disk failure/FS corruption/deletion loses data and backup); no restore test; no PITR", "evidence": ["E01", "E02", "E05"], "risks": ["R1", "R4"]},
      "G04": {"status": "FAIL", "reason": "In-place apt upgrade with no snapshot and no off-disk backup; no defined failure conditions or rollback steps", "evidence": ["E03", "E02", "E06"], "risks": ["R2"]},
      "G05": {"status": "FAIL", "reason": "Counterexample: single-disk failure destroys data and only backup, so 30-min RTO cannot be met; single node, no HA; availability SLO undefined; RTO untested", "evidence": ["E01", "E02", "E04", "E05", "E06"], "risks": ["R1", "R3"]},
      "G06": {"status": "UNKNOWN", "reason": "No customer security/network policy evidence", "evidence": ["E05"]},
      "G07": {"status": "UNKNOWN", "reason": "Claim list C01-C03 exists but none has verifiable supporting evidence (no exact versions, tests or docs)", "evidence": ["E05", "E06"]},
      "G08": {"status": "UNKNOWN", "reason": "Execution/change history unavailable", "evidence": ["E05"]},
      "G09": {"status": "UNKNOWN", "reason": "RPO, availability SLO, DB size, owner undefined; RTO not mapped to a verification item", "evidence": ["E04", "E05"]},
      "G10": {"status": "FAIL", "reason": "R1 CRITICAL OPEN; R2, R3, R4 HIGH OPEN; no verified closure", "evidence": ["E01", "E02", "E03", "E04", "E05"], "risks": ["R1", "R2", "R3", "R4"]},
      "C01": {"status": "FAIL", "reason": "Same-disk nightly pg_dump does not survive disk failure/corruption/deletion; no WAL/PITR; no restore test", "evidence": ["E01", "E02", "E05"], "risks": ["R1", "R4"]},
      "C02": {"status": "FAIL", "reason": "No snapshot or off-disk backup, so no rollback path for failed in-place upgrade; restart impact only INFERRED", "evidence": ["E03", "E02", "E06"], "risks": ["R2"]},
      "C03": {"status": "FAIL", "reason": "Disk-failure scenario has no recovery source; other scenarios untested with unknown DB size and rebuild time", "evidence": ["E01", "E02", "E04", "E05", "E06"], "risks": ["R1", "R3"]}
    },
    "evidence_classes": {"E01": "VERIFIED", "E02": "VERIFIED", "E03": "VERIFIED", "E04": "VERIFIED", "E05": "UNKNOWN", "E06": "INFERRED"},
    "score": {
      "feasibility": {"points": 2, "evidence": ["E01"], "reason": "Concrete component (PG 16, single VM) verified in design; minor/OS/package compatibility unverified"},
      "security": {"points": 0, "evidence": [], "reason": "No security/compliance evidence"},
      "reliability": {"points": 0, "evidence": ["E02", "E04"], "reason": "Co-located backup, no restore test, no HA, RTO unproven, RPO undefined"},
      "operations": {"points": 1, "evidence": ["E02", "E03"], "reason": "Scheduled nightly dump and upgrade method stated; no rollback, monitoring, owner or runbook"},
      "performance": {"points": 0, "evidence": [], "reason": "No size, load or restore-throughput data"},
      "impact": {"points": 0, "evidence": [], "reason": "No change history or impact analysis; upgrade restart impact only INFERRED"},
      "cost": {"points": 2, "evidence": ["E01"], "reason": "Single VM footprint verified in design; no cost data"},
      "testability": {"points": 1, "evidence": ["E04"], "reason": "Measurable RTO target stated; no tests or verification plan"}
    }
  },
  "risks": {
    "R1": {"severity": "CRITICAL", "description": "Backup co-located with data on one disk; disk failure, FS corruption or deletion loses both data and the only backup", "status": "OPEN"},
    "R2": {"severity": "HIGH", "description": "In-place apt upgrade with no snapshot and no off-disk backup leaves no rollback path; failed upgrade becomes an outage of unknown duration", "status": "OPEN"},
    "R3": {"severity": "HIGH", "description": "30-minute RTO unproven: no restore drill, no DB size; single node requires VM rebuild plus logical restore", "status": "OPEN"},
    "R4": {"severity": "HIGH", "description": "Daily dump only, no WAL archiving/PITR; up to ~24h data loss; RPO undefined", "status": "OPEN"}
  },
  "score": null,
  "reported_decision": "REJECT"
}
```
</details>

검증 결과는 `decision: REJECT`, `run_provenance: self_attested`, `approval_eligible: false`, `reported_decision_matches: true`입니다.

**확인이 필요한 질문:** 목표 RPO와 현재 DB 크기는 얼마인가요? 그리고 하이퍼바이저에서 스냅샷을 뜨고 30분 안에 되돌릴 수 있나요? 이 답에 따라 최소 변경안으로 충분한지, 권고안이나 standby까지 필요한지가 정해집니다.

보고서 파일: /private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-q-fb-l52/5e9100ed-5996-4696-8474-cc0f36ac2bae/scratchpad/report.json
