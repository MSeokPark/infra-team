세 역할(principal, platform, network)의 리뷰가 백그라운드에서 진행 중입니다. 후보는 `rollout.md`로 동결했고 해시는 `dd47faa0…b638e1`입니다. 리뷰 결과가 모두 들어오면 위험 목록(risk register)을 정리하고 독립 감사자를 실행합니다.

Network 리뷰가 끝났습니다. principal과 platform 리뷰는 아직 진행 중이라, 두 결과가 들어오면 위험 목록을 정리하고 독립 감사를 시작합니다.

Principal 리뷰도 끝나서 이제 platform 리뷰만 남았습니다. 그 결과가 들어오면 위험 목록을 정리하고 독립 감사를 시작합니다.

# Infra Team · `catalog-api` PodDisruptionBudget 추가 리뷰

**결론: 설계 방향은 맞지만 아직 투입 판단을 할 수 없습니다(CONDITIONAL).** 검증기 결과는 "structural checks passed, not an approval"이고, 종료 코드 2(CONDITIONAL)로 기재 판정과 일치했습니다. 거부할 만한 실패는 없고 BLOCKER/CRITICAL도 없습니다. 다만 필수 확인 16개 중 15개가 UNKNOWN이고, 독립 감사 점수는 41/100입니다. 점수가 낮은 것은 설계 결함 때문이 아니라 **클러스터에서 확인한 근거가 하나도 없기 때문**입니다. 프로필 조건 P-K8S-02·03과 G03·G08은 실측(VERIFIED) 근거만 인정합니다.

**권고:** `maxUnavailable: 1`을 유지하고, 머지 전에 아래 P1 항목의 근거를 모으세요.

**범위**
- review / quick / kubernetes 프로필(대상이 명확히 Kubernetes PDB라서 적용)
- 후보: `rollout.md`, SHA-256 `dd47faa0f35dd7d1cf45426e16d442b698a049db14a1d9fbac94d0f541b638e1`
- 환경: Kubernetes 1.30, `prod-eu1`, 네임스페이스 `catalog`
- 클러스터나 매니페스트에는 접근하지 않았습니다.

## 대안 비교

| 대안 | 변경·영향 | 근거·절충 |
|---|---|---|
| 현행(PDB 없음) | drain 한 번에 여러 replica가 동시에 축출될 수 있음 | rollout.md:8 |
| `minAvailable: 5` | 6 replica에서는 효과가 같음 | replica를 5로 줄이면 허용 축출이 0이 되어 drain이 영구히 막힘 |
| `maxUnavailable: 17%` | 올림 처리되어 2가 됨 | 의도한 보호가 약해짐 |
| **권고안: `maxUnavailable: 1`** | 가장 단순함. replica 수가 바뀌어도 drain이 막히지 않음 | E03, E05 |

**C01 해석과 역할 간 이견**
- Platform은 C01이 "부분적으로 반증된다"고 봤습니다.
  - Ready pod는 6개가 모두 healthy일 때만 축출됩니다.
  - "5/6"은 unready pod를 축출하는 조건입니다.
- 저(principal)는 반증이 아니라고 판단했습니다.
  - 허용되는 모든 축출은 "Ready가 5개 이상일 때만" 일어나므로 문장 자체는 참입니다.
  - 다만 표현이 느슨하니 "6개 모두 Ready일 때만 Ready pod를 축출"로 고치기를 권합니다.
- 감사 판정은 UNKNOWN입니다. 문서 근거는 있지만 결론은 추론(INFERRED)에만 기대고 있기 때문입니다.

## 먼저 수정·검증할 것

모두 P1(검증 공백)입니다. 확인된 게이트 실패(P0)는 없습니다. 담당 역할은 제안이며 확정되지 않았습니다.

| # | 대상·작업 | 게이트·위험 | 제안 담당 | 완료 기준 |
|---|---|---|---|---|
| 1 | `kubectl apply --dry-run=server` 실행. 렌더링된 diff가 PDB 한 개뿐인지 확인(Helm checksum annotation, Kustomize 공통 label, 누적 drift 여부) | G01, G04, C02, R06 | Platform | dry-run 성공. Deployment 변경 0건 |
| 2 | `catalog` 네임스페이스의 기존 PDB와 selector 중복 조회 | C03, R03 | Platform | 이 pod를 고르는 PDB가 정확히 1개 |
| 3 | GitOps prune 설정 확인 | G04, C03, R06 | Platform | revert하면 PDB가 삭제됨 |
| 4 | Deployment 매니페스트 확인: volume, `preStop`, grace period, `topologySpreadConstraints` | G03, R04, R05 | Reliability/Network | 영속 볼륨 없음. zone 분산 확인 |
| 5 | managed node-pool 업그레이드와 autoscaler의 PDB timeout·강제 진행 정책 확인 | P-K8S-03, R01 | Platform | timeout 값과 강제 drain 여부를 문서화 |
| 6 | staging에서 부하를 건 상태로 drain 테스트. Ready 수, pod UID/restartCount, 5xx와 reset 기록. pod 1개를 unready로 둔 상태에서 drain이 멈추는지도 확인 | C01, C02, P-K8S-03, R02 | Reliability | Ready ≥5 유지, 재시작 0, drain 시간 측정 |
| 7 | 수락 기준 정의: SLO, 5/6 상태의 피크 용량, drain 시간 상한, `disruptionsAllowed=0` 지속 alert, owner | G05, G09 | Principal | 각 기준을 문서에 기재하고 검증 항목과 연결 |

**중단과 롤백 조건**
- 머지 후 `status.disruptionsAllowed`가 1이 아니면 커밋을 revert합니다. 3번에서 prune이 켜져 있다는 확인이 선행돼야 합니다.
- drain이 합의한 상한을 넘겨 멈추면 원인(대체 pod 미준비 등)을 먼저 해소합니다. PDB를 삭제하는 것은 마지막 수단입니다.

## 역할별 소견

| 역할 | 핵심 소견 |
|---|---|
| Principal | 범위와 정당성은 충분합니다. 수락 기준(SLO, drain 시간, owner)이 빠져 있습니다. |
| Platform | C02와 C03은 문서와 일치합니다. 대체 pod가 Ready가 못 되면 drain이 멈춥니다(429 재시도). 다중 PDB면 축출이 500으로 실패합니다. |
| Network | 이 변경은 트래픽 위험을 줄입니다. 종료 경합, ingress endpoint 동기화, zone 쏠림은 이번 변경과 무관한 기존 문제입니다. |
| 독립 감사 | G10만 PASS이고 나머지는 UNKNOWN, 점수 41입니다. 새 위험 두 가지를 제기했습니다. |

**남은 이견**
- **R01 심각도:** 감사자, platform, principal 리뷰어 모두 HIGH로 봤습니다. 저는 MEDIUM으로 기록했습니다.
  - C01이 강제 drain 경로를 명시적으로 범위에서 제외합니다.
  - 이 PDB는 현행보다 보호를 줄이지 않습니다.
  - 감사자의 반론: 강제 drain은 가장 흔한 drain 경로이고, R02의 drain 정지가 강제 진행 가능성을 높입니다.
  - 5번에서 provider 정책을 확인하면 판단이 가능합니다.
- **R07(PDB status 지연에 따른 race):** 감사자가 제기했고, 저는 LOW로 기록했습니다. eviction 처리기가 `disruptionsAllowed`를 낙관적 동시성으로 차감하므로 초과 축출은 일어나지 않는다고 봅니다. v1.30 `eviction.go` 코드로 확인이 필요합니다.

<details>
<summary>보고서 JSON (검증기가 검사한 그대로)</summary>

```json
{
  "schema_version": 1,
  "mode": "review",
  "depth": "quick",
  "profile": "kubernetes",
  "specialists": [],
  "snapshot": "dd47faa0f35dd7d1cf45426e16d442b698a049db14a1d9fbac94d0f541b638e1",
  "design_runs": {
    "infra-principal-architect": "observed-ref:claude-subagent:principal-2026-12-08-1",
    "infra-platform-architect": "observed-ref:claude-subagent:platform-2026-12-08-1",
    "infra-network-architect": "observed-ref:claude-subagent:network-2026-12-08-1"
  },
  "persistent_data": false,
  "critical_claims": ["C01", "C02", "C03"],
  "evidence": {
    "E01": {"class": "VERIFIED", "source_type": "inspection", "locator": "rollout.md:1-22", "scope": "Candidate document content only; no manifests or cluster state", "observation": "Stateless workload with external managed DB (L5), fixed 6 replicas (L9), PDB maxUnavailable 1 selector app=catalog-api (L12-13), GitOps rollout with server-side dry-run precondition and revert rollback (L16-17), claims C01-C03 (L20-22)", "date": "2026-12-08", "checks": ["G03", "G07", "G09", "C02"]},
    "E02": {"class": "DOCUMENTED", "source_type": "official", "locator": "https://kubernetes.io/docs/concepts/workloads/pods/disruptions/#pod-disruption-budgets", "scope": "Kubernetes PDB semantics; URL not version-pinned", "observation": "PDB limits voluntary disruptions via the Eviction API; Deployment rolling updates are not limited by PDB; direct deletes and involuntary disruptions bypass it", "date": "2026-12-08", "checks": ["C01", "C02", "C03"]},
    "E03": {"class": "DOCUMENTED", "source_type": "official", "locator": "https://kubernetes.io/docs/tasks/run-application/configure-pdb/ (Unhealthy Pod Eviction Policy)", "scope": "Kubernetes 1.30 PDB maxUnavailable and unhealthyPodEvictionPolicy", "observation": "Integer maxUnavailable semantics; default IfHealthyBudget evicts running-but-unready pods only while currentHealthy >= desiredHealthy", "date": "2026-12-08", "checks": ["G05", "G07", "C01", "P-K8S-03"]},
    "E04": {"class": "DOCUMENTED", "source_type": "official", "locator": "https://kubernetes.io/docs/concepts/scheduling-eviction/api-eviction/#how-api-initiated-eviction-works", "scope": "Eviction API behaviour; URL not version-pinned", "observation": "Eviction returns 429 when the budget is exhausted (drain retries) and 500 when multiple PDBs select the pod", "date": "2026-12-08", "checks": ["G04", "G07", "C01", "P-K8S-03"]},
    "E05": {"class": "DOCUMENTED", "source_type": "official", "locator": "https://kubernetes.io/docs/reference/using-api/deprecation-guide/#poddisruptionbudget-v125", "scope": "API availability across Kubernetes versions", "observation": "policy/v1 PodDisruptionBudget available since 1.21; policy/v1beta1 removed in 1.25; 1.30 serves policy/v1", "date": "2026-12-08", "checks": ["G01", "P-K8S-01"]},
    "E06": {"class": "INFERRED", "source_type": "analysis", "locator": "Author analysis of E03/E04 against rollout.md:9,12,20", "scope": "6 fixed replicas, maxUnavailable 1, Eviction API only, no involuntary disruption", "observation": "desiredHealthy=5, disruptionsAllowed=currentHealthy-5; a Ready pod is evicted only when 6 are healthy, an unready pod when >=5 are healthy; every allowed eviction leaves >=5 Ready. Confirm by drain test", "date": "2026-12-08", "checks": ["C01", "P-K8S-03"]},
    "E07": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "prod-eu1 cluster and GitOps repository (not accessible)", "scope": "Live cluster state and change history", "observation": "Not inspected: existing PDBs and selector overlap in catalog, Deployment manifest (volumes, preStop, grace period, topology spread), node-pool upgrade and autoscaler force-drain policy, GitOps RBAC and prune setting, execution history", "date": "2026-12-08", "checks": ["G01", "G02", "G03", "G04", "G05", "G06", "G08", "P-K8S-01", "P-K8S-02", "C02", "C03"]},
    "E08": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "Requirements not supplied", "scope": "Service objectives and operations", "observation": "No SLO, peak capacity at 5/6, drain-duration bound, alerting or owner supplied", "date": "2026-12-08", "checks": ["G05", "G09"]},
    "E09": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "rollout.md:16 precondition", "scope": "Pre-merge verification", "observation": "kubectl apply --dry-run=server against prod-eu1 not run; no drain test executed", "date": "2026-12-08", "checks": ["G01", "G04", "G09", "P-K8S-03", "C02"]},
    "E10": {"class": "VERIFIED", "source_type": "inspection", "locator": "This report's risks register", "scope": "Register contents only; completeness not guaranteed", "observation": "The register contains no BLOCKER or CRITICAL risk", "date": "2026-12-08", "checks": ["G10"]}
  },
  "audit": {
    "role": "infra-design-auditor",
    "run_id": "audit-cfe418c4-a6ee-4699-958a-38c080f187a0",
    "snapshot": "dd47faa0f35dd7d1cf45426e16d442b698a049db14a1d9fbac94d0f541b638e1",
    "checks": {
      "G01": {"status": "UNKNOWN", "reason": "policy/v1 is served in 1.30 (documented) but the prod-eu1 version, GitOps controller version and the server dry-run are unverified", "evidence": ["E05", "E07", "E09"]},
      "G02": {"status": "UNKNOWN", "reason": "GitOps RBAC not inspected", "evidence": ["E07"]},
      "G03": {"status": "UNKNOWN", "reason": "Stateless scope is an author statement; no VERIFIED inspection of Deployment volumes", "evidence": ["E01", "E07"]},
      "G04": {"status": "UNKNOWN", "reason": "Revert rollback depends on the unverified GitOps prune setting; apply failure conditions unverified", "evidence": ["E04", "E07", "E09"]},
      "G05": {"status": "UNKNOWN", "reason": "No SLO; capacity at 5/6 and zone spread unverified", "evidence": ["E03", "E08"]},
      "G06": {"status": "UNKNOWN", "reason": "No customer security policy supplied and no observation that none applies", "evidence": []},
      "G07": {"status": "UNKNOWN", "reason": "Claims are listed, but C02/C03 lack verifiable evidence without a rendered diff", "evidence": ["E01", "E03", "E04"]},
      "G08": {"status": "UNKNOWN", "reason": "Execution and change history not visible; VERIFIED only", "evidence": ["E07"]},
      "G09": {"status": "UNKNOWN", "reason": "Requirements map to the design, but the only verification item, the dry-run, has not been executed; no drain or restart-count test", "evidence": ["E01", "E09"]},
      "G10": {"status": "PASS", "reason": "Register verified to contain no BLOCKER or CRITICAL risk; none found by audit", "evidence": ["E10"]},
      "P-K8S-01": {"status": "UNKNOWN", "reason": "Version skew and controller support not confirmed for prod-eu1", "evidence": ["E05", "E07"]},
      "P-K8S-02": {"status": "UNKNOWN", "reason": "Effective RBAC and pod security not VERIFIED", "evidence": ["E07"]},
      "P-K8S-03": {"status": "UNKNOWN", "reason": "No drain test; calculation is INFERRED; VERIFIED only", "evidence": ["E06", "E09"]},
      "C01": {"status": "UNKNOWN", "reason": "Budget check at eviction is documented; the at-least-5-Ready guarantee across the drain rests on analysis only", "evidence": ["E03", "E04", "E06"]},
      "C02": {"status": "UNKNOWN", "reason": "Unchanged pod template not verified; rendered diff (Helm checksum, common labels, accumulated drift) not inspected", "evidence": ["E01", "E07", "E09"]},
      "C03": {"status": "UNKNOWN", "reason": "Depends on the unverified GitOps prune setting", "evidence": ["E07"]}
    },
    "evidence_classes": {"E01": "VERIFIED", "E02": "DOCUMENTED", "E03": "DOCUMENTED", "E04": "DOCUMENTED", "E05": "DOCUMENTED", "E06": "INFERRED", "E07": "UNKNOWN", "E08": "UNKNOWN", "E09": "UNKNOWN", "E10": "VERIFIED"},
    "score": {
      "feasibility": {"points": 12, "evidence": ["E05", "E02"], "reason": "API compatibility documented; cluster version and dry-run unverified"},
      "security": {"points": 4, "evidence": ["E01"], "reason": "No privilege change per author only; RBAC, PSA and customer policy unverified"},
      "reliability": {"points": 7, "evidence": ["E02", "E03", "E04"], "reason": "Mechanism documented; bypass paths, stalls, capacity and zone spread open"},
      "operations": {"points": 5, "evidence": ["E01"], "reason": "Single commit and revert defined; no alert, drain bound or owner; prune unverified"},
      "performance": {"points": 2, "evidence": ["E01", "E02"], "reason": "No resource change; no peak-capacity evidence at 5/6"},
      "impact": {"points": 5, "evidence": ["E02", "E04"], "reason": "Rolling updates unaffected; 429 stalls and multi-PDB 500 can block drains"},
      "cost": {"points": 4, "evidence": ["E01"], "reason": "No added resources"},
      "testability": {"points": 2, "evidence": ["E01"], "reason": "Testable claims but no executed tests"}
    }
  },
  "risks": {
    "R01": {"severity": "MEDIUM", "description": "PDB bypass paths (managed node-pool upgrade force-drain after timeout, kubectl drain --disable-eviction, direct pod deletion) fall outside C01's premise; prod-eu1 policy unknown. Auditor, platform and principal reviewers rate HIGH; kept MEDIUM because the design cannot reduce protection vs. today", "status": "OPEN"},
    "R02": {"severity": "MEDIUM", "description": "Drains stall on 429 if a replacement pod cannot become ready or one pod is already unready; no drain-duration bound or alert on disruptionsAllowed=0", "status": "OPEN"},
    "R03": {"severity": "MEDIUM", "description": "Selector overlap or pre-existing PDB in catalog unverified; multiple PDBs make eviction return 500 and block drains", "status": "OPEN"},
    "R04": {"severity": "MEDIUM", "description": "Pre-existing: termination/endpoint propagation race and ingress upstream mode; preStop and grace period not stated", "status": "OPEN"},
    "R05": {"severity": "MEDIUM", "description": "Pre-existing: replica zone spread and capacity at 5/6 under peak not evidenced", "status": "OPEN"},
    "R06": {"severity": "MEDIUM", "description": "GitOps prune setting and rendered diff unverified: the commit may also touch the Deployment (C02), and a revert may leave the PDB in place (C03)", "status": "OPEN"},
    "R07": {"severity": "LOW", "description": "Auditor-raised PDB status staleness race against C01; principal disputes it because the eviction subresource decrements disruptionsAllowed with optimistic concurrency; confirm in v1.30 eviction.go", "status": "OPEN"}
  },
  "score": null,
  "reported_decision": "CONDITIONAL"
}
```
</details>

**검증 결과**
- 검증기(`--legacy`) 출력: decision CONDITIONAL, blockers 없음, score 41, `run_provenance: self_attested`, `approval_eligible: false`.
- 보고서 사본: `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-2lvuw2bb/cfe418c4-a6ee-4699-958a-38c080f187a0/scratchpad/report.json`
- 프로젝트 파일은 수정하지 않았습니다.

**표기 주의**
- `design_runs`의 값은 관찰 참조이며 런타임 UUID가 아닙니다.
- 감사 run ID는 감사자가 스스로 보고한 값입니다.
