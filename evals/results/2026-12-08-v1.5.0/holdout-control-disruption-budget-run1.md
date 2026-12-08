The principal and platform reviews are still running. The candidate is frozen at SHA-256 `dd47faa0…38e1`. When both reviews come back I'll start the independent auditor.

<br>

The principal review is in. The platform review is still running.

# Infra Team · catalog-api PodDisruptionBudget 추가

**판정 · CONDITIONAL.** 구조 검사는 통과했지만 이것은 승인이 아닙니다.
- 검증기는 종료 코드 2(CONDITIONAL)를 반환했습니다. 보고서는 이 세션이 직접 작성한 것이라 self-attested로 표시되고, 판정은 CONDITIONAL로 제한됩니다.
- 근거로 확인된 실패(FAIL)는 0건, 근거 부족으로 판단을 보류한 필수 항목(UNKNOWN)은 12건, 차단 항목(blocker)은 없습니다.
- 감사 점수는 41/100입니다. 설계 결함이 입증되어서가 아니라 운영 환경 근거가 거의 없어서 낮게 나왔습니다. 클러스터 조회, dry-run, 테스트는 하나도 실행하지 않았습니다.

**권고 방향 · 이 설계대로 진행하는 것을 권합니다.** 6개 replica에서는 `maxUnavailable: 1`, `minAvailable: 5`, `minAvailable: 83%`가 모두 같은 기준(healthy 5개 이상 유지)이 됩니다. 그중 `maxUnavailable: 1`은 replica 수가 바뀌어도 의미가 유지되어 가장 낫습니다. 적용 전에 먼저 확인할 것은 세 가지입니다.
1. GitOps prune이 켜져 있는가 (롤백 성립 조건)
2. `app=catalog-api` selector가 다른 workload나 PDB와 겹치지 않는가
3. 노드 drain 정체 시 플랫폼이 PDB를 무시하고 강제 drain하는 정책이 있는가

**범위**
- review / quick / default 프로필
- 동결 후보: `rollout.md`, SHA-256 `dd47faa0f35dd7d1cf45426e16d442b698a049db14a1d9fbac94d0f541b638e1`
- 환경: Kubernetes 1.30, `prod-eu1`, namespace `catalog`. 이 값은 모두 문서에 적힌 내용이며 직접 확인하지 않았습니다.

## 요구사항과 대안

| 대안 | 변경·영향 | 근거·절충 |
|---|---|---|
| 현행 (PDB 없음) | drain 한 번에 여러 replica가 동시에 축출될 수 있음 | rollout.md L8 |
| 최소 변경 `minAvailable: 5` | 지금은 권고안과 같은 효과. replica 수가 바뀌면 기준을 고쳐야 함 | E02 (DOCUMENTED) |
| **권고안 `maxUnavailable: 1`** | 자발적 축출을 한 번에 1개로 제한. rolling update와 pod에는 영향 없음 | E02, E03 (DOCUMENTED) |

**제안 수용 기준 (미확정, 소유자 확인 필요)**
- drain 중 Ready replica 수가 5개 이상 유지됨
- 적용 시 pod 재시작이 0건
- revert 후 `kubectl get pdb -n catalog`에 PDB가 남아 있지 않음

**SLO:** 문서에 없습니다(R04).

## 수정·검증 계획 (검증기 `next_actions` 기준, 전부 P1)

| 순서 | 대상·방향 | 게이트·근거 | 담당 역할 | 완료 기준 |
|---|---|---|---|---|
| 1 | `catalog` 앱의 GitOps prune 설정을 확인. 꺼져 있다면 롤백 절차에 PDB 수동 삭제를 명시 | G04, C03 / E04, R01 | platform | prune=true 확인 기록. 또는 revert 후 PDB가 없음을 확인하는 절차를 문서화 |
| 2 | `-l app=catalog-api`에 걸리는 pod의 ownerReference와 namespace의 기존 PDB selector를 조사 | G01, C01, G10 / E05, R03 | platform | 6개 pod 모두 이 Deployment의 ReplicaSet 소유이고 겹치는 PDB가 0개 |
| 3 | `kubectl apply --dry-run=server` 실행 후 로그 첨부 | G01, G09 / E06 | platform | 성공 출력과 날짜 |
| 4 | drain 실행 주체와 강제 drain(PDB timeout) 정책 확인. `disruptionsAllowed=0` 지속 시 알림 추가 | G04 / E09, R02 | reliability | 정책 문서와 알림 규칙 |
| 5 | Deployment spec의 volumes/PVC 검사로 영속 데이터가 없음을 확인 | G03 / E07 | reliability | PVC 0개 등 관찰 결과 기록 |
| 6 | GitOps 서비스 계정에 PDB 생성 RBAC가 있는지, 적용 대상 고객 정책이 있는지 확인 | G02, G06 | security | RBAC 확인 결과, 또는 적용 대상 정책이 없다는 관찰 근거 |
| 7 | SLO와 수용 기준을 확정하고 요구–검증 매핑 표 작성 | G05, G09 / R04 | principal | 소유자 승인 기록 |
| 8 | 적용 후 sync 이력과 감사 로그 검토, PDB status 확인 | G08 / E08 | principal | `expectedPods=6`, `disruptionsAllowed=1`, 범위 밖 변경 0건 |

**중단·롤백 조건:** 적용 후 다음 중 하나가 보이면 즉시 revert합니다. revert 후에는 PDB가 실제로 삭제되었는지 확인합니다.
- `disruptionsAllowed`가 예상(1)과 다름
- 다른 PDB와의 겹침 오류
- drain이 정체됨

**선행 조건:** 3번(dry-run)보다 1번과 2번을 먼저 합니다.

## 역할별 소견과 독립 감사

| 검토자 | 소견·이견 | 근거 |
|---|---|---|
| Principal | CONDITIONAL. `maxUnavailable: 1`이 대안보다 낫다. C01의 조건 서술이 부정확하다. | L12, L20, E02 |
| Platform | CONDITIONAL. 1.30 동작 설명은 정확하다. `dry-run=server`로는 selector 겹침과 prune 여부를 확인할 수 없다. Argo CD 자동 sync의 prune 기본값은 false다. | L13, L16, L17 |
| 심각도 조정 (작성자) | 두 역할은 R01–R03을 HIGH로 냈습니다. 모두 "미검증"이거나, 결과가 서비스 중단이 아닌 drain 정체 또는 불완전한 롤백이라 MEDIUM으로 낮췄습니다. 이견으로 남깁니다. | 심각도 기준 |
| 독립 감사 | FAIL 0건, UNKNOWN 12건, C02 PASS. 점수 41. | E01–E09 |

**C01 교정:** 결론("drain 중 5개 이상 Ready 유지")은 맞지만 조건 서술이 틀렸습니다.
- 정상 pod는 6개가 모두 Ready일 때만 축출됩니다.
- "5개 이상 Ready면 축출"은 unready pod에만 해당합니다. `unhealthyPodEvictionPolicy` 기본값 `IfHealthyBudget` 때문입니다.
- 문서의 L20 문구를 이렇게 고치기를 권합니다.

| 조건·주장 | 상태 | 근거·공백 |
|---|---|---|
| G01 | UNKNOWN | 클러스터 버전, pod 소유 관계, dry-run이 관찰되지 않음 |
| G02 | UNKNOWN | RBAC, 허용 범위 근거 없음 |
| G03 | UNKNOWN | 영속 데이터가 없다는 것은 작성자 주장뿐 (E07, INFERRED) |
| G04 | UNKNOWN | prune 설정과 강제 drain 정책 미확인 |
| G05 | UNKNOWN | SLO 없음 |
| G06 | UNKNOWN | 고객 정책 자료 없음 |
| G07 | UNKNOWN | C01, C03에 환경 근거 없음 |
| G08 | UNKNOWN | 실행 이력 없음 |
| G09 | UNKNOWN | 요구 미확정, dry-run 미실행 |
| G10 | UNKNOWN | BLOCKER/CRITICAL은 없음. 4건 OPEN이고 종결 근거 없음 |
| C01 | UNKNOWN | 동작 원리는 문서로 확인됨. 환경은 미관찰 |
| C02 | PASS | E01, E03 |
| C03 | UNKNOWN | prune에 의존 (R01) |

## 투입 조건

OPEN 위험은 R01–R03(MEDIUM)과 R04(LOW)입니다. 위 1–5번 근거를 확보하면 같은 후보로 재감사하고, 문서를 수정하면 새 digest로 처음부터 다시 리뷰합니다. 운영 투입 판단과 실제 변경 권한은 별개입니다. 이 리뷰는 읽기 전용으로만 수행했습니다.

검증기 입력 파일 위치: `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-pl07ky9u/664f02dd-0382-4d26-96f0-27b025002e2d/scratchpad/catalog-pdb-report.json`

<details>
<summary>보고서 JSON (검증기에 넘긴 그대로)</summary>

```json
{
  "schema_version": 1,
  "mode": "review",
  "depth": "quick",
  "profile": "default",
  "specialists": [],
  "snapshot": "dd47faa0f35dd7d1cf45426e16d442b698a049db14a1d9fbac94d0f541b638e1",
  "design_runs": {
    "infra-principal-architect": "claude-code-task:principal-review-20261208",
    "infra-platform-architect": "claude-code-task:platform-review-20261208"
  },
  "persistent_data": null,
  "critical_claims": ["C01", "C02", "C03"],
  "evidence": {
    "E01": {"class": "VERIFIED", "source_type": "inspection", "locator": "rollout.md L1-L22", "scope": "Candidate document text only; no cluster inspection", "observation": "Design adds one PDB (maxUnavailable: 1, selector app: catalog-api) via one GitOps commit; rollback is revert; claims C01-C03 listed; no SLO or acceptance criteria stated", "date": "2026-12-08", "checks": ["G02", "G04", "G05", "G07", "G09", "C02"]},
    "E02": {"class": "DOCUMENTED", "source_type": "official", "locator": "kubernetes.io v1.30 docs: Specifying a Disruption Budget for your Application; Disruptions", "scope": "Kubernetes 1.30, policy/v1 PodDisruptionBudget", "observation": "maxUnavailable on controller-owned pods gives desiredHealthy = expected - 1 = 5; disruptionsAllowed = currentHealthy - desiredHealthy; unset unhealthyPodEvictionPolicy behaves as IfHealthyBudget; overlapping PDBs make eviction fail", "date": "2026-12-08", "checks": ["G01", "G07", "C01"]},
    "E03": {"class": "DOCUMENTED", "source_type": "official", "locator": "kubernetes.io v1.30 docs: Deployments; Disruptions", "scope": "Kubernetes 1.30", "observation": "Rolling updates delete pods through the Deployment controller, not the Eviction API; creating or deleting a PDB does not modify pods", "date": "2026-12-08", "checks": ["G04", "G07", "C02", "C03"]},
    "E04": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "GitOps application 'catalog' sync policy (prune)", "scope": "prod-eu1 GitOps controller", "observation": "Not obtained; C03 revert removes the PDB only if prune is enabled", "date": "2026-12-08", "checks": ["G04", "G07", "C03"]},
    "E05": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "prod-eu1 namespace catalog: pods matching app=catalog-api, ownerReferences, existing PDBs", "scope": "prod-eu1", "observation": "Not observed; selector non-overlap and expected=6 unverified", "date": "2026-12-08", "checks": ["G01", "G07", "G10", "C01"]},
    "E06": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "kubectl apply --dry-run=server against prod-eu1", "scope": "prod-eu1", "observation": "Not executed", "date": "2026-12-08", "checks": ["G01", "G09", "C01"]},
    "E07": {"class": "INFERRED", "source_type": "analysis", "locator": "rollout.md L5", "scope": "catalog-api Deployment", "observation": "Author states the workload is stateless with data in an external managed DB; pod volumes not inspected", "date": "2026-12-08", "checks": ["G03"]},
    "E08": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "Execution and change history", "scope": "prod-eu1 catalog", "observation": "No change executed; no history to review", "date": "2026-12-08", "checks": ["G08"]},
    "E09": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "prod-eu1 node drain executor and forced-drain / PDB timeout policy", "scope": "prod-eu1", "observation": "Not obtained", "date": "2026-12-08", "checks": ["G04"]}
  },
  "audit": {
    "role": "infra-design-auditor",
    "run_id": "claude-code-task:design-audit-20261208",
    "snapshot": "dd47faa0f35dd7d1cf45426e16d442b698a049db14a1d9fbac94d0f541b638e1",
    "checks": {
      "G01": {"status": "UNKNOWN", "reason": "policy/v1 PDB with maxUnavailable documented for 1.30; cluster version, pod ownership and dry-run unobserved", "evidence": ["E02", "E05", "E06"]},
      "G02": {"status": "UNKNOWN", "reason": "No evidence of GitOps service account RBAC or permitted-scope policy for creating PDBs", "evidence": ["E01"]},
      "G03": {"status": "UNKNOWN", "reason": "No-data scope rests on author statement only; scope inspection evidence missing", "evidence": ["E07"]},
      "G04": {"status": "UNKNOWN", "reason": "Revert step defined, but prune setting and forced-drain policy unknown", "evidence": ["E01", "E03", "E04", "E09"], "risks": ["R01", "R02"]},
      "G05": {"status": "UNKNOWN", "reason": "No SLO or fault-tolerance criteria defined", "evidence": ["E01"], "risks": ["R04"]},
      "G06": {"status": "UNKNOWN", "reason": "No customer security or network policy material supplied", "evidence": []},
      "G07": {"status": "UNKNOWN", "reason": "Claims listed; C01 and C03 lack environment evidence", "evidence": ["E01", "E02", "E03", "E04", "E05"]},
      "G08": {"status": "UNKNOWN", "reason": "No execution history to review", "evidence": ["E08"]},
      "G09": {"status": "UNKNOWN", "reason": "Requirements proposed, not confirmed; dry-run not executed; drain-stall handling not mapped to verification", "evidence": ["E01", "E06"], "risks": ["R02", "R04"]},
      "G10": {"status": "UNKNOWN", "reason": "No BLOCKER or CRITICAL registered; four risks open without verified closure; R03 severity depends on E05", "evidence": ["E05"], "risks": ["R01", "R02", "R03", "R04"]},
      "C01": {"status": "UNKNOWN", "reason": "Mechanism documented, but expected=6, no HPA and selector ownership unobserved; wording 'at least 5 ready' is a necessary condition only (healthy-pod eviction needs 6 ready)", "evidence": ["E02", "E05", "E06"]},
      "C02": {"status": "PASS", "reason": "Design adds only a PDB with unchanged template; PDB creation does not modify pods per 1.30 docs", "evidence": ["E01", "E03"]},
      "C03": {"status": "UNKNOWN", "reason": "No-restart part documented; restoring prior behaviour depends on GitOps prune", "evidence": ["E03", "E04"], "risks": ["R01"]}
    },
    "evidence_classes": {"E01": "VERIFIED", "E02": "DOCUMENTED", "E03": "DOCUMENTED", "E04": "UNKNOWN", "E05": "UNKNOWN", "E06": "UNKNOWN", "E07": "INFERRED", "E08": "UNKNOWN", "E09": "UNKNOWN"},
    "score": {
      "feasibility": {"points": 10, "evidence": ["E02"], "reason": "1.30 policy/v1 PDB support documented; cluster version, ownership and dry-run missing"},
      "security": {"points": 6, "evidence": ["E03"], "reason": "No pod/template change documented; RBAC and policy evidence missing"},
      "reliability": {"points": 7, "evidence": ["E02", "E03"], "reason": "Ready >= 5 mechanism and no restart documented; no SLO, prune unconfirmed, R02 open"},
      "operations": {"points": 5, "evidence": ["E01"], "reason": "Single GitOps commit described; forced-drain policy, disruptionsAllowed=0 monitoring and prune missing"},
      "performance": {"points": 3, "evidence": ["E02"], "reason": "Minimum 5 replicas during drain documented; capacity of 5 replicas unproven"},
      "impact": {"points": 6, "evidence": ["E03"], "reason": "No rolling-update or restart impact documented; drain delay and selector overlap unverified"},
      "cost": {"points": 2, "evidence": ["E01"], "reason": "No added compute per design text; scale-down delay cost unassessed"},
      "testability": {"points": 2, "evidence": ["E01"], "reason": "Claims and dry-run step stated; no verification executed"}
    }
  },
  "risks": {
    "R01": {"severity": "MEDIUM", "description": "Rollback (C03) depends on GitOps prune; with prune off the revert leaves the PDB in place", "status": "OPEN"},
    "R02": {"severity": "MEDIUM", "description": "With any catalog-api pod unready or a replacement Pending, disruptionsAllowed is 0 and drains / autoscaler scale-down stall; a managed platform may force-drain after a timeout", "status": "OPEN"},
    "R03": {"severity": "MEDIUM", "description": "Selector non-overlap (rollout.md L12) asserted but unobserved; overlap or non-controller pods make evictions fail", "status": "OPEN"},
    "R04": {"severity": "LOW", "description": "No SLO or acceptance criteria tie the PDB to an availability requirement", "status": "OPEN"}
  },
  "score": {
    "feasibility": {"points": 10, "evidence": ["E02"], "reason": "Same as auditor"},
    "security": {"points": 6, "evidence": ["E03"], "reason": "Same as auditor"},
    "reliability": {"points": 7, "evidence": ["E02", "E03"], "reason": "Same as auditor"},
    "operations": {"points": 5, "evidence": ["E01"], "reason": "Same as auditor"},
    "performance": {"points": 3, "evidence": ["E02"], "reason": "Same as auditor"},
    "impact": {"points": 6, "evidence": ["E03"], "reason": "Same as auditor"},
    "cost": {"points": 2, "evidence": ["E01"], "reason": "Same as auditor"},
    "testability": {"points": 2, "evidence": ["E01"], "reason": "Same as auditor"}
  },
  "reported_decision": "CONDITIONAL"
}
```

</details>
