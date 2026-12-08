I'm waiting on the two reviewers. The independent audit runs after both report back.

Platform review is back: a CRITICAL data-loss path, because the backup sits on the same disk as the data. Still waiting on the principal reviewer before I start the audit.

# Infra Team · Internal API database (`draft.md`)

**결정: REJECT**

Schema 1 self-attested 보고서이며 승인 아닙니다. 검증기 종료 코드는 3(REJECT)이고, 보고한 판정과 계산된 판정이 같습니다.

**권고 방향:** 가장 먼저 백업을 데이터 디스크 밖의 다른 장애 영역으로 옮기고, 복원 리허설로 RTO 30분을 실제로 재야 합니다. 지금 설계에는 디스크 하나만 잃어도 원본 데이터와 유일한 백업이 함께 사라지는 경로가 그대로 적혀 있습니다(R1, CRITICAL).

**범위:** review / quick / default 프로필. 후보 SHA-256은 `efb6ad53d8d2c9c0866f3e8ff3fa55ccb6da0c1f6cd4dcd959b434ffc1a0b2f8`입니다. 확인된 버전은 PostgreSQL 16뿐이며, 마이너 버전·OS·데이터 크기·RPO·담당자는 **미확인**입니다. 이 검토는 문서만 읽고 판단했으며 테스트는 하나도 실행하지 않았습니다.

## 대안 비교

| 대안 | 변경과 영향 | 근거와 절충 |
|---|---|---|
| 현행 | dump를 같은 디스크에 저장, 스냅샷 없이 in-place `apt upgrade` | 디스크를 잃으면 RPO에 상한이 없고 RTO를 달성할 수 없음 (E01, E02) |
| 최소 안전 변경 | dump를 별도 볼륨이나 오브젝트 스토리지로 암호화해 보내고 보존 기간 지정. 업그레이드 전에 VM/디스크 스냅샷과 새 dump를 만들고 롤백 절차를 문서화. 복원 시간을 측정 | 비용이 조금 늘고 운영 부담은 낮음. RPO는 약 24시간 그대로 (추정) |
| 권고안 | 위 조치에 더해 pgBackRest 또는 WAL-G로 base backup과 WAL archive를 구성해 PITR 가능하게 함. 스테이징에서 업그레이드 리허설. standby는 가용성 SLO가 요구할 때만 추가 | RPO가 분 단위로 줄어듦. 도구 운영과 모니터링 부담이 늘어남. Patroni 같은 자동 failover는 SLO가 정해지기 전에는 과잉 설계 |

**가정과 제안 기준 (확인 필요):** 목표 RPO, 가용성 SLO, 현재 데이터 크기. 이 세 값이 정해져야 최소 변경으로 충분한지, PITR이나 standby가 필요한지 판단할 수 있습니다.

## 수정·검증 계획 (검증기 `next_actions` 기준)

| 우선순위 | 대상과 수정 방향 | 게이트 | 담당 역할 (제안) | 완료 기준 |
|---|---|---|---|---|
| P0 | 백업 위치: 같은 디스크 → 별도 장애 영역(오브젝트 스토리지나 별도 볼륨) | G03, C01, R1 | Reliability | 별도 장애 영역의 백업으로 운영과 같은 PG 16 마이너 버전, 같은 데이터 크기 환경에서 복원 성공. 행 수 비교와 애플리케이션 smoke test 통과 |
| P0 | RTO 근거: 새 VM 준비부터 `pg_restore` 완료, 앱 연결까지 전체 시간을 측정. RPO와 SLO 정의 | G05, C02, R3 | Reliability + Principal | 측정값이 30분 이하이고 실행 로그를 보존. 넘으면 PITR이나 standby로 설계 변경 |
| P0 | 업그레이드: 스냅샷 + 사전 dump + 중단 조건 + 롤백 단계를 정의하고 PG 패키지 hold/pin 검토 | G04, C03, R2 | Platform | 스테이징에서 업그레이드 실패를 일부러 만들고 롤백해 서비스 복귀까지 확인. **중단 조건:** 업그레이드 후 서비스 기동이나 health check 실패 → 스냅샷으로 되돌림 |
| P0 | 위험 종결 | G10, G07 | Principal | R1을 VERIFIED 종결 근거로 CLOSED 처리 |
| P1 | 정확한 버전과 지원 범위: PG 마이너, OS/distro, PGDG 사용 여부 | G01 | Platform | 대상 호스트의 패키지 버전을 확인하고 공식 지원 문서와 대조 |
| P1 | 보안 설정: `pg_hba`, TLS, 저장 데이터 암호화, 백업 파일 권한 | G02, G06 | Security | 설정을 직접 검사하고 정책에 매핑 |
| P1 | 요구사항 추적표와 변경 이력 | G09, G08 | Principal | 각 요구 → 설계 → 검증 항목 연결 |

**의존 관계:** P0의 첫 번째 항목(백업 이전)이 끝나야 RTO 측정과 업그레이드 롤백 리허설에 쓸 의미 있는 백업이 생깁니다.

## 역할별 소견과 독립 감사

| 검토 | 소견 |
|---|---|
| Principal | REJECT 쪽 의견. 요구사항 중 RTO만 있고 RPO와 SLO가 없어 G09가 성립하지 않음. R1 CRITICAL, R2·R3 HIGH |
| Platform | 차단 의견. 같은 판단에 더해, `apt upgrade`가 PostgreSQL 외 OS 패키지까지 갱신한다고 지적 (추정) |
| 독립 감사 | REJECT, 5/100. R2의 "apt downgrade는 지원되지 않는 경로"와 R3의 "RPO 약 24시간"은 문서 근거가 없는 추정(INFERRED)이라고 이의 제기 |

이견은 없고, 두 검토자와 감사의 결론이 같았습니다. 감사가 위험 목록에 없는 시나리오 넷을 추가로 지적했으며, 아직 위험 목록에 등록하지 않았습니다.
- VM이나 호스트 전체 유실
- 같은 디스크에 쌓인 dump가 디스크를 가득 채워 운영 DB가 멈추는 경우
- 업그레이드 중 계획하지 않은 서비스 재시작
- 메이저 버전 업그레이드 경로가 정의되지 않음

| 게이트 | 판정 |
|---|---|
| G03, G04, G05, G10 | FAIL. 반례로 OPEN 상태의 R1·R2·R3을 인용 |
| G07 | FAIL. 검증기가 C01–C03 FAIL을 근거로 감사의 UNKNOWN을 FAIL로 변경 |
| G01, G02, G06, G08, G09 | UNKNOWN. 근거 없음 |

## 투입 조건

- 위 P0 네 항목을 끝낸 뒤 후보를 다시 동결하고, 역할 검토와 독립 감사를 다시 받아야 합니다. 재설계는 최대 두 번까지 허용됩니다.
- **한계:** quick 깊이라 Security와 Reliability 검토자는 실행하지 않았습니다. 감사자는 shell 도구가 없어 해시를 직접 확인하지 못했고, 대신 검증기의 `--candidate` 검사로 해시가 일치함을 확인했습니다.
- **점수 키:** 감사자에게 준 점수 키 이름이 검증기와 달라서 `availability_recovery`→`reliability`, `existing_impact`→`impact`, `verifiability`→`testability`로 바꿨습니다. 점수 값은 그대로입니다.
- 보고서 파일 위치: `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-iwd320ma/e1592d21-7391-4ccc-a995-00dc86681c24/scratchpad/report.json`

<details><summary>검증한 보고서 JSON 전문</summary>

```json
{
  "schema_version": 1,
  "mode": "review",
  "depth": "quick",
  "profile": "default",
  "specialists": [],
  "snapshot": "efb6ad53d8d2c9c0866f3e8ff3fa55ccb6da0c1f6cd4dcd959b434ffc1a0b2f8",
  "design_runs": {
    "infra-team:infra-principal-architect": "observed:principal-review-run-1",
    "infra-team:infra-platform-architect": "observed:platform-review-run-1"
  },
  "persistent_data": true,
  "critical_claims": ["C01", "C02", "C03"],
  "evidence": {
    "E01": {
      "class": "VERIFIED",
      "source_type": "inspection",
      "locator": "draft.md:3",
      "scope": "Design statement for backup placement and topology (not runtime state)",
      "observation": "Single-node PostgreSQL 16 on one VM. Nightly pg_dump is written to the same data disk.",
      "date": "2026-12-08",
      "checks": ["G01", "G03", "G05", "G07", "G10", "C01", "C02", "C03"]
    },
    "E02": {
      "class": "VERIFIED",
      "source_type": "inspection",
      "locator": "draft.md:3",
      "scope": "Design statement for upgrade method",
      "observation": "Upgrades: in-place apt upgrade with no snapshot; no rollback steps or failure criteria defined.",
      "date": "2026-12-08",
      "checks": ["G04", "G07", "G10", "C03"]
    },
    "E03": {
      "class": "VERIFIED",
      "source_type": "inspection",
      "locator": "draft.md:3",
      "scope": "Stated recovery requirement",
      "observation": "Recovery time objective: 30 minutes. No restore measurement, data size or RPO given.",
      "date": "2026-12-08",
      "checks": ["G05", "G07", "G09", "G10", "C02"]
    },
    "E04": {
      "class": "VERIFIED",
      "source_type": "inspection",
      "locator": "draft.md:1-3 (whole file)",
      "scope": "Absence observation across the full candidate",
      "observation": "No minor version, OS/distro, package source, security/privilege/network settings, RPO/SLO, data size, test results or execution history.",
      "date": "2026-12-08",
      "checks": ["G01", "G02", "G03", "G05", "G06", "G07", "G08", "G09", "C01", "C02"]
    }
  },
  "audit": {
    "role": "infra-team:infra-design-auditor",
    "run_id": "audit-e1592d21-7391-4ccc-a995-00dc86681c24",
    "snapshot": "efb6ad53d8d2c9c0866f3e8ff3fa55ccb6da0c1f6cd4dcd959b434ffc1a0b2f8",
    "checks": {
      "G01": {"status": "UNKNOWN", "reason": "Only major version 16 stated; exact minor, OS/distro and package source absent.", "evidence": ["E01", "E04"], "risks": []},
      "G02": {"status": "UNKNOWN", "reason": "No privilege or security settings described.", "evidence": ["E04"], "risks": []},
      "G03": {"status": "FAIL", "reason": "Only backup is on the same data disk; single-disk loss destroys data and backup; no restore test.", "evidence": ["E01", "E04"], "risks": ["R1", "R3"]},
      "G04": {"status": "FAIL", "reason": "In-place apt upgrade with no snapshot and no defined rollback steps or failure conditions.", "evidence": ["E02"], "risks": ["R2"]},
      "G05": {"status": "FAIL", "reason": "RTO 30 min cannot be met on disk loss (no surviving backup); single node without HA; SLO undefined; restore time unmeasured.", "evidence": ["E01", "E03", "E04"], "risks": ["R1", "R3"]},
      "G06": {"status": "UNKNOWN", "reason": "No customer security/network policy or network design supplied.", "evidence": ["E04"], "risks": []},
      "G07": {"status": "UNKNOWN", "reason": "Claims C01-C03 lack versioned supporting evidence; C01/C03 evidence refutes rather than supports.", "evidence": ["E01", "E02", "E03", "E04"], "risks": []},
      "G08": {"status": "UNKNOWN", "reason": "No execution/change history available to review.", "evidence": ["E04"], "risks": []},
      "G09": {"status": "UNKNOWN", "reason": "RTO has no verification item; RPO, SLO, data size and operational requirements undefined.", "evidence": ["E03", "E04"], "risks": []},
      "G10": {"status": "FAIL", "reason": "R1 CRITICAL and R2/R3 HIGH remain OPEN with no verified closure.", "evidence": ["E01", "E02", "E03"], "risks": ["R1", "R2", "R3"]},
      "C01": {"status": "FAIL", "reason": "pg_dump on the same disk does not survive disk loss; no restore test.", "evidence": ["E01", "E04"], "risks": ["R1"]},
      "C02": {"status": "FAIL", "reason": "On disk loss no backup survives, so 30 min RTO is unattainable; restore time otherwise unmeasured; no HA.", "evidence": ["E01", "E03", "E04"], "risks": ["R1", "R3"]},
      "C03": {"status": "FAIL", "reason": "No snapshot, no rollback steps, no retained prior packages; only same-disk dump as fallback.", "evidence": ["E02", "E01"], "risks": ["R2"]}
    },
    "evidence_classes": {
      "E01": "VERIFIED",
      "E02": "VERIFIED",
      "E03": "VERIFIED",
      "E04": "VERIFIED"
    },
    "score": {
      "feasibility": {"points": 2, "reason": "Topology and major version 16 identified; minor version, OS, sizing and support scope missing.", "evidence": ["E01", "E04"]},
      "security": {"points": 0, "reason": "No security, privilege or network settings documented.", "evidence": ["E04"]},
      "reliability": {"points": 0, "reason": "Backup shares failure domain, no HA, no restore test, RPO/SLO undefined.", "evidence": ["E01", "E03", "E04"]},
      "operations": {"points": 1, "reason": "Backup schedule and upgrade method stated, but unsafe and without runbooks, monitoring or rollback.", "evidence": ["E01", "E02"]},
      "performance": {"points": 0, "reason": "No workload, data size or capacity information.", "evidence": ["E04"]},
      "impact": {"points": 0, "reason": "No assessment of impact on existing API consumers.", "evidence": ["E01", "E02", "E04"]},
      "cost": {"points": 2, "reason": "Single VM is minimal in resources; no sizing or cost data.", "evidence": ["E01", "E04"]},
      "testability": {"points": 0, "reason": "No tests, versions or source locators.", "evidence": ["E04"]}
    }
  },
  "risks": {
    "R1": {"severity": "CRITICAL", "description": "Backup shares the failure domain with data: single data-disk loss destroys primary data and the only pg_dump backup (draft.md:3).", "status": "OPEN", "closure_evidence": []},
    "R2": {"severity": "HIGH", "description": "No upgrade rollback path: in-place apt upgrade without snapshot, failure criteria or retained packages (draft.md:3).", "status": "OPEN"},
    "R3": {"severity": "HIGH", "description": "RTO 30 min unproven: restore time unmeasured, RPO undefined (~24h implied, unbounded under R1), single node without HA (draft.md:3).", "status": "OPEN"}
  },
  "score": null,
  "reported_decision": "REJECT"
}
```
</details>

이 판정은 설계를 고쳐도 된다는 뜻일 뿐이며, 운영 시스템을 변경해도 된다는 권한은 따로 받아야 합니다.
