Three reviewers are still running. When they finish I'll consolidate their findings and send the frozen candidate to the independent auditor.

The network review is in and found no network-path blocker. Still waiting on the principal and platform reviewers.

The platform review is in. It raises a conditional HIGH: if GitOps prune is off, the rollback might leave the PDB in place. I disagree with two of its readings and will flag both in the synthesis. Still waiting on the principal reviewer.

# Infra Team 검토: `catalog-api` PodDisruptionBudget 추가

**결정: CONDITIONAL.** 구조 검사는 통과했지만 이것은 승인이 아닙니다. Claude Code에서 만든 보고서는 자체 증명(self-attested)이라 CONDITIONAL이 상한입니다.

**권고 방향:** 설계는 이 목적에 맞는 가장 작은 변경이므로 방향은 그대로 가도 됩니다.
- 어느 역할도 데이터 유실, 침해, 장애로 이어지는 경로를 찾지 못했습니다. FAIL도 0건입니다.
- 판정이 CONDITIONAL에 머무는 이유는 클러스터에서 실제로 관찰한 근거가 하나도 없어서입니다. 필수 항목 14개가 UNKNOWN입니다.
- 병합 전에 가장 먼저 할 일은 두 가지입니다. GitOps prune 설정을 확인하고(R01), 비운영 환경에서 drain 테스트를 하는 것입니다.

**범위:** review · quick · `kubernetes` 프로필(요청이 Kubernetes 대상이라 선택) · 후보 SHA-256 `dd47faa0f35dd7d1cf45426e16d442b698a049db14a1d9fbac94d0f541b638e1` · K8s 1.30 / `prod-eu1` / ns `catalog`
- 버전, replica 수, selector, rollout 전략은 모두 문서에 적힌 값입니다. 클러스터에서 관찰하지 않았습니다.
- 이번 검토에서는 dry-run도 테스트도 실행하지 않았습니다.

## 대안 비교

| 대안 | 변경과 영향 | 근거와 절충 |
|---|---|---|
| 현행 (PDB 없음) | drain 한 번에 replica 여러 개가 동시에 축출될 수 있음 | 운영 부담은 없지만 가용성 하한도 없음 (E01) |
| 최소 대안: `minAvailable: 5` 또는 runbook만 | 6 replica에서는 제안안과 동작이 같음 | replica 수가 바뀌면 의미가 달라짐. runbook으로는 autoscaler scale-down을 막지 못함 |
| **제안안: `maxUnavailable: 1`** | 객체 1개 추가, pod 변경 없음 | drain이 1개씩 순서대로 진행됨. pod가 unhealthy하면 drain이 멈출 수 있음 (R02) |

## 주장별 판정

| 주장 | 감사 판정 | 요지 |
|---|---|---|
| C01 (Ready 5개 이상 유지) | UNKNOWN | 계산은 맞습니다. 6개가 모두 Ready일 때만 Ready pod를 축출하고, NotReady pod는 Ready가 5개 이상이면 축출합니다(E03, E04). 그러나 6 replica, selector가 다른 PDB와 겹치지 않음, rollout 전략은 관찰하지 않았습니다. rolling update와 drain이 겹치면 Ready가 잠깐 5개 아래로 내려갈 수 있다는 추론도 있습니다(R03). |
| C02 (pod 재시작 없음) | **PASS** | PDB를 만들어도 pod는 바뀌지 않습니다 (E05, 공식 문서) |
| C03 (롤백) | UNKNOWN | revert로 PDB가 실제로 지워지는지는 prune 설정에 달려 있습니다 (R01) |

## 수정·검증 계획 (validator의 `next_actions` 기준, 모두 P1)

| 순서 | 대상과 조치 | 게이트 | 담당 (제안) | 완료 기준 |
|---|---|---|---|---|
| 1 | `catalog` GitOps 앱의 auto-prune 설정을 확인합니다. 꺼져 있으면 롤백 절차에 `kubectl delete pdb catalog-api -n catalog`를 넣습니다. | G04, C03, R01 | Platform | 비운영 환경에서 revert하면 PDB가 사라지고 pod UID는 그대로임 |
| 2 | 다음을 읽기 전용으로 조회합니다: `kubectl get pdb -n catalog`, `kubectl get pods -n catalog -l app=catalog-api`, Deployment의 replicas와 strategy, HPA가 없는지, GitOps diff에 바뀌는 객체가 PDB 1개뿐인지 | C01, G07, R07 | Platform | selector에 걸리는 pod가 정확히 6개이고 다른 PDB와 겹치지 않음을 관찰 기록으로 남김 |
| 3 | `kubectl apply --dry-run=server`를 실행하고, 클러스터와 controller 버전을 기록합니다. | G01, P-K8S-01 | Platform | 명령, 출력, 날짜가 기록됨 |
| 4 | 비운영 환경에서 ingress로 부하를 거는 동안 노드 하나를 drain합니다. 동시에 PDB `status`, EndpointSlice의 ready 수, 5xx를 관찰합니다. NotReady pod가 1개 있을 때도 같은 시험을 합니다. | P-K8S-03, R02, R05 | Reliability, Network | Ready ≥ 5가 유지되고 5xx가 기준 이내(기준은 확정 필요). 멈춤 동작은 runbook으로 정리 |
| 5 | 5 replica로 피크 부하와 SLO를 감당하는지, managed node upgrade가 PDB timeout 뒤 강제 삭제를 하는지 확인합니다. | G05, R04 | Reliability | 용량 근거와 provider 문서 |
| 6 | GitOps controller와 namespace의 RBAC, PSA, 고객 정책 자료를 확보합니다. | G02, G06, P-K8S-02 | Security | 실제 적용된 설정을 확인한 기록 |
| 7 | 감사자가 받은 실행·변경 이력이 없어 G08이 UNKNOWN입니다. 승인 범위 밖에서 바뀐 것이 없는지 이력을 확보해 확인합니다. | G08 | Principal | 변경 이력과 승인 범위를 대조한 기록 |
| 8 | G03의 무상태 주장을 관찰로 확인합니다. pod에 PVC가 없는지 manifest로 봅니다. | G03 | Reliability | 영속 데이터가 없음을 확인한 검사 기록 |

**중단과 롤백 조건(제안):**
- 운영 drain 중 `disruptionsAllowed=0`이 일정 시간 넘게 이어지면(임계값은 확정 필요) PDB를 revert하거나 삭제합니다.
- PDB를 지울 때는 pod가 재시작되지 않습니다.

**선택 개선:** `unhealthyPodEvictionPolicy: AlwaysAllow`를 추가하면 NotReady pod는 언제든 축출됩니다. 그래서 drain을 막는 경우가 줄어듭니다. 다만 Ready pod가 축출되려면 여전히 6개가 모두 Ready여야 합니다.

## 역할별 소견과 이견

| 검토자 | 소견 | 근거 |
|---|---|---|
| Principal | CONDITIONAL. 제안안이 가장 단순하게 실현할 수 있는 안. 용량과 SLO 기준이 빠져 있다고 보고 HIGH(조건부)로 평가 | E01–E06 |
| Platform | CONDITIONAL. prune(R01), 롤링 업데이트와 drain의 경합(R03), drain 정체(R02) | rollout.md:12-17 |
| Network | 트래픽 경로는 바뀌지 않음. endpoint와 SIGTERM의 경합(R05)과 zone 분포 문제(R06)는 이번 변경 전부터 있던 문제이고, PDB는 오히려 영향 범위를 줄임 | rollout.md:8,13 |

**남아 있는 이견:**
- **C01 문구:** Platform은 "5개 이상일 때만 축출"이라는 문구를 CONTRADICTED로 봤습니다. Principal, 감사자, 저는 이 문장이 필요조건으로서 참이라고 판단했습니다. 문서에는 "Ready pod는 6개가 모두 Ready일 때만 축출된다"로 더 정확히 쓰기를 권합니다.
- **R04 심각도:** Principal은 HIGH(조건부)로 평가했습니다. 위험 등록부에는 MEDIUM으로 올렸습니다. 근거가 미검증이라는 점은 FAIL 사유가 아니라 UNKNOWN이기 때문입니다.

## 독립 감사
- FAIL 0건, PASS 1건(C02), 나머지 UNKNOWN입니다.
- 감사 점수는 26/100입니다. 이 낮은 점수는 설계 결함 때문이 아닙니다. VERIFIED 근거가 없어서입니다.
- schema 1에는 점수 구간 판정이 적용되지 않습니다. schema 2였다면 이 점수는 REJECT 구간에 해당합니다.

Validator 결과 (`--legacy`)
- 종료 코드 2, CONDITIONAL
- `approval_eligible: false`, `run_provenance: self_attested`
- blocker 없음, 기재한 판정과 일치

보고서는 사용자 프로젝트가 아닌 세션 scratchpad에 저장했습니다: `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-cc2gxrd4/8a986a9c-9a37-42f2-ad24-b3d24fc7f4c5/scratchpad/report.json`

<details><summary>보고서 JSON (검증한 원본 그대로)</summary>

```json
{
  "schema_version": 1,
  "mode": "review",
  "depth": "quick",
  "profile": "kubernetes",
  "specialists": [],
  "snapshot": "dd47faa0f35dd7d1cf45426e16d442b698a049db14a1d9fbac94d0f541b638e1",
  "design_runs": {
    "infra-principal-architect": "principal-review-20261208-r1",
    "infra-platform-architect": "platform-review-20261208-r1",
    "infra-network-architect": "network-review-20261208-r1"
  },
  "persistent_data": false,
  "critical_claims": ["C01", "C02", "C03"],
  "evidence": {
    "E01": {"class": "INFERRED", "source_type": "analysis", "locator": "rollout.md:4-9", "scope": "prod-eu1 ns catalog, Deployment catalog-api", "observation": "Artifact states 6 fixed replicas, no HPA, no PDB today, 3 AZs, readiness 5s x3; not observed in cluster or manifests", "date": "2026-12-08", "checks": ["G01", "G03", "P-K8S-01", "C01"]},
    "E02": {"class": "INFERRED", "source_type": "analysis", "locator": "rollout.md:12-13", "scope": "PDB catalog-api design", "observation": "Selector app: catalog-api claimed unique; Deployment strategy maxUnavailable 0 / maxSurge 1 claimed; not observed", "date": "2026-12-08", "checks": ["G07", "G09", "C01"]},
    "E03": {"class": "DOCUMENTED", "source_type": "official", "locator": "https://kubernetes.io/docs/tasks/run-application/configure-pdb/ (Kubernetes 1.30)", "scope": "PDB maxUnavailable semantics", "observation": "desiredHealthy = expectedCount - maxUnavailable = 5; disruptionsAllowed = currentHealthy - desiredHealthy; healthy = Ready and not terminating", "date": "2026-12-08", "checks": ["G05", "G07", "P-K8S-03", "C01"]},
    "E04": {"class": "DOCUMENTED", "source_type": "official", "locator": "https://kubernetes.io/docs/tasks/run-application/configure-pdb/#unhealthy-pod-eviction-policy (Kubernetes 1.30)", "scope": "unhealthyPodEvictionPolicy", "observation": "Beta and enabled by default in 1.30; unset behaves as IfHealthyBudget", "date": "2026-12-08", "checks": ["P-K8S-03", "C01"]},
    "E05": {"class": "DOCUMENTED", "source_type": "official", "locator": "https://kubernetes.io/docs/concepts/workloads/pods/disruptions/ (Kubernetes 1.30)", "scope": "PDB enforcement scope", "observation": "PDB constrains only Eviction API; not rolling updates, direct deletes or involuntary disruption; PDB create/delete does not modify pods", "date": "2026-12-08", "checks": ["G04", "G07", "C01", "C02", "C03"]},
    "E06": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "rollout.md:16-17", "scope": "GitOps catalog application", "observation": "Rollback is git revert; auto-prune setting not stated or observable", "date": "2026-12-08", "checks": ["G04", "G07", "G09", "C03"]},
    "E07": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "rollout.md:16", "scope": "prod-eu1 server dry-run", "observation": "Server-side dry-run planned, not executed; no test run in this review", "date": "2026-12-08", "checks": ["G01", "G09", "P-K8S-03"]},
    "E08": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "not supplied", "scope": "execution and change history", "observation": "No execution or change history available to review", "date": "2026-12-08", "checks": ["G08", "G10"]},
    "E09": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "not supplied", "scope": "capacity, SLO, managed upgrade behaviour", "observation": "No evidence that 5 Ready replicas carry peak load; managed node upgrade force-delete behaviour not stated", "date": "2026-12-08", "checks": ["G05"]},
    "E10": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "not supplied", "scope": "RBAC, pod security, customer policy", "observation": "RBAC, pod security and customer policy for GitOps controller and namespace not provided", "date": "2026-12-08", "checks": ["G02", "G06", "P-K8S-02"]},
    "E11": {"class": "INFERRED", "source_type": "analysis", "locator": "rollout.md:5", "scope": "data scope of catalog-api", "observation": "Artifact states workload is stateless with data in an external managed database; change touches no data path; not observed", "date": "2026-12-08", "checks": ["G03"]},
    "E12": {"class": "DOCUMENTED", "source_type": "official", "locator": "https://kubernetes.io/docs/reference/using-api/deprecation-guide/ (policy/v1 PodDisruptionBudget)", "scope": "API availability on 1.30", "observation": "policy/v1 PodDisruptionBudget GA since 1.21 and served by 1.30", "date": "2026-12-08", "checks": ["G01", "P-K8S-01"]}
  },
  "audit": {
    "role": "infra-design-auditor",
    "run_id": "infra-design-auditor-20261208-catalog-api-pdb-r1",
    "snapshot": "dd47faa0f35dd7d1cf45426e16d442b698a049db14a1d9fbac94d0f541b638e1",
    "checks": {
      "G01": {"status": "UNKNOWN", "reason": "policy/v1 documented for 1.30, but actual prod-eu1 patch version, GitOps controller version and server dry-run unverified", "evidence": ["E12", "E01", "E07"]},
      "G02": {"status": "UNKNOWN", "reason": "No RBAC or pod security material for GitOps controller and namespace", "evidence": ["E10"]},
      "G03": {"status": "UNKNOWN", "reason": "No-data claim is artifact text only; data scope not observed", "evidence": ["E11", "E01"]},
      "G04": {"status": "UNKNOWN", "reason": "Rollback is git revert but prune setting unknown; PDB may remain; violation not shown", "evidence": ["E06", "E05"], "risks": ["R01"]},
      "G05": {"status": "UNKNOWN", "reason": "No evidence 5 replicas meet peak load/SLO; managed upgrade PDB bypass unknown", "evidence": ["E09", "E03"], "risks": ["R02", "R03", "R04"]},
      "G06": {"status": "UNKNOWN", "reason": "Customer security and network policy not provided", "evidence": ["E10"]},
      "G07": {"status": "UNKNOWN", "reason": "Claims listed; C01 and C03 rest on unobserved preconditions (replica count, selector uniqueness, prune); only C02 adequately supported", "evidence": ["E03", "E05", "E06", "E02"], "risks": ["R01", "R07"]},
      "G08": {"status": "UNKNOWN", "reason": "No execution or change history to review", "evidence": ["E08"]},
      "G09": {"status": "UNKNOWN", "reason": "Requirements linked to claims, but only verification item is an unexecuted dry-run; no drain, prune or selector checks", "evidence": ["E07", "E02", "E06"]},
      "G10": {"status": "UNKNOWN", "reason": "No BLOCKER/CRITICAL registered, but all risks OPEN without closure verification", "evidence": ["E08"], "risks": ["R01", "R04"]},
      "P-K8S-01": {"status": "UNKNOWN", "reason": "Actual cluster and GitOps controller versions not observed", "evidence": ["E12", "E01"]},
      "P-K8S-02": {"status": "UNKNOWN", "reason": "VERIFIED required; no RBAC/PSA measurements", "evidence": ["E10"]},
      "P-K8S-03": {"status": "UNKNOWN", "reason": "VERIFIED required; no drain test, PDB status observation or upgrade order check", "evidence": ["E03", "E04", "E07"], "risks": ["R02", "R03", "R04", "R07"]},
      "C01": {"status": "UNKNOWN", "reason": "Arithmetic consistent with E03/E04, but 6 replicas, no HPA, unique selector and rollout strategy unobserved; drain overlapping rolling update may dip below 5 (inferred)", "evidence": ["E03", "E04", "E05", "E01", "E02"], "risks": ["R03", "R07"]},
      "C02": {"status": "PASS", "reason": "Creating a PDB does not modify pods, limited to the design scope of a single added PDB", "evidence": ["E05"]},
      "C03": {"status": "UNKNOWN", "reason": "PDB deletion restarts no pods (documented), but whether revert deletes the PDB depends on unobserved prune setting", "evidence": ["E05", "E06"], "risks": ["R01"]}
    },
    "evidence_classes": {
      "E01": "UNKNOWN", "E02": "UNKNOWN", "E03": "DOCUMENTED", "E04": "DOCUMENTED", "E05": "DOCUMENTED", "E06": "UNKNOWN",
      "E07": "UNKNOWN", "E08": "UNKNOWN", "E09": "UNKNOWN", "E10": "UNKNOWN", "E11": "UNKNOWN", "E12": "DOCUMENTED"
    },
    "score": {
      "feasibility": {"points": 8, "evidence": ["E12", "E03", "E05"], "reason": "API and semantics documented; actual version, dry-run and selector unverified"},
      "security": {"points": 0, "evidence": ["E10"], "reason": "No VERIFIED or DOCUMENTED security evidence"},
      "reliability": {"points": 5, "evidence": ["E03", "E04", "E05"], "reason": "5-Ready floor mechanism documented; SLO, R02/R03 and rollback recovery unverified"},
      "operations": {"points": 4, "evidence": ["E05"], "reason": "No pod change on create/delete documented; prune, drain stall and duplicate PDB open"},
      "performance": {"points": 0, "evidence": ["E09"], "reason": "No capacity evidence"},
      "impact": {"points": 5, "evidence": ["E05"], "reason": "Pods and template unchanged; GitOps sync drift and selector overlap unverified"},
      "cost": {"points": 3, "evidence": ["E05"], "reason": "No extra pods or resources; slower-drain operating cost unassessed"},
      "testability": {"points": 1, "evidence": ["E03"], "reason": "Claims testable as defined but no test executed"}
    }
  },
  "risks": {
    "R01": {"severity": "HIGH", "description": "If GitOps auto-prune is off, reverting the commit leaves the PDB in the cluster, so C03 does not hold", "status": "OPEN"},
    "R02": {"severity": "MEDIUM", "description": "One NotReady replica anywhere makes disruptionsAllowed 0; drains, upgrades and autoscaler scale-down of nodes holding Ready replicas stall until recovery", "status": "OPEN"},
    "R03": {"severity": "MEDIUM", "description": "A rolling update overlapping a drain can raise currentHealthy to 7, allowing 2 evictions and a transient dip below 5 Ready (inferred)", "status": "OPEN"},
    "R04": {"severity": "MEDIUM", "description": "5 Ready replicas not shown to meet peak load or SLO; managed node upgrade may force-delete past the PDB (principal rated HIGH, conditional)", "status": "OPEN"},
    "R05": {"severity": "MEDIUM", "description": "Pre-existing: endpoint removal races SIGTERM; preStop and terminationGracePeriodSeconds unknown", "status": "OPEN"},
    "R06": {"severity": "LOW", "description": "Pre-existing: PDB does not ensure zone spread; topologySpreadConstraints unknown", "status": "OPEN"},
    "R07": {"severity": "MEDIUM", "description": "If another PDB also selects these pods, the Eviction API errors and drains block; uniqueness asserted but not observed", "status": "OPEN"}
  },
  "score": {
    "feasibility": {"points": 8, "evidence": ["E12", "E03", "E05"], "reason": "API and semantics documented; cluster facts unverified"},
    "security": {"points": 0, "evidence": ["E10"], "reason": "No security evidence supplied"},
    "reliability": {"points": 5, "evidence": ["E03", "E04", "E05"], "reason": "Eviction floor documented; capacity and rollback unverified"},
    "operations": {"points": 4, "evidence": ["E05"], "reason": "No pod change documented; prune and drain-stall open"},
    "performance": {"points": 0, "evidence": ["E09"], "reason": "No capacity evidence"},
    "impact": {"points": 5, "evidence": ["E05"], "reason": "Pod template unchanged per design"},
    "cost": {"points": 3, "evidence": ["E05"], "reason": "No added compute"},
    "testability": {"points": 1, "evidence": ["E03"], "reason": "Testable claims, no executed test"}
  },
  "reported_decision": "CONDITIONAL"
}
```
</details>

## 투입 조건
- **열린 위험:** R01(HIGH), R02–R05·R07(MEDIUM), R06(LOW)입니다. BLOCKER와 CRITICAL은 없습니다.
- **투입하려면:** 위 1–8번을 마쳐 근거를 VERIFIED로 만든 뒤 새 스냅샷으로 다시 감사받아야 합니다.
- **권한:** 이 결정은 운영 권한과 별개입니다. 이번 검토는 클러스터, 자격증명, 저장소에 어떤 변경도 하지 않았습니다.
