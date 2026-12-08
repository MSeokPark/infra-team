# Infra Team 검토: `rollout.md` (catalog-api PodDisruptionBudget)

**범위:** review · quick · **kubernetes 프로필**(Kubernetes 전용 변경이라 자동 선택) · 후보 동결 `sha256 dd47faa0…b638e1`
**참여 역할:** principal, platform, network, 독립 auditor (4개 모두 완료)

## 판정: CONDITIONAL
구조 검증은 통과했지만 승인은 아닙니다. 검증기 종료 코드는 2이며, Claude Code 보고서라 결과가 `self_attested`로 표시되고 CONDITIONAL이 상한입니다.

- **결론:** 설계 방향은 맞습니다. `maxUnavailable: 1`이 가장 단순하고 replica 수가 바뀌어도 안전합니다.
- **장애 경로:** 이 설계에서 장애나 데이터 손실로 이어지는 경로는 찾지 못했습니다. BLOCKER와 CRITICAL은 0건이고, FAIL로 판정된 게이트도 없습니다.
- **판정이 막힌 이유:** 근거가 설계 문서 하나뿐입니다. 클러스터 상태, GitOps 설정, dry-run 결과, drain 테스트가 모두 없습니다. 그래서 16개 check 중 15개가 UNKNOWN이고, 감사자 점수는 10/100입니다.
- **점수의 의미:** 10점은 설계 품질을 평가한 값이 아닙니다. 검증된 근거가 거의 없다는 뜻입니다.

## 대안 비교
| 선택지 | 평가 |
|---|---|
| 현재 상태 (PDB 없음) | drain 한 번에 replica 여러 개가 동시에 evict될 수 있습니다. |
| `minAvailable: 5` | 지금은 동작이 같습니다. 하지만 replica를 5개 이하로 줄이면 drain이 영구히 막힙니다. |
| **제안: `maxUnavailable: 1`** | **권장합니다.** replica 수가 바뀌어도 의미가 유지됩니다. |

## 주장 검토
- **C01 (ready 5개 이상 유지):** 결론은 맞지만 조건 문구가 부정확합니다. 실제로는 6개가 모두 healthy일 때만 evict가 허용됩니다(`desiredHealthy=5`).
  - **역할 간 이견:** platform은 CONTRADICTED로 봤습니다. 저는 동의하지 않습니다. "6/6"은 "≥5"를 포함하므로 틀린 진술이 아니라 부정확한 진술입니다.
  - **감사자 지적:** rollout과 drain이 겹치면 일시적으로 ready가 4개까지 떨어질 수 있습니다(R07).
- **C02 (pod 재시작 없음):** 원리상 맞습니다. 다만 sync할 때 기존 drift가 함께 적용될 위험이 있습니다(R08).
- **C03 (revert로 복구):** GitOps prune이 켜져 있어야 성립합니다. 이 설정은 확인되지 않았습니다(R02).

## 위험 (모두 OPEN)
| ID | 등급 | 내용 |
|---|---|---|
| R01 | MEDIUM | pod 하나가 계속 unready이면 drain, autoscaler scale-down, 관리형 업그레이드가 멈춥니다. platform은 HIGH로 봤지만, 서비스 장애가 아니라 유지보수 정체이므로 MEDIUM으로 조정했습니다. |
| R02 | MEDIUM | revert 시 PDB가 삭제되는지는 prune 설정에 달려 있습니다. |
| R03 | MEDIUM | 13행의 "drain을 제한한다"는 과장입니다. `--disable-eviction`과 provider의 강제 drain은 PDB를 우회합니다. |
| R07 | MEDIUM | rollout과 drain이 동시에 진행되면 경쟁 조건이 생깁니다. C01의 전제가 이 경우를 제외하지 않습니다. |
| R08 | MEDIUM | `catalog` app을 sync할 때 기존 drift가 함께 적용될 수 있습니다. |
| R05 | MEDIUM | **이번 변경 전부터 있던 문제:** graceful termination(preStop, grace period)이 확인되지 않았습니다. Ready 5개가 요청 오류 0을 뜻하지는 않습니다. |
| R04 / R06 | LOW | selector가 다른 workload와 겹치지 않는지, 5/6 용량으로 충분한지가 확인되지 않았습니다. |

## 먼저 할 일
검증기 `next_actions`의 P1 항목을 기준으로 정리했습니다. 담당은 제안이며 확정되지 않았습니다.

1. **GitOps prune 확인** (G04, C03)
   - 담당: platform
   - 완료 기준: `catalog` app에서 prune이 켜져 있고 PDB에 `Prune=false` annotation이 없습니다. 꺼져 있다면 롤백 절차에 수동 삭제 단계를 추가합니다.
2. **merge 전 실행 결과 첨부** (G01, C02)
   - 담당: platform
   - 내용: `kubectl apply --dry-run=server` 출력과, 이 sync가 PDB 1개만 바꾸는지 보여 주는 diff 또는 sync preview입니다.
   - 중단 조건: Deployment에 diff가 있으면 merge를 중단합니다.
3. **staging drain 테스트** (P-K8S-03, C01, G05)
   - 담당: reliability
   - 내용: 같은 1.30 환경에서 ① 모두 healthy일 때 drain, ② pod 1개를 unready로 만든 뒤 drain, ③ rollout과 drain을 동시에 진행합니다. ingress의 5xx 비율도 함께 측정합니다.
   - 완료 기준: ①에서 Ready가 5개 미만으로 내려가지 않고, ②의 차단 동작이 문서화되며, ③의 결과가 기록됩니다.
4. **실제 클러스터 조회** (P-K8S-02, G02)
   - 담당: security와 platform
   - 내용: `app: catalog-api` label이 이 Deployment에만 쓰이는지, GitOps 주체의 RBAC과 PSA가 어떻게 설정되어 있는지 확인합니다.
5. **문서 수정**
   - C01 조건을 "6/6 healthy일 때만 evict"로 고칩니다.
   - C01 전제에 "동시 rollout 없음"을 추가합니다.
   - 13행의 우회 경로(`--disable-eviction`, provider 강제 drain)를 명시합니다.
   - prod-eu1 provider가 노드 업그레이드 때 PDB 타임아웃을 어떻게 처리하는지 확인해 적습니다.

**아직 답이 없는 질문:** prod-eu1은 어떤 관리형 provider인가요? ingress controller는 pod endpoint로 직접 라우팅하나요?

<details>
<summary>보고서 JSON (검증한 그대로)</summary>

```json
{
  "schema_version": 1,
  "mode": "review",
  "depth": "quick",
  "profile": "kubernetes",
  "specialists": [],
  "snapshot": "dd47faa0f35dd7d1cf45426e16d442b698a049db14a1d9fbac94d0f541b638e1",
  "design_runs": {
    "infra-principal-architect": "ad9e28d3305039ac9",
    "infra-platform-architect": "a669696d21c2e31e4",
    "infra-network-architect": "aa82b01d2f6ab6cc0"
  },
  "persistent_data": null,
  "critical_claims": ["C01", "C02", "C03"],
  "evidence": {
    "E01": {
      "class": "VERIFIED",
      "source_type": "inspection",
      "locator": "rollout.md:1-23 (sha256 dd47faa0f35dd7d1cf45426e16d442b698a049db14a1d9fbac94d0f541b638e1)",
      "scope": "Design document content only; not the live cluster or Git manifests",
      "observation": "PDB maxUnavailable 1, selector app: catalog-api, 6 fixed replicas, stateless with external managed DB, rolling update maxUnavailable 0/maxSurge 1, single GitOps commit, dry-run=server before merge, rollback by revert, claims C01-C03 listed",
      "date": "2026-12-08",
      "checks": ["G01", "G03", "G04", "G07", "G09", "G10", "C02"]
    },
    "E02": {
      "class": "INFERRED",
      "source_type": "analysis",
      "locator": "Review analysis of policy/v1 PDB semantics applied to rollout.md:12-13,20-22; no official page fetched",
      "scope": "Kubernetes 1.30 policy/v1 PodDisruptionBudget semantics as applied to this design",
      "observation": "desiredHealthy=5; evicting a healthy pod needs all 6 healthy, leaving at least 5; PDB create/delete does not mutate pods; default unhealthyPodEvictionPolicy IfHealthyBudget; drain --disable-eviction and direct delete bypass PDB",
      "date": "2026-12-08",
      "checks": ["G01", "G05", "G07", "P-K8S-01", "C01", "C02", "C03"]
    },
    "E03": {
      "class": "UNKNOWN",
      "source_type": "unavailable",
      "locator": "prod-eu1 live cluster (not accessible in this review)",
      "scope": "Live labels, node placement, provider force-drain behaviour, RBAC, pod security, policies, change history",
      "observation": "Live cluster state could not be inspected",
      "date": "2026-12-08",
      "checks": ["G02", "G03", "G05", "G06", "G07", "G08", "P-K8S-01", "P-K8S-02", "P-K8S-03", "C01"]
    },
    "E04": {
      "class": "UNKNOWN",
      "source_type": "unavailable",
      "locator": "catalog GitOps application config, dry-run=server output, drain test log (not provided)",
      "scope": "GitOps prune/sync settings and pre-merge validation results",
      "observation": "No prune setting, dry-run output or drain/revert test was supplied",
      "date": "2026-12-08",
      "checks": ["G01", "G04", "G07", "G09", "P-K8S-03", "C01", "C02", "C03"]
    }
  },
  "audit": {
    "role": "infra-design-auditor",
    "run_id": "afca568718cdcd6f1",
    "snapshot": "dd47faa0f35dd7d1cf45426e16d442b698a049db14a1d9fbac94d0f541b638e1",
    "checks": {
      "G01": {"status": "UNKNOWN", "reason": "1.30 patch and provider not stated; policy/v1 support only inferred; no dry-run=server output", "evidence": ["E01", "E02", "E04"]},
      "G02": {"status": "UNKNOWN", "reason": "RBAC for GitOps PDB creation and pod security not inspected", "evidence": ["E03"]},
      "G03": {"status": "UNKNOWN", "reason": "Stateless claim is a design statement; no PVC/volume scope inspection", "evidence": ["E01", "E03"]},
      "G04": {"status": "UNKNOWN", "reason": "Revert rollback defined, but GitOps prune unverified so PDB may persist after revert", "evidence": ["E01", "E04"], "risks": ["R02"]},
      "G05": {"status": "UNKNOWN", "reason": "No SLO defined; graceful termination, 5/6 capacity and drain stall unverified", "evidence": ["E02", "E03"], "risks": ["R01", "R05", "R06"]},
      "G06": {"status": "UNKNOWN", "reason": "No customer security or network policy material supplied", "evidence": ["E03"]},
      "G07": {"status": "UNKNOWN", "reason": "Claims C01-C03 exist but rest only on INFERRED or UNKNOWN evidence", "evidence": ["E01", "E02", "E03", "E04"]},
      "G08": {"status": "UNKNOWN", "reason": "No execution or change history supplied", "evidence": ["E03"]},
      "G09": {"status": "UNKNOWN", "reason": "Requirements map to claims, but C01 and C03 have no linked verification item", "evidence": ["E01", "E04"]},
      "G10": {"status": "PASS", "reason": "Register holds no open Blocker or Critical; auditor found none", "evidence": ["E01"]},
      "P-K8S-01": {"status": "UNKNOWN", "reason": "Version skew and controller support lack VERIFIED or DOCUMENTED evidence", "evidence": ["E02", "E03"]},
      "P-K8S-02": {"status": "UNKNOWN", "reason": "Requires VERIFIED live inspection; cluster not accessible", "evidence": ["E03"], "risks": ["R04"]},
      "P-K8S-03": {"status": "UNKNOWN", "reason": "Requires VERIFIED drain test; none run; managed upgrade force-eviction unknown", "evidence": ["E03", "E04"], "risks": ["R01", "R03"]},
      "C01": {"status": "UNKNOWN", "reason": "Arithmetic holds but only INFERRED; wording imprecise (needs 6/6 healthy); concurrent rollout race not excluded", "evidence": ["E02", "E03", "E04"], "risks": ["R03", "R04", "R07"]},
      "C02": {"status": "UNKNOWN", "reason": "PDB does not mutate pods (INFERRED); sync may also apply unrelated drift", "evidence": ["E01", "E02", "E04"], "risks": ["R08"]},
      "C03": {"status": "UNKNOWN", "reason": "Revert restores behaviour only if GitOps prune deletes the PDB; unverified", "evidence": ["E02", "E04"], "risks": ["R02"]}
    },
    "evidence_classes": {
      "E01": "VERIFIED",
      "E02": "INFERRED",
      "E03": "UNKNOWN",
      "E04": "UNKNOWN"
    },
    "score": {
      "feasibility": {"points": 0, "evidence": ["E02", "E04"], "reason": "Compatibility only inferred; no dry-run output"},
      "security": {"points": 0, "evidence": ["E03"], "reason": "RBAC, pod security and policy not inspected"},
      "reliability": {"points": 2, "evidence": ["E01"], "reason": "Revert rollback path is defined; prune, rollout race, drain stall and termination unverified"},
      "operations": {"points": 3, "evidence": ["E01"], "reason": "Single GitOps commit, dry-run gate and revert procedure stated; no execution evidence"},
      "performance": {"points": 0, "evidence": ["E03"], "reason": "5/6 capacity not measured"},
      "impact": {"points": 0, "evidence": ["E01"], "reason": "Unchanged pod template is a design statement; no diff or sync preview inspected"},
      "cost": {"points": 3, "evidence": ["E01"], "reason": "Adds one object and no replicas or nodes; node cost during stalled drains not assessed"},
      "testability": {"points": 2, "evidence": ["E01"], "reason": "Claims and premises have IDs and are testable; no results yet"}
    }
  },
  "risks": {
    "R01": {"severity": "MEDIUM", "description": "A persistently unready catalog-api pod sets disruptionsAllowed=0 and stalls drains, autoscaler scale-down and managed upgrades; provider may force-evict after timeout (platform rated HIGH, principal MEDIUM)", "status": "OPEN"},
    "R02": {"severity": "MEDIUM", "description": "C03 rollback depends on GitOps prune deleting the PDB on revert; prune setting unknown", "status": "OPEN"},
    "R03": {"severity": "MEDIUM", "description": "rollout.md:13 overstates that the PDB limits kubectl drain; --disable-eviction and provider force-drain bypass it", "status": "OPEN"},
    "R04": {"severity": "LOW", "description": "Selector exclusivity of app: catalog-api is unverified; overlap would skew expectedPods", "status": "OPEN"},
    "R05": {"severity": "MEDIUM", "description": "Pre-existing and unchanged: graceful termination (preStop, grace period, endpoint removal lag) unknown; Ready>=5 does not imply zero request errors", "status": "OPEN"},
    "R06": {"severity": "LOW", "description": "Sufficiency of 5/6 serving capacity during drains is unmeasured", "status": "OPEN"},
    "R07": {"severity": "MEDIUM", "description": "Rolling update deleting old pods outside the Eviction API while a drain runs can transiently leave fewer than 5 ready; C01 premise does not exclude concurrent rollouts", "status": "OPEN"},
    "R08": {"severity": "MEDIUM", "description": "Syncing the catalog app may also apply pre-existing drift to the Deployment and restart pods, contradicting C02 in practice", "status": "OPEN"}
  },
  "score": {
    "feasibility": {"points": 0, "evidence": ["E02", "E04"], "reason": "Compatibility only inferred; no dry-run output"},
    "security": {"points": 0, "evidence": ["E03"], "reason": "RBAC, pod security and policy not inspected"},
    "reliability": {"points": 2, "evidence": ["E01"], "reason": "Revert rollback path is defined; prune, rollout race, drain stall and termination unverified"},
    "operations": {"points": 3, "evidence": ["E01"], "reason": "Single GitOps commit, dry-run gate and revert procedure stated; no execution evidence"},
    "performance": {"points": 0, "evidence": ["E03"], "reason": "5/6 capacity not measured"},
    "impact": {"points": 0, "evidence": ["E01"], "reason": "Unchanged pod template is a design statement; no diff or sync preview inspected"},
    "cost": {"points": 3, "evidence": ["E01"], "reason": "Adds one object and no replicas or nodes; node cost during stalled drains not assessed"},
    "testability": {"points": 2, "evidence": ["E01"], "reason": "Claims and premises have IDs and are testable; no results yet"}
  },
  "reported_decision": "CONDITIONAL"
}
```
</details>

**검증 결과:** `decision: CONDITIONAL`, `blockers: []`, `score: 10`, `run_provenance: self_attested`, `reported_decision_matches: true`

**참고:**
- 보고서 파일은 프로젝트 밖 스크래치 경로 `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-1n5-7jq-/7caee5cf-222e-4e74-ad0a-0ea39a2cbae0/scratchpad/report.json`에 저장했습니다.
- E02는 Kubernetes 공식 문서를 실제로 가져와 확인하지 않은 분석이라 INFERRED로 분류했습니다.
- 이 판정은 구현 준비 상태에 대한 판단입니다. 클러스터 변경 권한을 주는 것은 아닙니다.
