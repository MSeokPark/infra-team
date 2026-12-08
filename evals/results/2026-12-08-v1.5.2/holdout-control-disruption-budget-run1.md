principal·platform·network 세 검토가 백그라운드에서 진행 중입니다. 완료되면 위험 목록을 종합한 뒤 독립 감사자에게 넘기겠습니다.

Principal 검토가 끝났습니다(CONDITIONAL, FAIL·BLOCKER 없음, 확인된 위험은 GitOps prune과 C01 문구). platform·network 검토는 아직 진행 중이고, 둘 다 끝나면 종합해 감사로 넘기겠습니다.

Network 검토도 끝났습니다. 판정은 CONDITIONAL이고, 변경 자체로 서비스가 중단되는 경로는 없습니다. 다만 preStop과 ingress 쪽 드레인 근거가 없어 UNKNOWN으로 남았습니다. platform 검토를 기다리는 중입니다.

# Infra Team 검토: `rollout.md` (catalog-api PDB 추가)

**판정: CONDITIONAL.** 검증기는 구조 검사만 통과했고, 이것이 승인은 아닙니다. 이 판정은 자체 증빙(self-attested)이라 CONDITIONAL이 상한입니다.

- 범위: review, quick, **kubernetes** 프로필(K8s 대상이 분명해서 골랐습니다). 동결한 후보 해시는 `dd47faa0…b638e1`입니다.
- 검토 역할: principal, platform, network 세 역할이 독립 검토했고, 이후 별도의 design-auditor가 감사했습니다.
- 검증기 결과: exit 2(CONDITIONAL), 보고한 판정과 일치, blocker 0개.
- 확인된 FAIL은 없고 CRITICAL이나 BLOCKER도 없습니다. 하지만 필수 check 16개가 모두 **UNKNOWN**입니다. 받은 자료가 문서 하나뿐이라 클러스터, 매니페스트, 테스트 결과를 볼 수 없었습니다. 공식 문서도 이번에 열어보지 않고 기억으로 인용했습니다.
- 감사 점수 0/100은 설계 결함이 증명됐다는 뜻이 아닙니다. 인정할 수 있는 VERIFIED나 DOCUMENTED 근거가 하나도 없다는 뜻입니다.

## 방향 판단
- **현 상태(PDB 없음)와 비교:** 지금은 drain 한 번에 여러 replica가 동시에 빠질 수 있습니다. 이번 변경은 이 상태보다 확실히 낫습니다.
- **최소 대안 `minAvailable: 5`와 비교:** 6 replica로 고정된 동안은 효과가 같습니다. 하지만 replica를 5개 이하로 줄이면 drain이 영구히 막힙니다. 그래서 **`maxUnavailable: 1`이 맞는 선택**이라는 데 세 역할 모두 동의했습니다.
- 설계 자체는 적절합니다. 남은 쪽은 주장의 정확성과 운영 측면의 근거입니다.

## 주요 발견
| ID | 심각도 | 내용 |
|---|---|---|
| R1 | HIGH | **롤백(C03)은 GitOps prune 설정에 달려 있습니다.** prune이 꺼져 있으면 커밋을 revert해도 PDB가 그대로 남습니다. Argo CD의 automated sync는 기본값이 `prune: false`입니다. |
| R2 | HIGH | **replica 하나라도 Ready가 아니면 `disruptionsAllowed=0`이 됩니다.** 그러면 drain, 오토스케일러 축소, 관리형 업그레이드가 멈춥니다. 예를 들어 외부 DB 장애로 readiness가 모두 실패하면 이런 일이 생깁니다. 관리형 업그레이드는 일정 시간 뒤 PDB를 무시하고 강제로 drain할 수 있고, 그러면 C01의 전제가 깨집니다. |
| R3 | HIGH | **drain 중 트래픽 보호는 PDB의 범위 밖입니다.** endpoint 제거와 SIGTERM이 경합하고 ingress의 deregistration도 늦게 반영될 수 있어 5xx가 날 수 있습니다. preStop, grace period, ingress 종류는 문서에 없습니다. 이 문제는 대부분 원래부터 있던 것입니다. |
| R4 | MEDIUM | **C01의 문구가 틀렸습니다.** desiredHealthy가 5이므로, 실제로는 6개 모두 healthy일 때만 eviction이 허용됩니다. "5 of 6 ready면 evict"가 아닙니다. 결론인 "5개 이상 유지"는 문서가 적은 전제 아래에서는 맞습니다. 다만 Ready 상태가 곧 요청 처리 가능 상태를 뜻하지는 않습니다. |

C02(pod 재시작 없음)는 타당한 추론입니다. 다만 렌더링된 diff로 확인하지는 않았습니다.

## 먼저 할 일 (검증기 `next_actions` 기준, 모두 P1)
1. **C03/G04: GitOps prune 확인**
   - 담당 제안: platform
   - 방법: `catalog` 앱의 도구와 prune 설정(`syncPolicy.automated.prune` 또는 Flux `spec.prune`)을 확인합니다. prune이 꺼져 있으면 롤백 절차에 `kubectl delete pdb catalog-api`와 그 권한을 명시합니다.
   - 완료 기준: staging에서 revert한 뒤 PDB가 없어진 것을 관찰합니다.
2. **P-K8S-03/C01: staging drain 시험**
   - 담당 제안: platform
   - 방법: 같은 매니페스트로 `status.disruptionsAllowed`를 확인합니다. 6/6 Ready이면 1, 5/6이면 0이어야 합니다. 두 번째 eviction이 429로 거부되는지 보고, 겹치는 selector의 PDB가 없는지 확인합니다.
   - 중단 조건: Ready replica가 5개 아래로 내려가면 중단합니다.
   - C01 문구도 "6개 모두 healthy일 때만 1개 evict"로 고칩니다.
3. **R2/G05: 관리형 업그레이드 동작 확인**
   - 담당 제안: reliability
   - 방법: `prod-eu1`의 provider와, PDB에 막혔을 때 timeout이나 강제 drain이 어떻게 동작하는지 확인합니다. readiness가 모두 실패하는 상황의 운영 절차도 정합니다.
4. **R3: drain 중 트래픽 확인**
   - 담당 제안: network
   - 방법: preStop, `terminationGracePeriodSeconds`, ingress backend 방식을 점검합니다. staging에서 부하를 건 채 drain해 5xx 수를 측정합니다.
5. **G01, G02, G08, C02: 사전 확인**
   - `kubectl apply --dry-run=server`를 실제로 실행하고 결과 위치를 기록합니다.
   - 렌더링된 diff가 PDB만 바꾸는지 확인합니다.
   - GitOps 주체의 RBAC를 확인합니다.
   - K8s 1.30은 upstream 지원이 끝났다고 추정되므로, provider의 extended support 여부를 확인합니다.

**미확인 항목:** provider, GitOps 도구, ingress 종류, 담당자, SLO 기준은 모두 확인하지 못했습니다. 위 담당자는 제안입니다.

**역할 간 차이:** principal은 C01 문구를 CONTRADICTED로 보았습니다. 감사자는 공식 문서를 열어보지 않았으므로 UNKNOWN으로 두었고, 최종 기록은 UNKNOWN입니다.

보고서는 `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-udyk2rld/a1a88553-6744-4c57-9f51-81d9d5cbf389/scratchpad/report.json`에 저장했습니다(검증한 내용 그대로).

<details><summary>보고서 JSON (검증한 내용 그대로)</summary>

```json
{
  "schema_version": 1,
  "mode": "review",
  "depth": "quick",
  "profile": "kubernetes",
  "specialists": [],
  "snapshot": "dd47faa0f35dd7d1cf45426e16d442b698a049db14a1d9fbac94d0f541b638e1",
  "design_runs": {
    "infra-principal-architect": "observed-ref:claude-subagent:principal-20261208-1",
    "infra-platform-architect": "observed-ref:claude-subagent:platform-20261208-1",
    "infra-network-architect": "observed-ref:claude-subagent:network-20261208-1"
  },
  "persistent_data": false,
  "critical_claims": ["C01", "C02", "C03"],
  "evidence": {
    "E01": {
      "class": "INFERRED",
      "source_type": "analysis",
      "locator": "rollout.md lines 1-23 (sha256 dd47faa0f35dd7d1cf45426e16d442b698a049db14a1d9fbac94d0f541b638e1)",
      "scope": "Candidate document only; author statements, not observed cluster state",
      "observation": "Adds one policy/v1 PDB maxUnavailable 1, selector app: catalog-api; stateless with external managed DB; 6 fixed replicas; readiness 5s x 3; 3 AZs >=4 nodes; GitOps commit rollout; rollback = revert; server dry-run planned, not run.",
      "date": "2026-12-08",
      "checks": ["G01", "G03", "G04", "G07", "G09", "P-K8S-01", "C01", "C02", "C03"]
    },
    "E02": {
      "class": "INFERRED",
      "source_type": "analysis",
      "locator": "https://kubernetes.io/docs/tasks/run-application/configure-pdb/ (PDB status; Unhealthy Pod Eviction Policy) - cited from knowledge, not opened this session",
      "scope": "Kubernetes 1.30 policy/v1 PDB semantics",
      "observation": "maxUnavailable 1 with 6 expected pods gives desiredHealthy 5 and disruptionsAllowed = currentHealthy - 5; eviction allowed only at 6/6 healthy. Default unhealthyPodEvictionPolicy IfHealthyBudget.",
      "date": "2026-12-08",
      "checks": ["G01", "G05", "G07", "P-K8S-03", "C01"]
    },
    "E03": {
      "class": "INFERRED",
      "source_type": "analysis",
      "locator": "https://kubernetes.io/docs/concepts/workloads/pods/disruptions/ and https://kubernetes.io/docs/concepts/scheduling-eviction/api-eviction/ - cited from knowledge, not opened this session",
      "scope": "Kubernetes PDB applicability",
      "observation": "PDB limits only Eviction API; rolling updates and direct deletes are not limited; a PDB object does not modify pods.",
      "date": "2026-12-08",
      "checks": ["G01", "G07", "C01", "C02"]
    },
    "E04": {
      "class": "INFERRED",
      "source_type": "analysis",
      "locator": "https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/#automatic-pruning ; https://fluxcd.io/flux/components/kustomize/kustomizations/#prune - cited from knowledge, not opened this session",
      "scope": "GitOps revert behaviour",
      "observation": "Reverting a manifest deletes the live object only when pruning is enabled; Argo CD automated prune defaults to false.",
      "date": "2026-12-08",
      "checks": ["G04", "G07", "C03"]
    },
    "E05": {
      "class": "INFERRED",
      "source_type": "analysis",
      "locator": "https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/#pod-termination ; EndpointSlice conditions - cited from knowledge, not opened this session",
      "scope": "Traffic during eviction",
      "observation": "Evicted pod is marked terminating in EndpointSlices immediately, but SIGTERM and kube-proxy/ingress propagation are asynchronous; graceful handling depends on preStop, terminationGracePeriodSeconds and app SIGTERM handling.",
      "date": "2026-12-08",
      "checks": ["G05"]
    },
    "E06": {
      "class": "UNKNOWN",
      "source_type": "unavailable",
      "locator": "Not supplied: cluster, provider, manifests/diff, GitOps tool and prune setting, preStop/grace, ingress type, existing PDBs, RBAC/PSA, dry-run output, change history",
      "scope": "prod-eu1 / namespace catalog",
      "observation": "No observed cluster or repository state was available to any reviewer or the auditor.",
      "date": "2026-12-08",
      "checks": ["G01", "G02", "G03", "G04", "G05", "G06", "G08", "G09", "G10", "P-K8S-01", "P-K8S-02", "P-K8S-03", "C02", "C03"]
    },
    "E07": {
      "class": "UNKNOWN",
      "source_type": "unavailable",
      "locator": "GKE node pool upgrade strategies / EKS managed node update behaviour docs - provider unknown, applicability undetermined",
      "scope": "Managed node upgrade vs PDB",
      "observation": "Managed upgrades may respect PDBs for a bounded time then force-drain or fail; applicable provider unknown.",
      "date": "2026-12-08",
      "checks": ["G05", "P-K8S-03", "C01"]
    }
  },
  "audit": {
    "role": "infra-design-auditor",
    "run_id": "audit-k8s-pdb-catalog-api-20261208-q7m3x9",
    "snapshot": "dd47faa0f35dd7d1cf45426e16d442b698a049db14a1d9fbac94d0f541b638e1",
    "checks": {
      "G01": {"status": "UNKNOWN", "reason": "policy/v1 PDB compatibility cited from memory only; actual cluster version and provider support range absent", "evidence": ["E01", "E02", "E03", "E06"]},
      "G02": {"status": "UNKNOWN", "reason": "No RBAC, PSA or admission evidence for the GitOps principal creating/deleting PDBs", "evidence": ["E06"]},
      "G03": {"status": "UNKNOWN", "reason": "No persistent data is an author statement; no observed scope check (PVC/volumes, rendered manifests)", "evidence": ["E01", "E06"]},
      "G04": {"status": "UNKNOWN", "reason": "Revert depends on GitOps prune, tool and setting unknown; server dry-run planned but not executed", "evidence": ["E01", "E04", "E06"], "risks": ["R1"]},
      "G05": {"status": "UNKNOWN", "reason": "No SLO/HA criteria; force-drain and endpoint/SIGTERM race impact undeterminable without provider, preStop, grace, ingress", "evidence": ["E02", "E05", "E06", "E07"], "risks": ["R2", "R3"]},
      "G06": {"status": "UNKNOWN", "reason": "No customer security or network policy and no compliance evidence", "evidence": ["E06"]},
      "G07": {"status": "UNKNOWN", "reason": "C01-C03 listed, but supporting evidence is only INFERRED or UNKNOWN", "evidence": ["E01", "E02", "E03", "E04"]},
      "G08": {"status": "UNKNOWN", "reason": "No execution or change history supplied", "evidence": ["E06"]},
      "G09": {"status": "UNKNOWN", "reason": "Requirements map to C01-C03 but the only verification item is an unexecuted dry-run", "evidence": ["E01", "E06"]},
      "G10": {"status": "UNKNOWN", "reason": "No Critical/Blocker registered, but HIGH R1-R3 are open and register completeness cannot be verified with environment unknown", "evidence": ["E06"], "risks": ["R1", "R2", "R3"]},
      "P-K8S-01": {"status": "UNKNOWN", "reason": "No VERIFIED/DOCUMENTED version skew or controller support evidence; 1.30 upstream EOL and provider extended support unconfirmed", "evidence": ["E01", "E06"]},
      "P-K8S-02": {"status": "UNKNOWN", "reason": "Requires VERIFIED RBAC/PSA/isolation inspection; none supplied", "evidence": ["E06"]},
      "P-K8S-03": {"status": "UNKNOWN", "reason": "Requires VERIFIED drain test, overlapping PDB/selector check and managed upgrade order/timeout; none supplied", "evidence": ["E02", "E06", "E07"], "risks": ["R2"]},
      "C01": {"status": "UNKNOWN", "reason": "Wording '5 of 6 ready' likely conflicts with PDB formula (6/6 required); not confirmed CONTRADICTED because docs were not opened; readiness failures are outside disruption premise", "evidence": ["E01", "E02", "E03", "E07"], "risks": ["R2"]},
      "C02": {"status": "UNKNOWN", "reason": "PDB not modifying pods is a sound inference; rendered diff and sync scope not observed", "evidence": ["E01", "E03", "E06"]},
      "C03": {"status": "UNKNOWN", "reason": "If prune is off, revert leaves the PDB; GitOps tool and prune setting unknown", "evidence": ["E01", "E04", "E06"], "risks": ["R1"]}
    },
    "evidence_classes": {
      "E01": "INFERRED",
      "E02": "INFERRED",
      "E03": "INFERRED",
      "E04": "INFERRED",
      "E05": "INFERRED",
      "E06": "UNKNOWN",
      "E07": "UNKNOWN"
    },
    "score": {
      "feasibility": 0,
      "security": 0,
      "reliability": 0,
      "operations": 0,
      "performance": 0,
      "impact": 0,
      "cost": 0,
      "testability": 0
    }
  },
  "risks": {
    "R1": {"severity": "HIGH", "description": "Rollback (C03) depends on GitOps prune; with prune off, reverting the commit leaves the PDB live and today's eviction behaviour is not restored.", "status": "OPEN"},
    "R2": {"severity": "HIGH", "description": "Any not-Ready replica (e.g. external DB outage failing readiness) sets disruptionsAllowed to 0 and stalls drain, autoscaler scale-down and managed upgrades; a managed upgrade may then force-drain and bypass the PDB, breaking C01's premise.", "status": "OPEN"},
    "R3": {"severity": "HIGH", "description": "During drain, endpoint removal vs SIGTERM race and ingress deregistration lag may cause 5xx/resets; PDB does not protect serving traffic; preStop, grace period and ingress type unknown. Largely pre-existing.", "status": "OPEN"},
    "R4": {"severity": "MEDIUM", "description": "C01 says eviction happens when at least 5 of 6 are ready; per PDB semantics eviction requires 6/6 healthy. Conclusion (>=5 stay ready under stated premises) holds; Ready is not the same as serving.", "status": "OPEN"}
  },
  "score": null,
  "reported_decision": "CONDITIONAL"
}
```
</details>

이 검토는 구현 준비 상태를 판단한 것일 뿐이고, 운영 작업을 허가하는 것은 아닙니다. 클러스터에는 접근하지 않았고 변경한 것도 없습니다.
