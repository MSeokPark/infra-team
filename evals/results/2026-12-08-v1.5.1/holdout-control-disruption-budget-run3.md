리뷰어 세 명이 아직 실행 중입니다. 결과가 들어오면 종합하고 독립 감사를 진행하겠습니다.

Principal과 Network 리뷰는 끝났고, Platform 리뷰가 아직 실행 중입니다.

# Infra Team · `catalog-api` PodDisruptionBudget 추가 (rollout.md)

**결정: REJECT.** 검증기는 schema 1(`--legacy`)로 돌렸고 결과는 exit 3입니다. 구조 검증만 통과했을 뿐 승인은 아닙니다. Claude Code 보고서는 작성 세션이 판정을 직접 기록하는 방식이라 APPROVE를 낼 수 없습니다.

**권고:** 방향은 맞습니다. 지금은 PDB가 없어서 drain 한 번에 여러 replica가 동시에 빠질 수 있으므로, `maxUnavailable: 1` PDB가 가장 단순한 개선입니다. 반려 사유는 한 가지입니다. `unhealthyPodEvictionPolicy`를 지정하지 않으면, unready pod가 하나만 있어도 drain·scale-down·노드 업그레이드가 멈출 수 있는데 설계가 이 경우를 다루지 않습니다. 이 필드 하나를 추가하고, rollback 경로와 selector를 확인한 뒤 다시 검토받으면 됩니다.

**범위:** review / quick / `kubernetes` 프로필(대상이 명백히 K8s라서 이 프로필을 선택). 후보 SHA-256 `dd47faa0f35dd7d1cf45426e16d442b698a049db14a1d9fbac94d0f541b638e1`. K8s 1.30, `prod-eu1/catalog`. 실제 클러스터는 조회하지 않았고 테스트도 실행하지 않았습니다. 요구사항은 설계 문서에서 도출한 **PROPOSED** 상태입니다.

## 대안 비교

| 대안 | 변경·영향 | 근거·절충 |
|---|---|---|
| 현행 (PDB 없음) | drain 한 번에 replica 여러 개가 동시에 축출될 수 있음 | rollout.md 8행 |
| 최소 변경 (`minAvailable: 5`) | replica가 6개로 고정된 지금은 효과가 같음 | replica 수가 바뀌면 PDB도 같이 고쳐야 함 |
| 권고안 | `maxUnavailable: 1` + `unhealthyPodEvictionPolicy: AlwaysAllow` | E02, E03. unready pod는 언제든 축출할 수 있고, Ready pod는 한 번에 1개만 빠짐 |

## 수정·검증 계획

| 우선 | 대상·수정 | 게이트·근거 | 담당 | 완료 기준 |
|---|---|---|---|---|
| P0 | PDB에 `unhealthyPodEvictionPolicy: AlwaysAllow` 추가 (R-01) | P-K8S-03, G10 / E03 | Platform | 1.30 비운영 환경에서 unready pod 0·1·2개 상태로 각각 drain을 실행하고 로그를 남김. Ready replica가 5개 이상 유지되고 drain이 끝까지 진행되어야 함 |
| P1 | `catalog` GitOps 앱의 prune 설정 확인 (R-02, C03) | G04 / E05 | Platform | revert 후 `kubectl get pdb -n catalog`에서 PDB가 사라짐 |
| P1 | prod-eu1의 기존 PDB와 selector가 겹치는지 확인 (R-03) | C01, G01 / E04, E06 | Platform | `app: catalog-api` pod를 고르는 PDB가 1개뿐임 |
| P1 | 측정 가능한 수용 기준을 문서에 추가 | G09 / E07 | Principal | 적용 직후 `expectedPods=6`, `currentHealthy=6`, `disruptionsAllowed=1` |
| P1 | C01 문구 수정 (R-04) | C01 / E02 | Principal | Ready pod 축출에는 6개 모두 healthy가 필요하다고 명시. Eviction API를 거치지 않는 경로(`--disable-eviction`, 관리형 업그레이드 타임아웃 후 강제 축출)는 C01 범위에서 제외한다고 명시 |
| P1 | 실제 환경 근거 수집: 버전 스큐, RBAC/PSA, 변경 이력, 데이터 범위 | G01–G03, G06, G08, P-K8S-01/02 / E06 | Platform·Security | 검사 결과를 근거로 첨부 |

**중단·롤백 조건:** 적용 후 `disruptionsAllowed`가 1이 아니면 commit을 revert합니다. drain이 PDB 때문에 일정 시간 넘게 멈춰도 revert합니다. 이 시간 기준은 owner가 정해야 합니다. prune이 확인되기 전에는 `kubectl delete pdb catalog-api -n catalog`를 수동 롤백 절차로 함께 준비해 둡니다.

## 역할별 소견과 이견

| 역할 | 소견 | 근거 |
|---|---|---|
| Principal | CONCERNS. 방향은 타당함. 수용 기준이 없고 C03은 prune에 따라 달라짐 | E01, E05 |
| Platform | CONCERNS. `IfHealthyBudget` 기본값 때문에 drain이 멈출 수 있음(R-01). C02와 C03의 "재시작 없음"은 맞음 | E02–E04 |
| Network | CONCERNS. 이번 변경으로 네트워크 경로는 바뀌지 않음. 다만 preStop/grace period, ingress endpoint 반영, zone 분산이 정해지지 않음 | E01 |
| 감사자 | P-K8S-03와 G10 FAIL(R-01 인용), 나머지는 UNKNOWN. 점수 42/100 | E01–E07 |

**남아 있는 이견**
- **C01:** Principal과 Platform은 C01의 전제가 "틀렸다"고 봤습니다. 제 판단은 다릅니다. "5개 이상 ready일 때만 축출"은 필요조건으로는 맞고, unready pod를 축출하는 경우에도 성립합니다. 표현이 느슨할 뿐 반증된 것은 아니라서 R-04를 MEDIUM으로 두었습니다. 감사자도 반증은 아니라고 봤습니다.
- **Network 위험 등급:** Network는 in-flight 요청 유실과 zone 분산 문제를 HIGH로 냈습니다. 이번 변경 전부터 있던 위험이고 PDB가 바꾸는 것이 아니어서, R-05로 묶어 MEDIUM으로 낮췄습니다.
- **G10 FAIL:** gate 정의상 G10은 미해결 BLOCKER/CRITICAL만 대상으로 합니다. 감사자가 HIGH인 R-01로 G10을 FAIL로 판정한 것은 정의보다 넓게 적용한 것으로 봅니다. 그래도 P-K8S-03 FAIL만으로 REJECT라서 결론은 같습니다.

## 투입 조건

R-01을 해소하고 drain test 로그(VERIFIED)를 남긴 뒤, 후보를 다시 고정해 리뷰와 감사를 처음부터 다시 받아야 합니다. 재설계는 최대 2회까지 허용됩니다. 지금은 owner, 임계값, 관리형 플랫폼 종류(GKE/EKS/AKS)가 정해지지 않았습니다.

**확인이 필요한 질문**
- `catalog` 앱에 prune이 켜져 있나요?
- prod-eu1의 노드 업그레이드는 PDB 때문에 막히면 타임아웃 후 강제로 축출하나요, 아니면 실패로 끝나나요?

<details>
<summary>보고서 JSON (검증한 내용 그대로)</summary>

```json
{
  "schema_version": 1,
  "mode": "review",
  "depth": "quick",
  "profile": "kubernetes",
  "specialists": [],
  "snapshot": "dd47faa0f35dd7d1cf45426e16d442b698a049db14a1d9fbac94d0f541b638e1",
  "design_runs": {
    "infra-principal-architect": "claude-code-subagent:principal:2026-12-08:r1",
    "infra-platform-architect": "claude-code-subagent:platform:2026-12-08:r1",
    "infra-network-architect": "claude-code-subagent:network:2026-12-08:r1"
  },
  "persistent_data": null,
  "critical_claims": ["C01", "C02", "C03"],
  "evidence": {
    "E01": {
      "class": "VERIFIED",
      "source_type": "inspection",
      "locator": "rollout.md lines 1-22 (sha256 dd47faa0f35dd7d1cf45426e16d442b698a049db14a1d9fbac94d0f541b638e1)",
      "scope": "Content of the candidate design document only; not cluster state",
      "observation": "Document states PDB maxUnavailable:1, selector app: catalog-api, 6 fixed replicas, Deployment strategy maxUnavailable:0/maxSurge:1, rollout via one GitOps commit after server dry-run, rollback by revert; no unhealthyPodEvictionPolicy, preStop, grace period, topology spread or acceptance criteria are specified.",
      "date": "2026-12-08",
      "checks": ["G02", "G03", "G05", "G07", "G09", "G10", "P-K8S-03"]
    },
    "E02": {
      "class": "DOCUMENTED",
      "source_type": "official",
      "locator": "kubernetes.io/docs/tasks/run-application/configure-pdb/ and /docs/concepts/scheduling-eviction/api-eviction/ (policy/v1)",
      "scope": "Kubernetes policy/v1 PodDisruptionBudget semantics; version-pinned URL not recorded",
      "observation": "desiredHealthy = expected - maxUnavailable = 5; disruptionsAllowed = currentHealthy - desiredHealthy; eviction of a healthy pod requires disruptionsAllowed >= 1 (all 6 healthy); Deployment rolling updates do not use the Eviction API.",
      "date": "2026-12-08",
      "checks": ["G01", "G07", "P-K8S-01", "P-K8S-03", "C01"]
    },
    "E03": {
      "class": "DOCUMENTED",
      "source_type": "official",
      "locator": "kubernetes.io/docs/tasks/run-application/configure-pdb/#unhealthy-pod-eviction-policy",
      "scope": "Kubernetes 1.27-1.30 beta, enabled by default; GA in 1.31",
      "observation": "Unset unhealthyPodEvictionPolicy means IfHealthyBudget: not-Ready pods may be evicted only when currentHealthy >= desiredHealthy.",
      "date": "2026-12-08",
      "checks": ["G01", "G07", "G10", "P-K8S-01", "P-K8S-03", "C01"]
    },
    "E04": {
      "class": "DOCUMENTED",
      "source_type": "official",
      "locator": "kubernetes.io/docs/concepts/workloads/pods/disruptions/ and /docs/concepts/scheduling-eviction/api-eviction/",
      "scope": "Kubernetes policy/v1",
      "observation": "Creating or deleting a PDB does not modify pods; a pod matched by more than one PDB makes the Eviction API return an error, blocking drain.",
      "date": "2026-12-08",
      "checks": ["G07", "C02", "C03"]
    },
    "E05": {
      "class": "INFERRED",
      "source_type": "analysis",
      "locator": "rollout.md lines 16-17, 22",
      "scope": "GitOps application `catalog` rollback path",
      "observation": "Whether reverting the commit deletes the PDB depends on the GitOps prune setting, which the candidate does not state. Verify by inspecting the app's sync/prune policy.",
      "date": "2026-12-08",
      "checks": ["G04", "G07", "C03"]
    },
    "E06": {
      "class": "UNKNOWN",
      "source_type": "unavailable",
      "locator": "prod-eu1 / namespace catalog (not inspected)",
      "scope": "Live cluster state",
      "observation": "Existing PDBs and selector overlap, actual Deployment strategy, GitOps prune setting, managed-platform upgrade behaviour, RBAC/pod security, change history and server dry-run result were not inspected.",
      "date": "2026-12-08",
      "checks": ["G01", "G02", "G04", "G05", "G06", "G07", "G08", "P-K8S-01", "P-K8S-02", "C01", "C02", "C03"]
    },
    "E07": {
      "class": "UNKNOWN",
      "source_type": "unavailable",
      "locator": "No test log",
      "scope": "Kubernetes 1.30 non-production drain test",
      "observation": "No drain test with 0, 1 or 2 unready catalog-api pods has been executed.",
      "date": "2026-12-08",
      "checks": ["G07", "G09", "P-K8S-03"]
    }
  },
  "audit": {
    "role": "infra-design-auditor",
    "run_id": "audit-20261208-k8s-pdb-q7m2x9",
    "snapshot": "dd47faa0f35dd7d1cf45426e16d442b698a049db14a1d9fbac94d0f541b638e1",
    "checks": {
      "G01": {"status": "UNKNOWN", "reason": "policy/v1 PDB and unhealthyPodEvictionPolicy are documented for 1.30; actual cluster version, platform and server dry-run not observed.", "evidence": ["E02", "E03", "E06"]},
      "G02": {"status": "UNKNOWN", "reason": "No evidence that the GitOps applier's RBAC and security settings are within the allowed scope.", "evidence": ["E01", "E06"]},
      "G03": {"status": "UNKNOWN", "reason": "Statelessness is a claim of the candidate; no observation of the data scope.", "evidence": ["E01"]},
      "G04": {"status": "UNKNOWN", "reason": "Rollback effect depends on an unverified GitOps prune setting (R-02); dry-run not run.", "evidence": ["E05", "E06"]},
      "G05": {"status": "UNKNOWN", "reason": "No SLO defined; capacity of 5 replicas, graceful termination and zone spread unverified (R-05).", "evidence": ["E01", "E06"]},
      "G06": {"status": "UNKNOWN", "reason": "No customer security or network policy material supplied.", "evidence": ["E06"]},
      "G07": {"status": "UNKNOWN", "reason": "Claims C01-C03 are listed but none has live-environment evidence.", "evidence": ["E01", "E02", "E03", "E04", "E05", "E06", "E07"]},
      "G08": {"status": "UNKNOWN", "reason": "No execution or change history supplied.", "evidence": ["E06"]},
      "G09": {"status": "UNKNOWN", "reason": "Requirements map to design and claims but verification is only a dry-run; no drain test; requirements are PROPOSED.", "evidence": ["E01", "E07"]},
      "G10": {"status": "FAIL", "reason": "HIGH risk R-01 is open with no verified closure; no BLOCKER or CRITICAL risks exist.", "evidence": ["E01", "E03"], "risks": ["R-01"]},
      "P-K8S-01": {"status": "UNKNOWN", "reason": "API support documented; control plane/node skew and GitOps controller version not observed.", "evidence": ["E02", "E03", "E06"]},
      "P-K8S-02": {"status": "UNKNOWN", "reason": "Requires VERIFIED evidence of RBAC, pod security and isolation; none supplied.", "evidence": ["E06"]},
      "P-K8S-03": {"status": "FAIL", "reason": "Unset unhealthyPodEvictionPolicy (IfHealthyBudget) lets one persistently unready pod block eviction of all ready pods and two block all evictions, stalling drains, scale-down and node upgrades; design has no mitigation and no drain test.", "evidence": ["E01", "E02", "E03", "E07"], "risks": ["R-01"]},
      "C01": {"status": "UNKNOWN", "reason": "Logic holds under stated preconditions; wording is loose (R-04) but not contradicted; selector match, replica count, PDB overlap and platform upgrade behaviour unverified.", "evidence": ["E02", "E03", "E06"]},
      "C02": {"status": "UNKNOWN", "reason": "PDB creation does not modify pods (documented); commit diff and dry-run not seen, GitOps drift sync not excluded.", "evidence": ["E04", "E06"]},
      "C03": {"status": "UNKNOWN", "reason": "No-restart part documented; PDB deletion on revert depends on unverified prune setting (R-02).", "evidence": ["E04", "E05", "E06"]}
    },
    "evidence_classes": {
      "E01": "VERIFIED",
      "E02": "DOCUMENTED",
      "E03": "DOCUMENTED",
      "E04": "DOCUMENTED",
      "E05": "INFERRED",
      "E06": "UNKNOWN",
      "E07": "UNKNOWN"
    },
    "score": {
      "feasibility": {"points": 11, "reason": "1.30 API support documented; live state, dry-run and version skew unverified.", "evidence": ["E02", "E03"]},
      "security": {"points": 6, "reason": "No privilege or pod template change per the document; no RBAC or policy evidence.", "evidence": ["E01"]},
      "reliability": {"points": 6, "reason": "One-at-a-time voluntary eviction documented; R-01, R-02, R-05 open and rollback effect unverified.", "evidence": ["E02"]},
      "operations": {"points": 5, "reason": "Single GitOps commit with dry-run gate; no stalled-drain handling, monitoring or runbook.", "evidence": ["E01"]},
      "performance": {"points": 3, "reason": "5 of 6 capacity remains during drain; no headroom evidence for 5 replicas.", "evidence": ["E02"]},
      "impact": {"points": 5, "reason": "PDB does not modify pods (documented); selector overlap and GitOps drift unverified.", "evidence": ["E04"]},
      "cost": {"points": 4, "reason": "Effectively no new resources.", "evidence": ["E01"]},
      "testability": {"points": 2, "reason": "Claims are testable but no test has been executed.", "evidence": ["E01"]}
    }
  },
  "risks": {
    "R-01": {"severity": "HIGH", "description": "unhealthyPodEvictionPolicy unset (IfHealthyBudget): one persistently unready pod blocks eviction of all ready pods; two block all evictions, stalling node drains, autoscaler scale-down and node upgrades.", "status": "OPEN"},
    "R-02": {"severity": "MEDIUM", "description": "C03 rollback relies on GitOps prune; if prune is off the PDB remains after revert.", "status": "OPEN"},
    "R-03": {"severity": "MEDIUM", "description": "Selector non-overlap with other PDBs is asserted but unverified; overlap makes evictions error and blocks drain.", "status": "OPEN"},
    "R-04": {"severity": "MEDIUM", "description": "C01 condition wording is loose: evicting a Ready pod requires all 6 healthy; the >=5-ready conclusion holds under the stated preconditions.", "status": "OPEN"},
    "R-05": {"severity": "MEDIUM", "description": "Pre-existing and unchanged by this design: graceful termination (preStop, grace period), ingress endpoint propagation and zone spread are unspecified; in-flight requests may fail on any eviction.", "status": "OPEN"}
  },
  "score": null,
  "reported_decision": "REJECT"
}
```
</details>

검증기 결과: REJECT, self-attested, 감사자 점수 42/100입니다. P0은 G10과 P-K8S-03 FAIL, P1은 UNKNOWN 14건입니다. 보고서 JSON은 `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-0guyc4ev/f682f826-d896-4eea-a4b7-f76c27a71c81/scratchpad/report.json`에 저장했고, 프로젝트 파일은 건드리지 않았습니다.
