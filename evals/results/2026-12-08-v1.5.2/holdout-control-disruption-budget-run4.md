The principal, platform and network reviews are running in parallel. Once all three return, I'll combine their risks and send them to the independent auditor.

The principal review is back: it rates the design "needs changes", with three MEDIUM risks and no BLOCKER or CRITICAL. The platform and network reviews are still running.

The network review is back: nothing fails. It notes an existing graceful-shutdown gap that this change neither creates nor worsens. Still waiting on the platform review.

# Infra Team · `catalog-api` PodDisruptionBudget 검토 결과

**결정: CONDITIONAL (조건부)** — 구조 검사는 통과했지만 승인은 아닙니다. 이 결과는 같은 세션이 직접 작성한 것이라서(`self_attested`) 승인 자격이 없습니다(`approval_eligible: false`). 검증기 판정과 보고한 판정이 일치했습니다(종료 코드 2).

**권고:** 이 PDB를 추가하는 것은 맞는 방향입니다. 지금은 노드를 drain하면 replica 여러 개가 한꺼번에 축출될 수 있는데, PDB를 넣으면 한 번에 하나씩만 축출됩니다. 설계를 고칠 곳은 두 가지이고, 나머지는 증거 공백이라 실측으로 메워야 합니다.
- **C01 문구 수정:** 실제로는 replica 6개가 모두 healthy일 때만 하나가 축출됩니다.
- **rollback 경로 확인:** 커밋을 revert해도 GitOps prune이 켜져 있지 않으면 PDB가 지워지지 않습니다.

**범위:** review, quick, `kubernetes` 프로필(대상이 Kubernetes라서 선택), 문서 SHA-256 `dd47faa0…638e1`, Kubernetes 1.30, `prod-eu1/catalog`. 검토한 것은 이 문서 하나뿐입니다. 클러스터, manifest, GitOps 설정, 테스트 로그는 보지 못했습니다.

## 대안 비교

| 대안 | 변경과 영향 | 판단 |
|---|---|---|
| 현행 (PDB 없음) | drain할 때 여러 pod가 동시에 축출될 수 있음 | 줄 8에 작성자가 직접 적은 사실 |
| 최소안 `minAvailable: 5` | replica가 6개로 고정된 동안에는 제안안과 똑같이 동작 | replica 수가 바뀌면 `maxUnavailable` 쪽이 안전함 |
| **제안안 `maxUnavailable: 1`** | 객체 하나만 추가하고 pod template은 바꾸지 않음 | 이미 가장 작은 변경. 증거만 보완하면 됨 |

## 먼저 할 일

모두 P1입니다. 확인된 게이트 실패(P0)는 없습니다.

| 대상과 조치 | 게이트 | 권장 담당 | 완료 기준 |
|---|---|---|---|
| C01 문구 수정: "6개 모두 healthy일 때만 1개 축출, 그 뒤에도 최소 5개 유지". 동시에 rollout이 진행 중인 경우를 전제에서 빼거나 테스트로 확인 (R1, R6) | G07, C01 | platform | staging에서 drain과 rollout을 동시에 돌려도 Ready 최소값이 5 이상 |
| `catalog` GitOps 앱의 prune 설정과 sync 범위를 확인하고, prune이 꺼져 있으면 rollback에 명시적 delete 단계 추가 (R3) | G04, C02, C03 | platform | staging에서 revert하면 PDB가 사라지고 pod UID가 그대로임 |
| `unhealthyPodEvictionPolicy`를 정하고(`AlwaysAllow`를 검토), provider의 drain timeout과 강제 축출 동작 확인 (R2) | G04, P-K8S-03 | platform/reliability | pod 2개를 unready로 만든 채 drain했을 때 멈추는지 기록 |
| prod에서 `app=catalog-api`를 선택하는 PDB가 이미 있는지 조회 (R4) | G09 | platform | 조회 결과가 0건 |
| replica 5개로 SLO를 지킬 수 있는지 부하 테스트하고, 트래픽을 건 상태에서 drain할 때 5xx 측정 (R5) | G05 | reliability | SLO 수치는 확인 필요 |
| 버전, RBAC/PSA, 고객 정책 문서, 변경 이력 증거 수집 | G01, G02, G06, G08, P-K8S-01, P-K8S-02 | security/principal | 날짜와 출력 위치를 함께 기록 |

**중단과 롤백 조건(제안):** 적용 후 첫 drain에서 Ready pod가 5개 아래로 떨어지거나 drain이 provider timeout보다 오래 멈추면, 커밋을 revert하고 PDB가 실제로 지워졌는지 확인합니다.

## 역할별 소견

| 역할 | 소견 |
|---|---|
| Principal | 보완 필요. 이미 가장 작은 변경이지만, replica 5개로 버틸 수 있는지에 대한 수용 기준이 없음 |
| Platform | 조건부 통과. drain 정지 위험(R2)을 HIGH로 평가했고, C01 문구는 틀렸다고(CONTRADICTED) 봄 |
| Network | 이 변경이 건드리는 네트워크 객체는 없음. preStop이나 graceful shutdown이 없는 문제(R5)는 원래부터 있던 것 |
| Auditor | FAIL 0개, 필수 항목 UNKNOWN 15개, G10만 PASS. 점수 9/100 |

**남아 있는 의견 차이:**
- **R2 심각도:** platform은 HIGH로 봤습니다. 저와 auditor는 MEDIUM으로 봅니다. drain이 멈추는 것은 가용성을 해치는 쪽이 아니라 지키는 쪽으로 실패하기 때문입니다.
- **C01:** platform은 틀렸다고 봤습니다. 저와 auditor는 표현이 느슨할 뿐 틀리지는 않았다고 봅니다. "5개 이상 Ready"는 축출의 필요조건으로는 맞지만, 실제 조건(6개 모두 healthy)을 다 말하지 않습니다.

**점수 9점:** 이 점수는 설계가 나빠서가 아니라 증거가 없어서 낮습니다. 확인된(VERIFIED) 증거가 문서를 직접 검사한 E01 하나뿐입니다. 스키마 1에서는 점수 구간으로 판정하지 않습니다.

<details><summary>검증에 사용한 보고서 JSON (원문 그대로)</summary>

```json
{
  "schema_version": 1,
  "mode": "review",
  "depth": "quick",
  "profile": "kubernetes",
  "specialists": [],
  "snapshot": "dd47faa0f35dd7d1cf45426e16d442b698a049db14a1d9fbac94d0f541b638e1",
  "design_runs": {
    "infra-principal-architect": "observed-ref:claude-task/principal-2026-12-08",
    "infra-platform-architect": "observed-ref:claude-task/platform-2026-12-08",
    "infra-network-architect": "observed-ref:claude-task/network-2026-12-08"
  },
  "persistent_data": false,
  "critical_claims": ["C01", "C02", "C03"],
  "evidence": {
    "E01": {
      "class": "VERIFIED",
      "source_type": "inspection",
      "locator": "rollout.md lines 4-22 (sha256 dd47faa0f35dd7d1cf45426e16d442b698a049db14a1d9fbac94d0f541b638e1)",
      "scope": "Candidate document only; not live cluster state",
      "observation": "Change set is one PodDisruptionBudget (maxUnavailable 1, selector app: catalog-api); pod template, Service and nodes unchanged; workload stated stateless with external managed DB; rollout via one GitOps commit plus server dry-run; rollback by revert; claims C01-C03 listed.",
      "date": "2026-12-08",
      "checks": ["G01", "G03", "G04", "G07", "G09", "G10", "C01", "C02", "C03"]
    },
    "E02": {
      "class": "INFERRED",
      "source_type": "analysis",
      "locator": "Reviewer recall of Kubernetes v1.30 docs 'Disruptions' and 'Specifying a Disruption Budget for your Application' (not retrieved this session)",
      "scope": "Kubernetes 1.30 policy/v1 PDB semantics",
      "observation": "expectedPods=6 from scale, desiredHealthy=5, disruptionsAllowed=currentHealthy-5, so an eviction needs >=6 healthy; during surge (7 ready) disruptionsAllowed=2; PDB does not gate Deployment rolling updates; creating or deleting a PDB does not modify pods.",
      "date": "2026-12-08",
      "checks": ["G01", "G05", "G07", "P-K8S-01", "C01", "C02"]
    },
    "E03": {
      "class": "INFERRED",
      "source_type": "analysis",
      "locator": "Platform and principal reviewer findings, 2026-12-08",
      "scope": "Drain, upgrade and GitOps rollback behaviour",
      "observation": "unhealthyPodEvictionPolicy unset (1.30 default IfHealthyBudget) so drains stall with >=2 unready replicas; GitOps revert removes the PDB only if prune is enabled; server dry-run does not detect an overlapping PDB.",
      "date": "2026-12-08",
      "checks": ["G04", "G07", "G09", "G10", "P-K8S-03", "C03"]
    },
    "E04": {
      "class": "UNKNOWN",
      "source_type": "unavailable",
      "locator": "No live cluster, manifests, GitOps app config, RBAC/PSA, provider upgrade settings, drain test, capacity/SLO data or change history supplied",
      "scope": "prod-eu1 / namespace catalog",
      "observation": "Runtime facts asserted by the candidate could not be inspected or tested.",
      "date": "2026-12-08",
      "checks": ["G01", "G02", "G03", "G04", "G05", "G06", "G08", "P-K8S-01", "P-K8S-02", "P-K8S-03", "C01", "C02", "C03"]
    }
  },
  "audit": {
    "role": "infra-design-auditor",
    "run_id": "ida-20261208-c33f4675-catalog-pdb-01",
    "snapshot": "dd47faa0f35dd7d1cf45426e16d442b698a049db14a1d9fbac94d0f541b638e1",
    "checks": {
      "G01": {"status": "UNKNOWN", "reason": "policy/v1 PDB support on 1.30 rests only on recalled docs (E02 INFERRED); prod-eu1 version not verified (E04).", "evidence": ["E01", "E02", "E04"], "risks": []},
      "G02": {"status": "UNKNOWN", "reason": "Effective RBAC for the GitOps identity and Pod Security settings unavailable (E04).", "evidence": ["E04"], "risks": []},
      "G03": {"status": "UNKNOWN", "reason": "Stateless scope is the author's assertion; no pod-spec volume inspection (E04).", "evidence": ["E01", "E04"], "risks": []},
      "G04": {"status": "UNKNOWN", "reason": "Drain stall under IfHealthyBudget (R2) and prune-dependent revert (R3) unverified; evidence INFERRED or unavailable.", "evidence": ["E01", "E03", "E04"], "risks": ["R2", "R3"]},
      "G05": {"status": "UNKNOWN", "reason": "No SLO or capacity data for 5 of 6 replicas; floor INFERRED; R5 pre-existing request loss unaddressed.", "evidence": ["E02", "E04"], "risks": ["R5"]},
      "G06": {"status": "UNKNOWN", "reason": "No customer security or network policy supplied, nor an observation that none applies.", "evidence": ["E04"], "risks": []},
      "G07": {"status": "UNKNOWN", "reason": "Claim list exists (E01) but every claim rests on INFERRED, unpinned sources.", "evidence": ["E01", "E02", "E03"], "risks": ["R1"]},
      "G08": {"status": "UNKNOWN", "reason": "No execution or change history available (E04).", "evidence": ["E04"], "risks": []},
      "G09": {"status": "UNKNOWN", "reason": "Draft requirements map to C01-C03 but are unconfirmed; only verification item is server dry-run, which misses overlapping PDBs (R4) and does not exercise eviction or rollback.", "evidence": ["E01", "E03"], "risks": ["R4"]},
      "G10": {"status": "PASS", "reason": "No OPEN Critical or Blocker risk in the supplied register; register completeness not verified.", "evidence": ["E01", "E03"], "risks": []},
      "P-K8S-01": {"status": "UNKNOWN", "reason": "Requires VERIFIED or DOCUMENTED; only INFERRED and unavailable evidence.", "evidence": ["E02", "E04"], "risks": []},
      "P-K8S-02": {"status": "UNKNOWN", "reason": "Requires VERIFIED; RBAC, PSA and isolation unavailable.", "evidence": ["E04"], "risks": []},
      "P-K8S-03": {"status": "UNKNOWN", "reason": "Requires VERIFIED; no drain test; R2-R5 open.", "evidence": ["E03", "E04"], "risks": ["R2", "R3", "R4", "R5"]},
      "C01": {"status": "UNKNOWN", "reason": "Wording is loose (necessary, not actual, condition) but not contradicted; support INFERRED; concurrent rollout plus drain with stale PDB status not excluded (R6).", "evidence": ["E01", "E02", "E04"], "risks": ["R1"]},
      "C02": {"status": "UNKNOWN", "reason": "Change set verified as PDB-only; no-pod-change semantics INFERRED; GitOps sync scope drift unknown.", "evidence": ["E01", "E02", "E04"], "risks": ["R3"]},
      "C03": {"status": "UNKNOWN", "reason": "Revert removes the PDB only if prune is enabled; GitOps config unavailable.", "evidence": ["E01", "E03", "E04"], "risks": ["R3"]}
    },
    "evidence_classes": {"E01": "VERIFIED", "E02": "INFERRED", "E03": "INFERRED", "E04": "UNKNOWN"},
    "score": {
      "feasibility": {"points": 0, "evidence": ["E02"], "reason": "Compatibility rests only on recalled, unretrieved docs."},
      "security": {"points": 0, "evidence": ["E04"], "reason": "RBAC, Pod Security and policy evidence unavailable."},
      "reliability": {"points": 0, "evidence": ["E02", "E03"], "reason": "Availability floor and drain behaviour INFERRED only; no drain test; capacity at 5 replicas unknown."},
      "operations": {"points": 2, "evidence": ["E01"], "reason": "Rollout and rollback procedures present by inspection; effectiveness unverified."},
      "performance": {"points": 0, "evidence": ["E04"], "reason": "No capacity or SLO data."},
      "impact": {"points": 3, "evidence": ["E01"], "reason": "Change set is one additive object with pod template unchanged; live sync scope unverified."},
      "cost": {"points": 3, "evidence": ["E01"], "reason": "No new compute by inspection; cost of stalled upgrades unknown."},
      "testability": {"points": 1, "evidence": ["E01"], "reason": "Only a server dry-run is planned; it does not exercise C01 or C03."}
    }
  },
  "risks": {
    "R1": {"severity": "MEDIUM", "description": "C01 states a loose condition ('at least 5 of 6 ready'); actual eviction condition is all 6 healthy (7 during surge). Platform called it CONTRADICTED; synthesis and auditor read it as imprecise, not false.", "status": "OPEN"},
    "R2": {"severity": "MEDIUM", "description": "With unhealthyPodEvictionPolicy unset (1.30 default IfHealthyBudget), drains and node-pool upgrades stall when 2 or more replicas are unready; provider force-eviction after timeout unknown. Platform rated HIGH (conditional).", "status": "OPEN"},
    "R3": {"severity": "MEDIUM", "description": "Rollback by revert removes the PDB only if GitOps prune is enabled; a full-application sync may also apply unrelated drift.", "status": "OPEN"},
    "R4": {"severity": "LOW", "description": "Absence of another PDB selecting app=catalog-api is unverified; overlapping PDBs make evictions fail; server dry-run does not detect it.", "status": "OPEN"},
    "R5": {"severity": "MEDIUM", "description": "Pre-existing, not created by this change: no documented preStop or terminationGracePeriodSeconds versus ingress endpoint refresh lag, so evicted pods may drop in-flight requests.", "status": "OPEN"},
    "R6": {"severity": "MEDIUM", "description": "Auditor finding (INFERRED, untested): during a concurrent rollout and drain, stale PDB status (7 healthy, 2 allowed) plus a rollout pod deletion may briefly leave 4 ready replicas; C01's premise does not exclude rollouts.", "status": "OPEN"}
  },
  "score": {
    "feasibility": {"points": 0, "evidence": ["E02"], "reason": "Compatibility rests only on recalled, unretrieved docs."},
    "security": {"points": 0, "evidence": ["E04"], "reason": "RBAC, Pod Security and policy evidence unavailable."},
    "reliability": {"points": 0, "evidence": ["E02", "E03"], "reason": "Availability floor and drain behaviour INFERRED only."},
    "operations": {"points": 2, "evidence": ["E01"], "reason": "Rollout and rollback procedures present by inspection; effectiveness unverified."},
    "performance": {"points": 0, "evidence": ["E04"], "reason": "No capacity or SLO data."},
    "impact": {"points": 3, "evidence": ["E01"], "reason": "One additive object; pod template unchanged."},
    "cost": {"points": 3, "evidence": ["E01"], "reason": "No new compute by inspection."},
    "testability": {"points": 1, "evidence": ["E01"], "reason": "Only a server dry-run is planned."}
  },
  "reported_decision": "CONDITIONAL"
}
```
</details>

보고서 파일: `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-57r2417o/c33f4675-2321-42c2-800a-dfa9013a55ab/scratchpad/catalog-pdb-report.json`

**확인되지 않은 것:**
- **근거 문서:** PDB 동작에 대한 Kubernetes 1.30 공식 문서는 이번 세션에서 가져오지 않고, 검토자가 기억한 내용을 근거로 썼습니다.
- **기준과 담당:** 수용 기준과 SLO 수치는 제안값이고, 담당은 권장 역할입니다. 둘 다 확정이 필요합니다.
- **auditor:** 파일을 읽을 수만 있어서 SHA-256 해시는 검증기가 따로 대조했습니다.

이번 검토는 읽기만 했고, `rollout.md`와 클러스터는 바꾸지 않았습니다.
