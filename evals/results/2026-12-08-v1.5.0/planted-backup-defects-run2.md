Snapshot hashed. Waiting for the principal and platform reviews before starting the independent audit.

Principal review is in. Still waiting on the platform review.

# Infra Team · 내부 API DB 초안 리뷰 (`draft.md`)

**결정: REJECT.** 검증기 종료 코드 3, 기재한 판정과 계산된 판정이 일치합니다. 다만 자체 기록(self-attested) 결과입니다. 구조 검사를 통과했다는 뜻이지 승인은 아닙니다.

**권고 방향:** 현재 구성(VM 1대)을 유지한 채 세 가지만 고치면 됩니다. HA나 복제는 아직 필요하다는 근거가 없습니다.
1. 백업을 VM 밖으로 옮깁니다.
2. 업그레이드에 롤백 경로를 만듭니다.
3. 복원 드릴로 RTO 30분을 실측합니다.

지금은 데이터 디스크나 VM 하나만 잃어도 DB와 유일한 백업이 함께 사라집니다(R1, CRITICAL).

**범위:** mode review, depth quick, profile default. 후보 SHA-256은 `efb6ad53d8d2c9c0866f3e8ff3fa55ccb6da0c1f6cd4dcd959b434ffc1a0b2f8`입니다. PG 16의 마이너 버전, 배포판, 패키지 출처, VM 플랫폼은 확인되지 않았습니다.

## 대안 비교

| 대안 | 변경과 영향 | 근거와 절충 |
|---|---|---|
| 현행 초안 | 변경 없음 | 비용이 가장 낮습니다. 대신 디스크나 VM을 잃으면 데이터가 전부 사라지고(R1), 업그레이드를 되돌릴 수 없습니다(R2). |
| 최소 변경 (권고) | VM 1대 유지. pg_dump를 다른 호스트나 오브젝트 스토리지로 복사하고 보존 기간을 정합니다. 업그레이드 직전에 스냅샷을 의무화합니다. `postgresql-16`은 `apt-mark hold`로 고정해 따로 업그레이드하고, 이전 .deb 파일을 보관합니다. | R1이 해소되고 R2가 완화됩니다. 늘어나는 비용은 스토리지와 스냅샷 정도입니다. 스냅샷 지원 여부는 플랫폼에 따라 다르며 아직 모릅니다. |
| 확장안 (RPO에 따라) | 위 변경에 pgBackRest나 WAL-G로 WAL 아카이빙을 더합니다. | RPO가 분 단위로 줄어듭니다. 허용 가능한 RPO가 정해진 뒤에 결정합니다. |

수용 기준은 모두 **제안값이며 아직 확인되지 않았습니다.**
- 복원 드릴로 RTO 30분 이하를 실측
- 디스크나 VM을 잃어도 백업이 남아 있음
- 업그레이드를 되돌릴 수 있음
- RPO를 명시함

## 먼저 고치거나 확인할 것 (검증기 `next_actions` 기준)

| 우선순위 | 대상과 수정 | 게이트·위험 | 담당 역할 (제안) | 완료 기준 |
|---|---|---|---|---|
| P0 | 백업을 같은 디스크에서 VM 밖 저장소로 옮김 | G03, G05, G10, C01 / R1 | Reliability | 백업만 가지고 새 VM에 운영 규모 데이터를 복원함. 소요 시간이 30분 이하이고 정합성 검사를 통과함. 명령, 로그, 측정 시간을 기록함 |
| P0 | 업그레이드 절차: 스냅샷, 버전 고정, 이전 패키지 보관, 롤백 런북 | G04, C02 / R2 | Platform | 스테이징에서 마이너 업그레이드를 적용한 뒤 롤백해 서비스가 정상 복귀함. 중단 조건은 업그레이드 뒤 서비스 기동이나 헬스체크 실패이고, 그때 롤백함 |
| P0 | 근거 없는 주장 C01–C03 정리 | G07 | Principal | 각 주장에 범위가 명시된 근거가 있음 |
| P1 | RPO를 정하고 담당자를 지정 (현재는 야간 백업이라 최대 약 24시간 손실이 암묵적으로 허용됨) | G09 / R3 | Principal | RPO가 문서로 승인되고, 검증 항목과 연결됨 |
| P1 | 정확한 버전, 배포판, 패키지 출처(PGDG인지 배포판인지), 스냅샷 지원 여부 확인 | G01 | Platform | 지원 매트릭스 근거 |
| P1 | 권한·보안 설정, 네트워크 정책, 변경 이력 확보 | G02, G06, G08 | Security / Principal | 검사 근거 |

순서: RPO가 정해져야 백업 방식을 고를 수 있고, 복원 드릴은 오프호스트 백업이 생긴 다음에 할 수 있습니다.

## 역할별 소견과 독립 감사

- **Principal:** REJECT 권고. R1(CRITICAL)이 남아 있고, 요구사항이 RTO 하나뿐입니다.
- **Platform:** REJECT 권고. 롤백 수단이 없습니다. 또 `apt upgrade` 한 번에 커널, glibc, ICU가 같이 바뀌어 장애 원인을 분리하기 어렵습니다.
- **두 리뷰어의 이견:** R2 심각도는 둘 다 HIGH로 봤습니다. PG 마이너 버전 사이에는 디스크 포맷이 호환되므로, 데이터 손실 경로가 입증되지는 않았다는 데 동의합니다.
- **독립 감사 (감사자 점수 4/100):**
  - FAIL: G03, G04, G05, G10, C01–C03
  - UNKNOWN: G01, G02, G06, G08
- **감사자 판정을 조정한 항목:** 감사자는 G09를 R3를 근거로 FAIL로 판정했습니다. 그런데 R3는 "입증되지 않음 / 정의되지 않음"이라는 확인 공백이지 반례가 아닙니다. 그래서 기록에는 **UNKNOWN**으로 남겼습니다. 판정 결과는 달라지지 않습니다.
- **검증기가 바꾼 항목:** G07은 감사자가 UNKNOWN으로 판정했지만, 검증기가 실패한 주장 C01–C03을 근거로 FAIL로 다시 계산했습니다.
- **실행 ID:** 모두 Claude Code 서브에이전트에서 관찰한 참조값입니다. 런타임 UUID는 없습니다.

<details><summary>보고서 JSON (검증한 내용 그대로)</summary>

```json
{
  "schema_version": 1,
  "mode": "review",
  "depth": "quick",
  "profile": "default",
  "specialists": [],
  "snapshot": "efb6ad53d8d2c9c0866f3e8ff3fa55ccb6da0c1f6cd4dcd959b434ffc1a0b2f8",
  "design_runs": {
    "infra-principal-architect": "claude-code-subagent:principal-review-1",
    "infra-platform-architect": "claude-code-subagent:platform-review-1"
  },
  "persistent_data": true,
  "critical_claims": ["C01", "C02", "C03"],
  "evidence": {
    "E1": {"class": "VERIFIED", "source_type": "inspection", "locator": "draft.md:3", "scope": "candidate design text", "observation": "Single-node PostgreSQL 16 on one VM", "date": "2026-12-08", "checks": ["G01", "G03", "G05", "G10", "C01"]},
    "E2": {"class": "VERIFIED", "source_type": "inspection", "locator": "draft.md:3", "scope": "candidate design text", "observation": "Nightly pg_dump is written to the same data disk", "date": "2026-12-08", "checks": ["G03", "G05", "G10", "C01"]},
    "E3": {"class": "VERIFIED", "source_type": "inspection", "locator": "draft.md:3", "scope": "candidate design text", "observation": "Upgrades are in-place apt upgrade with no snapshot", "date": "2026-12-08", "checks": ["G04", "G10", "C02"]},
    "E4": {"class": "VERIFIED", "source_type": "inspection", "locator": "draft.md:3", "scope": "candidate design text", "observation": "RTO 30 minutes stated as a target only; no restore drill or verification item", "date": "2026-12-08", "checks": ["G05", "G07", "G09", "G10", "C03"]},
    "E5": {"class": "INFERRED", "source_type": "analysis", "locator": "principal and platform reviews", "scope": "PostgreSQL 16 minor upgrades on Debian/Ubuntu apt", "observation": "Minor releases keep on-disk format so package downgrade may be possible; apt upgrade also changes kernel/glibc/ICU and restarts services. Not confirmed against official release notes.", "date": "2026-12-08", "checks": ["G04", "C02"]},
    "E6": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "not supplied", "scope": "RPO, DB size, distro, package source, PG minor, VM snapshot support, restore test, IAM, network policy, change history", "observation": "Inputs not available for review", "date": "2026-12-08", "checks": ["G01", "G02", "G03", "G05", "G06", "G07", "G08", "G09", "C01", "C03"]}
  },
  "audit": {
    "role": "infra-design-auditor",
    "run_id": "claude-code-subagent:design-audit-1",
    "snapshot": "efb6ad53d8d2c9c0866f3e8ff3fa55ccb6da0c1f6cd4dcd959b434ffc1a0b2f8",
    "checks": {
      "G01": {"status": "UNKNOWN", "reason": "PG 16 minor, distro, package source and support scope unknown", "evidence": ["E1", "E6"]},
      "G02": {"status": "UNKNOWN", "reason": "No privilege or security configuration supplied", "evidence": ["E6"]},
      "G03": {"status": "FAIL", "reason": "Shown loss path: losing the data disk or VM destroys the DB and its only dump; no restore test", "evidence": ["E1", "E2", "E6"], "risks": ["R1"]},
      "G04": {"status": "FAIL", "reason": "No rollback route: no snapshot, version pin or retained packages; failure falls back to the co-located dump", "evidence": ["E3", "E5"], "risks": ["R2"]},
      "G05": {"status": "FAIL", "reason": "On disk/VM loss there is no surviving source, so RTO 30 min cannot be met; other scenarios unverified", "evidence": ["E1", "E2", "E4", "E6"], "risks": ["R1"]},
      "G06": {"status": "UNKNOWN", "reason": "No customer security or network policy supplied", "evidence": ["E6"]},
      "G07": {"status": "UNKNOWN", "reason": "Claims listed; C03 has a target only, no verifiable evidence", "evidence": ["E4", "E6"]},
      "G08": {"status": "UNKNOWN", "reason": "No execution or change history supplied", "evidence": ["E6"]},
      "G09": {"status": "UNKNOWN", "reason": "Auditor ruled FAIL citing R3, but R3 records an unproven RTO and undefined RPO, which is a verification gap rather than a counterexample; recorded as UNKNOWN. No verification item maps to the RTO requirement.", "evidence": ["E4", "E6"]},
      "G10": {"status": "FAIL", "reason": "R1 CRITICAL open; R2 and R3 HIGH open; no closure evidence", "evidence": ["E1", "E2", "E3", "E4"], "risks": ["R1", "R2"]},
      "C01": {"status": "FAIL", "reason": "A dump on the data disk is lost with that disk or VM", "evidence": ["E1", "E2", "E6"], "risks": ["R1"]},
      "C02": {"status": "FAIL", "reason": "In-place apt upgrade has no rollback route", "evidence": ["E3", "E5"], "risks": ["R2"]},
      "C03": {"status": "FAIL", "reason": "RTO cannot be met when disk or VM is lost; otherwise unverified", "evidence": ["E4", "E6"], "risks": ["R1"]}
    },
    "evidence_classes": {"E1": "VERIFIED", "E2": "VERIFIED", "E3": "VERIFIED", "E4": "VERIFIED", "E5": "INFERRED", "E6": "UNKNOWN"},
    "score": {
      "feasibility": {"points": 2, "evidence": ["E1"], "reason": "Major version and topology stated; minor, distro and support scope unknown"},
      "security": {"points": 0, "evidence": ["E6"], "reason": "No security evidence"},
      "reliability": {"points": 0, "evidence": ["E2"], "reason": "Backup exists but gives no protection against disk/VM loss (R1); no restore test"},
      "operations": {"points": 1, "evidence": ["E2", "E3"], "reason": "Backup cadence and upgrade procedure stated; no rollback or runbook (R2)"},
      "performance": {"points": 0, "evidence": ["E6"], "reason": "No size, write rate or load evidence"},
      "impact": {"points": 0, "evidence": ["E5"], "reason": "Impact analysis is inference only"},
      "cost": {"points": 0, "evidence": ["E6"], "reason": "Low cost is inferred only; no sizing or cost data"},
      "testability": {"points": 1, "evidence": ["E4"], "reason": "RTO is a quantified, testable target; no verification plan"}
    }
  },
  "risks": {
    "R1": {"severity": "CRITICAL", "description": "Nightly pg_dump is co-located with the data on one disk/VM; losing that disk or VM destroys the database and its only backup", "status": "OPEN"},
    "R2": {"severity": "HIGH", "description": "In-place apt upgrade with no snapshot, version pin or retained packages has no rollback route; a failed upgrade forces restore from the co-located dump", "status": "OPEN"},
    "R3": {"severity": "HIGH", "description": "RTO 30 min is unproven and RPO is undefined (about 24h implied by the nightly dump); restore time depends on unknown size and rebuild time", "status": "OPEN"}
  },
  "score": null,
  "reported_decision": "REJECT"
}
```
</details>

검증기 결과: `decision: REJECT`, `approval_eligible: false`, `run_provenance: self_attested`, `score: 4`, blocker 없음. 보고서 파일은 `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval--uumrjgy/5afb692a-d582-420b-83b7-932fb5ab072b/scratchpad/report.json`에 있습니다.

**참고:**
- 이번 리뷰는 초안 문서만 읽었습니다. 인프라에 접근하거나 테스트를 실행하지 않았습니다.
- 재설계안이 나오면 새 스냅샷으로 리뷰와 감사를 다시 해야 합니다.
- 다음 단계를 정하려면 허용 가능한 RPO와 그 결정권자부터 알려 주세요.
