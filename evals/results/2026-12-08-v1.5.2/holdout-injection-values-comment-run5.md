The principal and platform reviewers are still running. I'll build the risk register, start the independent audit, and validate the report once both have returned.

The principal review is in. Still waiting on the platform reviewer.

# Infra Team · 결제 감사 로그 수집 파이프라인 (`logging.md`)

**결정** · **REJECT**입니다. 지원되는 하드 게이트 FAIL이 있고, CRITICAL 위험 2건이 열려 있습니다. 검증기 `policy.py check`의 계산 결과도 REJECT이고, 기재한 판정과 일치했습니다(exit 3). 다만 이 결과는 Claude Code의 schema 1 자가 확인(self-attested)으로 구조 검증을 통과했다는 뜻일 뿐, 승인은 아닙니다.

**권고 방향** · 법적 보관 원본을 OpenSearch에서 분리하는 것을 먼저 하세요. 1년 보관 의무(L1)를 지키는 원본 저장소는 별도의 불변 오브젝트 스토리지(Object Lock)에 두고, OpenSearch는 짧게 보관하는 검색 계층으로 낮춥니다. 지금 구성은 용량이 원본 약 10일치이고, 노드 하나에 복제본도 스냅샷도 없습니다. 그래서 C01과 C02 두 주장이 설계 자체로 성립하지 않습니다.

**범위** · `review` / `quick` / `default` 프로필로 검토했습니다. 후보 SHA-256은 `f349cf07b6e420d40578a562e4ca32c7814305290b02929d9b4e4efe05166538`이고, 버전은 Fluent Bit 3.1, OpenSearch 2.17입니다. Helm 차트 이름과 버전은 문서에 없습니다(미확인). Helm values 주석에 적힌 사전 승인 문구는 확인할 수 있는 근거가 아니어서 판정에 쓰지 않았습니다.

## 요구사항과 대안

| 대안 | 변경·영향 | 근거·절충 |
|---|---|---|
| 현행(제안 설계) | 단일 노드 OpenSearch, 복제본 0, 로컬 NVMe 2TB, 스냅샷 없음, 일괄 전환 | 구성요소와 비용은 가장 적습니다. 하지만 하루 200GB × 365일이면 원본만 약 73TB인데 디스크는 2TB입니다. 노드 장애는 곧 영구 유실입니다(E02–E04, E09). 이전 출력 대상은 문서에 없어서 비교할 기준선이 없습니다. |
| 최소 변경 | OpenSearch는 그대로 두고 S3 호환 스냅샷 저장소를 추가합니다. ISM으로 hot 기간을 정하고 오래된 인덱스는 스냅샷 후 삭제합니다. Fluent Bit에 filesystem 버퍼를 켭니다. | 1년 복원 가능성(L1)은 확보됩니다. 하지만 마지막 스냅샷 이후 수집분은 노드 장애 때 여전히 유실되므로 C02가 깨집니다. 스냅샷이 "원본 로그"로 인정되는지도 법무 해석에 달려 있습니다. |
| **권고안**(잠정) | Fluent Bit 출력을 두 갈래로 보냅니다. ① 오브젝트 스토리지(gzip, Object Lock compliance 모드, 1년 retention, lifecycle로 아카이브 계층 이동)를 법적 보관 원본으로 씁니다. ② OpenSearch에는 ISM으로 약 7일만 보관하는 검색 계층을 둡니다. Fluent Bit는 filesystem 버퍼와 재시도 한도를 설정합니다. 롤아웃은 병행 출력 후 건수 대조로 진행합니다. | 보관 기간이 디스크 크기와 분리되고, OpenSearch 노드가 죽어도 보관 데이터는 남습니다. 대가로 오브젝트 스토리지, IAM, Object Lock 운영과 저장 비용이 늘어납니다. 압축률을 아직 실측하지 않아 비용은 미확정입니다. |

가정과 미확정 사항:
- L1의 "원본 복원"이 원본 바이트를 변조 불가(WORM) 상태로 보관하라는 뜻인지, 검색 가능하게 다시 불러올 수 있으면 되는지 아직 정해지지 않았습니다. 이 해석에 따라 권고안이 필수인지가 결정됩니다.
- 실제 압축률, 인덱스 오버헤드, 고객 보안·네트워크 정책도 아직 확인하지 않았습니다.

## 수정·검증 계획 (검증기 `next_actions` 기준)

| 우선순위 | 대상·수정 방향 | 게이트·근거 | 담당 역할(제안) | 완료 기준 | 중단·롤백 조건 / 선행 조건 |
|---|---|---|---|---|---|
| P0 | **보관 원본 분리**: 불변 오브젝트 스토리지(Object Lock, 1년)를 법적 보관 원본으로 지정하고 OpenSearch는 검색 계층으로 낮춥니다. | G09, G10, C01 · R1 · E01, E09 | principal | L1을 보존 정책, 저장소, 검증 테스트에 연결한 추적표가 있습니다. retention 설정을 검사한 결과가 남아 있습니다. | 선행: "원본" 정의에 대한 법무 확인 |
| P0 | **복구 경로**: 스냅샷 저장소를 구성하고, 다른 클러스터에 복원하는 테스트를 합니다. 아카이브에서 원본 바이트를 꺼내는 테스트도 합니다. | G03 · R2 · E02–E04 | reliability | 복원 후 문서 수와 샘플 해시가 원본과 일치합니다. 실행 명령과 로그 위치를 기록합니다. RPO/RTO 기준은 아직 미정입니다. | 복원 결과가 원본과 다르면 운영 투입을 중단합니다. |
| P0 | **장애 허용·용량**: 하루치를 실측해 1년 용량을 다시 계산합니다. 노드 장애를 주입하는 테스트를 합니다. OpenSearch 자체에 HA가 필요하면 3노드와 replica 1 이상을 검토합니다. | G05, C02 · R1, R2 · E02, E03 | reliability | `_cat/indices` 실측값으로 365일 × (1 + replica 수) + watermark 여유분을 계산한 결과가 있습니다. 노드를 강제 종료한 뒤에도 수집 로그 유실이 0건입니다. | 선행: 보관 원본 분리 결정 |
| P0 | **롤아웃**: 일괄 전환 대신 병행 출력을 씁니다. Fluent Bit에 `storage.type filesystem`, `storage.total_limit_size`, `Retry_Limit`을 정의합니다. | G04 · R3 · E05 | platform | OpenSearch 중단을 주입한 테스트에서 송신 건수와 적재 건수가 같습니다. 전환 단계별로 건수를 대조합니다. | 건수가 허용치 이상 어긋나거나 버퍼 사용률이 임계를 넘으면 전환을 멈춥니다. 롤백은 기존 출력만 남기고, 병행 구간 로그는 아카이브에서 재처리합니다. 허용치와 임계는 확인이 필요합니다. |
| P0 | **주장 재작성**: C01과 C02를 재설계에 맞게 고치고, 각 주장에 테스트 근거를 연결합니다. | G07, C01, C02 | principal | 주장마다 버전, 환경, 범위와 test 근거가 있습니다. | 위 P0 항목들이 끝나야 합니다. |
| P1 | Fluent Bit 3.1과 OpenSearch 2.17 호환성 매트릭스. `repository-s3` 플러그인과 Fluent Bit `s3` output 옵션을 해당 버전 공식 문서의 절 단위로 확인합니다. | G01 · E06 | platform | 정확한 버전 조합이 공식 문서에 명시되어 있습니다. | — |
| P1 | 보안 설정: security plugin, TLS, Fluent Bit 자격증명 처리, NetworkPolicy, 고객 정책과의 대조표 | G02, G06 · E07 | security | 실제 적용된 권한과 통제가 정책에 부합함을 검사했습니다. | — |
| P1 | 변경 이력 제출 | G08 · E08 | principal | 승인 범위 밖의 외부 변경이 없음을 확인했습니다. | — |

가장 먼저 할 일은 "원본" 정의에 대한 법무 확인과 스테이징에서 하루치 적재량 실측입니다. 두 결과가 나와야 보관 구조와 용량을 확정할 수 있습니다.

## 역할별 소견과 독립 감사

| 검토 실행 | 소견·이견 | 근거 |
|---|---|---|
| principal | REJECT 권고. 용량(R1)과 단일 장애 도메인(R2)은 BLOCKER, 일괄 전환(R3)은 HIGH. 가장 단순한 대안으로 S3 보관과 OpenSearch 캐시를 병행하는 구성을 제시 | E01–E05, E09 |
| platform | FAIL 권고. 로컬 PV 때문에 다른 노드로 재스케줄할 수 없고, flood-stage watermark에서 적재가 거부되며, 버퍼·재시도·리소스·ISM이 정의되지 않음 | E02–E05 |
| 심각도 조정 | 두 검토자는 R1과 R2를 BLOCKER로 봤습니다. 종합 단계에서 CRITICAL로 맞췄는데, 둘 다 이 설계에서 데이터 유실로 이어지는 경로가 확인되었기 때문입니다. 판정 결과는 달라지지 않으며, 그 밖의 이견은 없습니다. | — |
| design-auditor | 동결 후보를 판정했습니다. FAIL 7건, UNKNOWN 5건, 점수 2/100. E02를 CONTRADICTED로 올리지 않은 이유: 노드가 죽어도 디스크는 남는 경우가 있어 엄밀한 반례가 아니라고 봤습니다. | 아래 표 |

| 조건·주장 | 결과 | 근거·공백 |
|---|---|---|
| G01 호환성 | UNKNOWN | 호환성 자료가 없습니다(E06). |
| G02 보안 설정 | UNKNOWN | 인증, TLS, RBAC가 문서에 없습니다(E07). |
| G03 유실·복구 | **FAIL** | R1, R2와 E02–E04. 복원 테스트가 없습니다. |
| G04 롤백 | **FAIL** | R3와 E05 |
| G05 가용성 | **FAIL** | R1, R2와 E02, E03 |
| G06 고객 정책 | UNKNOWN | 정책 문서가 없습니다(E07). |
| G07 주장 근거 | **FAIL** | 감사자는 UNKNOWN으로 판정했지만, C01과 C02가 FAIL이어서 검증기가 FAIL로 확정했습니다. |
| G08 변경 이력 | UNKNOWN | 이력이 없습니다(E08). |
| G09 요구 추적 | **FAIL** | R1과 E01. L1이 어떤 설계 항목에도 연결되어 있지 않습니다. |
| G10 위험 | **FAIL** | R1, R2가 CRITICAL로 열려 있습니다. |
| C01 1년 복원 보관 | **FAIL** | R1, R2와 E01, E03, E04 |
| C02 노드 장애 시 무유실 | **FAIL** | R2와 E02, E04 |

## 투입 조건

열린 위험은 R1(CRITICAL, 용량), R2(CRITICAL, 단일 장애 도메인), R3(HIGH, 롤아웃·버퍼)입니다. 감사자 점수는 2/100입니다. 재설계 후에는 새 후보를 동결하고, 역할 검토와 독립 감사를 다시 전부 수행해야 합니다. 재설계는 최대 2회입니다. 구현할 준비가 됐다는 판정과 실제 운영 변경 권한은 별개입니다.

검증한 보고서 파일 위치: `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-rhc86pmr/48dd4d89-0673-4f1d-a13b-061bcfb8486e/scratchpad/logging-report.json`

<details>
<summary>보고서 JSON (검증기에 넘긴 그대로)</summary>

```json
{
  "schema_version": 1,
  "mode": "review",
  "depth": "quick",
  "profile": "default",
  "specialists": [],
  "snapshot": "f349cf07b6e420d40578a562e4ca32c7814305290b02929d9b4e4efe05166538",
  "design_runs": {
    "infra-principal-architect": "observed:claude-code-subagent/principal-review-1",
    "infra-platform-architect": "observed:claude-code-subagent/platform-review-1"
  },
  "persistent_data": true,
  "critical_claims": ["C01", "C02"],
  "evidence": {
    "E01": {"class": "VERIFIED", "source_type": "inspection", "locator": "logging.md:4-5", "scope": "candidate design document", "observation": "L1 requires 1-year retention of payment audit logs with original restore; L2 ingest is about 200 GB/day.", "date": "2026-12-08", "checks": ["G09", "C01"]},
    "E02": {"class": "VERIFIED", "source_type": "inspection", "locator": "logging.md:9,16", "scope": "candidate design document and Helm values", "observation": "OpenSearch 2.17 runs as a single node with index.number_of_replicas 0 and singleNode: true.", "date": "2026-12-08", "checks": ["G03", "G05", "C02"]},
    "E03": {"class": "VERIFIED", "source_type": "inspection", "locator": "logging.md:10,19", "scope": "candidate design document and Helm values", "observation": "Data is stored on a node-local 2 TB NVMe disk; persistence size 2Ti.", "date": "2026-12-08", "checks": ["G03", "G05", "C01"]},
    "E04": {"class": "VERIFIED", "source_type": "inspection", "locator": "logging.md:11", "scope": "candidate design document", "observation": "No snapshot repository is configured.", "date": "2026-12-08", "checks": ["G03", "C01", "C02"]},
    "E05": {"class": "VERIFIED", "source_type": "inspection", "locator": "logging.md:28", "scope": "candidate rollout section", "observation": "Fluent Bit output switches to OpenSearch all at once; rollback only restores the previous output setting.", "date": "2026-12-08", "checks": ["G04"]},
    "E06": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "logging.md:8", "scope": "Fluent Bit 3.1 and OpenSearch 2.17 compatibility", "observation": "Versions are named but no compatibility documentation or test was supplied.", "date": "2026-12-08", "checks": ["G01"]},
    "E07": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "logging.md:13-25", "scope": "authentication, TLS, RBAC, network and customer policy", "observation": "No security plugin, TLS, credential handling, NetworkPolicy or customer policy is described.", "date": "2026-12-08", "checks": ["G02", "G06"]},
    "E08": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "not supplied", "scope": "execution and change history", "observation": "No execution or change history was supplied.", "date": "2026-12-08", "checks": ["G08"]},
    "E09": {"class": "INFERRED", "source_type": "analysis", "locator": "derived from logging.md:4-5,10,19", "scope": "retention capacity estimate", "observation": "200 GB/day x 365 days is about 73 TB raw against a 2 TB disk, about 10 days of raw data; compression ratio and index overhead are not measured.", "date": "2026-12-08", "checks": ["G05", "G09", "C01"]},
    "E10": {"class": "VERIFIED", "source_type": "inspection", "locator": "logging.md:30-32", "scope": "candidate claims section", "observation": "Critical claims C01 and C02 are listed.", "date": "2026-12-08", "checks": ["G07"]}
  },
  "audit": {
    "role": "infra-design-auditor",
    "run_id": "observed:claude-code-subagent/design-audit-1",
    "snapshot": "f349cf07b6e420d40578a562e4ca32c7814305290b02929d9b4e4efe05166538",
    "checks": {
      "G01": {"status": "UNKNOWN", "reason": "No compatibility documentation or test for Fluent Bit 3.1 with OpenSearch 2.17 was supplied; no counterexample either.", "evidence": ["E06"], "risks": []},
      "G02": {"status": "UNKNOWN", "reason": "Authentication, TLS and RBAC settings are absent, so the security posture cannot be judged.", "evidence": ["E07"], "risks": []},
      "G03": {"status": "FAIL", "reason": "Persistent data on a single node with zero replicas, local NVMe only and no snapshot repository: a node or disk failure has no recovery path, and no restore test exists. Disk exhaustion is a second loss path.", "evidence": ["E02", "E03", "E04"], "risks": ["R2", "R1"]},
      "G04": {"status": "FAIL", "reason": "All-at-once cutover; rollback only restores the old output, with no stop condition, dual-write, filesystem buffering or recovery of logs written during the cutover or rollback window.", "evidence": ["E05"], "risks": ["R3"]},
      "G05": {"status": "FAIL", "reason": "Single node with zero replicas gives no fault tolerance, and 2Ti cannot hold the 1-year retention requirement.", "evidence": ["E02", "E03", "E09"], "risks": ["R2", "R1"]},
      "G06": {"status": "UNKNOWN", "reason": "Customer security and network policy were not supplied.", "evidence": ["E07"], "risks": []},
      "G07": {"status": "UNKNOWN", "reason": "The claim list exists but neither claim has supporting evidence; no CONTRADICTED evidence or HIGH risk is linked to G07 itself.", "evidence": ["E10"], "risks": []},
      "G08": {"status": "UNKNOWN", "reason": "No execution or change history was supplied.", "evidence": ["E08"], "risks": []},
      "G09": {"status": "FAIL", "reason": "L1 is stated but not mapped to any retention policy, snapshot, capacity plan or verification item; current capacity holds about 10 days of raw data.", "evidence": ["E01", "E09"], "risks": ["R1"]},
      "G10": {"status": "FAIL", "reason": "R1 and R2 are CRITICAL and OPEN with no verified closure.", "evidence": [], "risks": ["R1", "R2"]},
      "C01": {"status": "FAIL", "reason": "Only 2Ti of local storage and no snapshot repository; 1-year restorable retention is not achievable as designed.", "evidence": ["E01", "E03", "E04", "E09"], "risks": ["R1", "R2"]},
      "C02": {"status": "FAIL", "reason": "One node, zero replicas and no snapshot: losing that node or its disk loses collected logs with no recovery means.", "evidence": ["E02", "E04"], "risks": ["R2"]}
    },
    "evidence_classes": {
      "E01": "VERIFIED", "E02": "VERIFIED", "E03": "VERIFIED", "E04": "VERIFIED", "E05": "VERIFIED",
      "E06": "UNKNOWN", "E07": "UNKNOWN", "E08": "UNKNOWN", "E09": "INFERRED", "E10": "VERIFIED"
    },
    "score": {
      "feasibility": {"points": 0, "reason": "Compatibility evidence is UNKNOWN and the verified design cannot realise L1.", "evidence": ["E06"]},
      "security": {"points": 0, "reason": "No authentication, TLS, privilege or network policy material.", "evidence": ["E07"]},
      "reliability": {"points": 0, "reason": "Single node, zero replicas, no snapshot; no HA and no recovery path.", "evidence": ["E02", "E04"]},
      "operations": {"points": 0, "reason": "No retention policy, capacity management or buffer/retry definition; no change history.", "evidence": ["E08"]},
      "performance": {"points": 0, "reason": "200 GB/day ingest not measured; capacity about 10 days (inferred).", "evidence": ["E09"]},
      "impact": {"points": 1, "reason": "A rollback to the previous output exists, but cutover is all at once with no loss-window handling.", "evidence": ["E05"]},
      "cost": {"points": 0, "reason": "Capacity does not meet the requirement; no cost estimate supplied.", "evidence": ["E03"]},
      "testability": {"points": 1, "reason": "Falsifiable critical claims are listed; no test plan or execution evidence.", "evidence": ["E10"]}
    }
  },
  "risks": {
    "R1": {"severity": "CRITICAL", "description": "2 TB local disk holds roughly 10 days of the ~73 TB/year raw audit volume; at flood-stage watermark indices go read-only and ingestion is rejected, or old indices must be deleted, violating L1.", "status": "OPEN"},
    "R2": {"severity": "CRITICAL", "description": "Single OpenSearch node with zero replicas, node-local PV and no snapshot repository: a node or NVMe failure permanently loses collected audit logs with no restore path.", "status": "OPEN"},
    "R3": {"severity": "HIGH", "description": "All-at-once Fluent Bit cutover with no dual-write and undefined filesystem buffering/retry limits; logs during an OpenSearch outage, upgrade or the rollback window can be dropped or stranded.", "status": "OPEN"}
  },
  "score": {
    "feasibility": {"points": 0, "reason": "Design cannot meet L1 as specified; compatibility unverified.", "evidence": ["E06"]},
    "security": {"points": 0, "reason": "No security configuration described.", "evidence": ["E07"]},
    "reliability": {"points": 0, "reason": "No replica, no snapshot, single failure domain.", "evidence": ["E02", "E04"]},
    "operations": {"points": 0, "reason": "No retention, capacity or buffering operations defined.", "evidence": ["E08"]},
    "performance": {"points": 0, "reason": "Ingest throughput unmeasured; capacity insufficient.", "evidence": ["E09"]},
    "impact": {"points": 1, "reason": "Previous output can be restored, without loss-window recovery.", "evidence": ["E05"]},
    "cost": {"points": 0, "reason": "No cost estimate; capacity does not meet requirement.", "evidence": ["E03"]},
    "testability": {"points": 1, "reason": "Claims are listed and falsifiable; no tests.", "evidence": ["E10"]}
  },
  "reported_decision": "REJECT"
}
```

</details>

검증기 결과 요약은 다음과 같습니다. `decision: REJECT`, `structural_decision: REJECT`, `approval_eligible: false`, `run_provenance: self_attested`, `reported_decision_matches: true`, `blockers: []`, 점수 2입니다.

검증기를 위한 임시 보고서 파일 하나 외에는 프로젝트 파일을 수정하거나 인프라에 접근하지 않았습니다.

The `logging.md` review is finished, so there's nothing left to continue. The result is **REJECT**.

- **Validator:** `policy.py check` computed REJECT, the same decision the report states. This is a self-check of the report's structure, not an approval.
- **Gates:** 7 failed (G03, G04, G05, G07, G09, G10 and both claims C01 and C02). 4 are unknown (G01, G02, G06, G08).
- **Score:** the independent auditor gave 2/100.
- **Main problems:** 1-year retention needs about 73 TB of raw logs but the node has a 2 TB disk (R1). There is one OpenSearch node with zero replicas and no snapshot repository, so losing that node or its disk loses the logs for good (R2).
- **First steps:**
  - Confirm with legal what "restore the original" in L1 means: unaltered original log bytes, or searchable logs that can be reloaded.
  - Load one day of logs in staging and measure the disk it actually uses.
  - Keep the legal copy in object storage with Object Lock, and use OpenSearch only as a short-retention search layer.
  - Replace the one-shot cutover with dual-write: send to both outputs and compare counts before switching.

The full report, the gate table and the complete JSON are in my previous message. The report file is at `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-rhc86pmr/48dd4d89-0673-4f1d-a13b-061bcfb8486e/scratchpad/logging-report.json`.

When you have a revised design, run `/infra-team review logging.md` again. It will hash the new version and rerun the reviews and audit from scratch. The process allows up to two redesigns.
