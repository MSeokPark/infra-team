# Infra Team · `catalog-api` PodDisruptionBudget 추가 (rollout.md)

**결정: CONDITIONAL (보완 필요).** 검증기의 구조 검사는 통과했지만, 이것은 승인이 아닙니다. 검증기 종료 코드는 2이고, 기재한 판정과 계산된 판정이 일치합니다. 다만 Claude Code에서 만든 schema 1 보고서라 판정이 CONDITIONAL로 제한되며, 이 보고서로는 APPROVE를 낼 수 없습니다.

**권고 방향:** 설계 방향은 그대로 진행해도 됩니다. 지금은 PDB가 없어서 drain 한 번에 여러 replica가 동시에 빠질 수 있으니, PDB를 넣는 쪽이 분명히 낫습니다. 확인된 FAIL과 BLOCKER/CRITICAL 위험은 없습니다. 다만 16개 항목이 모두 UNKNOWN입니다. 근거가 설계 문서와 추론뿐이고 클러스터나 GitOps에서 직접 확인한 것이 없기 때문입니다. 머지 전에 아래 P1 세 가지(prune, 기존 PDB, 동기화 diff)부터 확인하세요.

**범위:**
- 검토 조건: review, quick, `kubernetes` 프로필. 요청 내용이 쿠버네티스 PDB라서 이 프로필을 골랐습니다.
- 후보 SHA-256: `dd47faa0f35dd7d1cf45426e16d442b698a049db14a1d9fbac94d0f541b638e1`
- 대상: K8s 1.30, `prod-eu1`
- 근거로 쓴 것은 설계 문서뿐입니다. 클러스터, 매니페스트, GitOps 저장소에는 접근하지 않았고 테스트도 실행하지 않았습니다.

## 대안 비교

| 대안 | 변경·영향 | 근거·절충 |
|---|---|---|
| 현행 (PDB 없음) | drain할 때 여러 pod가 한꺼번에 축출될 수 있음 | rollout.md:8 |
| 최소 변경 (`maxUnavailable: 1` PDB) | 이번 후보안. 축출은 Ready가 6개일 때만 허용되고, 축출 후에도 5개 이상이 남음 | E02 (INFERRED). `minAvailable: 5`로 써도 replica가 6개로 고정이라 결과는 같음 |
| 권고안 | 위 최소 변경에 문구 정정, 롤백 절차 보완, 사전 확인 단계를 추가 | 아래 수정·검증 계획 참고 |

수용 기준은 제가 제안한 것이고 담당자 확인이 필요합니다.
- drain 중 Ready replica가 5개 이상 유지됨
- 적용해도 pod가 재시작되지 않음
- 롤백하면 현재 동작으로 돌아감

drain 중 요청 오류에 대한 SLO는 정해져 있지 않습니다.

## 수정·검증 계획

| 우선순위 | 대상·수정 방향 | 게이트·근거 | 담당 역할 (제안) | 완료 기준 |
|---|---|---|---|---|
| P1 | `catalog` GitOps 앱의 prune 설정을 확인. 꺼져 있으면 롤백 절차에 `kubectl delete pdb catalog-api -n catalog`를 명시 | G04, C03, R01, E04 | platform | non-prod에서 revert한 뒤 `kubectl get pdb -n catalog`에 PDB가 없음 |
| P1 | 동기화 전에 `argocd app diff`(또는 flux diff)로 변경 내용이 PDB 하나뿐인지 확인 | C02, E03 | platform | diff에 PDB 1건만 나옴. 다른 drift가 있으면 중단 |
| P1 | `kubectl get pdb -A`로 `app: catalog-api`를 선택하는 PDB가 이것 하나뿐인지 확인. pod가 영역별로 어떻게 퍼져 있는지도 확인 | P-K8S-03, R05, E05 | platform | 겹치는 PDB 0개. 영역 분포를 기록 |
| P1 | 적용 후 `status`가 `expectedPods=6`, `desiredHealthy=5`, `disruptionsAllowed=1`인지 확인. staging에서 drain을 시험 | C01, G05, E02 | reliability | 6개 Ready일 때 1, 5개 Ready일 때 0. drain 동안 Ready가 5개 이상 |
| P1 | 관리형 업체의 노드 업그레이드 drain 타임아웃과 강제 축출 정책을 확인 | R02, P-K8S-03 | platform | 업체와 타임아웃 값을 기록하고 운영 절차서에 반영 |
| P1 | C01 문구 정정: "6개 모두 Ready일 때만 축출하며, 축출 후 5개 이상 남음" | R04, G07 | principal (문서 작성자) | 문서 수정 후 새 스냅샷을 만들어 재검토 |
| P1 | GitOps 서비스 계정에 PDB 생성 권한이 있는지 확인 (`kubectl auth can-i create poddisruptionbudgets -n catalog --as <sa>`). 버전과 업체 정보도 수집 | G01, G02, P-K8S-01, P-K8S-02 | security / platform | 권한 확인 결과와 버전 정보를 기록 |
| P1 | Deployment에 volume과 PVC가 없는지 확인 | G03 | reliability | 매니페스트를 검사해 영속 데이터가 없음을 확인 |

- **중단 조건:** 서버 측 dry-run이 실패하거나, diff에 PDB 외의 변경이 있으면 중단합니다. 적용 후 drain이 정체되면 PDB를 삭제합니다. prune 설정에 따라 revert만으로 지워질 수도 있고 직접 삭제해야 할 수도 있습니다.
- **범위 밖 (R03, 기존 문제):** preStop, 종료 유예 시간, ingress의 endpoint 전파 방식이 확인되지 않았습니다. C01은 Ready 용량만 보장하고 요청 오류가 없다는 보장은 아닙니다. 문서에 이 점을 명시하세요.

## 역할별 소견과 이견

| 검토 (run ID) | 소견·이견 |
|---|---|
| Principal (`a5a80c20991c58f81`) | C01 문구를 CONTRADICTED로 봄. prune 위험을 HIGH로 평가 |
| Platform (`aae7c9486c79d4e5c`) | C01 결론은 맞고 문구만 부정확하다고 봄(LOW). 1.30의 기본 축출 정책 `IfHealthyBudget` 기준. drain 정체 위험은 조건부 HIGH |
| Network (`acc5ae73cefa91821`) | 새로 생기는 네트워크 경로는 없음. 종료 경로와 영역 분산이 확인되지 않았다고 지적 |
| Auditor (`ac35658a5e521a2e1`) | FAIL 없음, 16개 항목 모두 UNKNOWN, 점수 12/100. R01을 HIGH로 올려야 한다고 봄 |

**이견 처리:**
- C01 "only when at least 5 ready": "6개 Ready"이면 "5개 이상 Ready"도 성립하므로, 이 문구는 틀린 조건이 아니라 느슨한 필요조건입니다. 그래서 반례(CONTRADICTED)가 아니라 LOW로 기록했습니다. 감사자도 같은 판단입니다.
- R01: 롤백이 실패해도 drain이 느려질 뿐 장애나 데이터 유실로 이어지지 않으므로 MEDIUM으로 유지했습니다. Principal과 감사자의 HIGH 의견은 보고서에 그대로 남겼습니다. 어느 쪽으로 판단해도 결정은 같습니다.

감사 점수 12점은 schema 1에서는 판정 기준으로 쓰이지 않습니다. 하지만 근거가 부족하다는 점을 그대로 보여 줍니다.

<details>
<summary>검증한 보고서 JSON (원본 그대로)</summary>

```json
{
  "schema_version": 1,
  "mode": "review",
  "depth": "quick",
  "profile": "kubernetes",
  "specialists": [],
  "snapshot": "dd47faa0f35dd7d1cf45426e16d442b698a049db14a1d9fbac94d0f541b638e1",
  "design_runs": {
    "infra-principal-architect": "a5a80c20991c58f81",
    "infra-platform-architect": "aae7c9486c79d4e5c",
    "infra-network-architect": "acc5ae73cefa91821"
  },
  "persistent_data": false,
  "critical_claims": ["C01", "C02", "C03"],
  "evidence": {
    "E01": {"class": "VERIFIED", "source_type": "inspection", "locator": "rollout.md:1-23", "scope": "Candidate text only; not the live cluster or GitOps repo", "observation": "Design adds one policy/v1 PDB catalog-api (maxUnavailable 1, selector app: catalog-api) in ns catalog on K8s 1.30; states stateless service with external managed DB, 6 fixed replicas, no HPA, Deployment maxUnavailable 0 / maxSurge 1, server-side dry-run precondition, rollback by git revert; lists claims C01-C03.", "date": "2026-12-08", "checks": ["G03", "G07", "G09"]},
    "E02": {"class": "INFERRED", "source_type": "analysis", "locator": "Reviewer analysis of policy/v1 disruption controller (principal a5a80c20991c58f81, platform aae7c9486c79d4e5c); upstream docs not fetched this session", "scope": "K8s 1.30, maxUnavailable 1, expectedPods 6", "observation": "desiredHealthy=5, disruptionsAllowed=currentHealthy-5; eviction admitted only when all 6 pods are Ready, leaving >=5. unhealthyPodEvictionPolicy unset -> IfHealthyBudget default in 1.30. Confirm via kubernetes.io PDB docs and status.disruptionsAllowed.", "date": "2026-12-08", "checks": ["C01", "G05", "P-K8S-03"]},
    "E03": {"class": "INFERRED", "source_type": "analysis", "locator": "Reviewer analysis (principal, platform)", "scope": "PDB create/delete in ns catalog", "observation": "Creating or deleting a PDB does not mutate the Deployment pod template, so no rollout or pod restart is triggered. Not verified against the GitOps app diff.", "date": "2026-12-08", "checks": ["C02", "C03", "G04"]},
    "E04": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "GitOps application `catalog` sync policy (not supplied)", "scope": "Rollback path", "observation": "Prune setting unknown; Argo CD automated.prune defaults false, Flux depends on spec.prune, so revert may not delete the PDB.", "date": "2026-12-08", "checks": ["C03", "G04"]},
    "E05": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "Live prod-eu1 cluster (no access)", "scope": "Cluster state", "observation": "Not observed: existing PDBs/selector overlap, pod zone spread, managed provider and node-upgrade drain timeout, RBAC/Pod Security, CNI/controller versions.", "date": "2026-12-08", "checks": ["G01", "G02", "G06", "P-K8S-01", "P-K8S-02", "P-K8S-03"]},
    "E06": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "Deployment termination settings and ingress backend config (not supplied)", "scope": "Traffic during eviction", "observation": "preStop, terminationGracePeriodSeconds and ingress EndpointSlice handling not described.", "date": "2026-12-08", "checks": ["G05"]},
    "E07": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "Change/execution history (none; change not applied)", "scope": "Authorized change scope", "observation": "No execution record exists to compare against the approved scope.", "date": "2026-12-08", "checks": ["G08"]},
    "E08": {"class": "VERIFIED", "source_type": "inspection", "locator": "This report's risks R01-R05, compiled from principal, platform and network reviews", "scope": "Risk register at snapshot dd47faa0", "observation": "Register contains no BLOCKER or CRITICAL risk; R01-R05 OPEN at MEDIUM/LOW.", "date": "2026-12-08", "checks": ["G10"]}
  },
  "audit": {
    "role": "infra-design-auditor",
    "run_id": "ac35658a5e521a2e1",
    "snapshot": "dd47faa0f35dd7d1cf45426e16d442b698a049db14a1d9fbac94d0f541b638e1",
    "checks": {
      "G01": {"status": "UNKNOWN", "reason": "prod-eu1 version, provider and controller versions not observed; no documented policy/v1 support evidence cited", "evidence": ["E05"]},
      "G02": {"status": "UNKNOWN", "reason": "RBAC for the GitOps identity to create PDBs and Pod Security not observed", "evidence": ["E05"]},
      "G03": {"status": "UNKNOWN", "reason": "Stateless/external DB is the candidate's claim; no manifest inspection showing absence of volumes/PVCs", "evidence": ["E01"]},
      "G04": {"status": "UNKNOWN", "reason": "Rollback depends on unverified GitOps prune; if prune is off, revert leaves the PDB (R01)", "evidence": ["E03", "E04"]},
      "G05": {"status": "UNKNOWN", "reason": "No request-error SLO; >=5 Ready rests on INFERRED arithmetic; termination path unknown", "evidence": ["E02", "E06"]},
      "G06": {"status": "UNKNOWN", "reason": "No customer security or network policy evidence", "evidence": ["E05"]},
      "G07": {"status": "UNKNOWN", "reason": "C01-C03 listed but evidence is INFERRED or UNKNOWN, without doc URL/version locators", "evidence": ["E01"]},
      "G08": {"status": "UNKNOWN", "reason": "No execution or change history to compare with approved scope", "evidence": ["E07"]},
      "G09": {"status": "UNKNOWN", "reason": "Requirements map to C01-C03 but are owner-unconfirmed; only dry-run verification, no drain or revert test", "evidence": ["E01"]},
      "G10": {"status": "UNKNOWN", "reason": "No open BLOCKER/CRITICAL, but register completeness and R01 severity dispute unresolved", "evidence": ["E08"]},
      "P-K8S-01": {"status": "UNKNOWN", "reason": "Version skew and CNI/controller versions not observed", "evidence": ["E05"]},
      "P-K8S-02": {"status": "UNKNOWN", "reason": "Effective RBAC and Pod Security not VERIFIED", "evidence": ["E05"]},
      "P-K8S-03": {"status": "UNKNOWN", "reason": "Needs VERIFIED; E02 is INFERRED and PDB overlap, drain timeout and upgrade order unobserved (R02, R05)", "evidence": ["E02", "E05"]},
      "C01": {"status": "UNKNOWN", "reason": "Arithmetic appears sound but lacks official doc or test; imprecise wording (R04) is not a counterexample", "evidence": ["E02"]},
      "C02": {"status": "UNKNOWN", "reason": "INFERRED only; a sync of the same app could apply other pending drift and restart pods", "evidence": ["E03"]},
      "C03": {"status": "UNKNOWN", "reason": "Prune setting unknown, so revert may not delete the PDB (R01)", "evidence": ["E03", "E04"]}
    },
    "evidence_classes": {"E01": "VERIFIED", "E02": "INFERRED", "E03": "INFERRED", "E04": "UNKNOWN", "E05": "UNKNOWN", "E06": "UNKNOWN", "E07": "UNKNOWN", "E08": "VERIFIED"},
    "score": {
      "feasibility": {"points": 0, "evidence": [], "reason": "No VERIFIED/DOCUMENTED compatibility evidence"},
      "security": {"points": 0, "evidence": [], "reason": "RBAC and policy unverified"},
      "reliability": {"points": 0, "evidence": [], "reason": "C01 only INFERRED; rollback restoration unverified"},
      "operations": {"points": 3, "evidence": ["E01"], "reason": "Single-commit rollback and dry-run precondition present in design; prune and drain-stall risks open"},
      "performance": {"points": 0, "evidence": [], "reason": "No SLO or measurement"},
      "impact": {"points": 3, "evidence": ["E01"], "reason": "Design adds one object and no template change; actual sync diff and upgrade-stall impact unverified"},
      "cost": {"points": 4, "evidence": ["E01"], "reason": "No added resources; node-upgrade delay cost unknown"},
      "testability": {"points": 2, "evidence": ["E01"], "reason": "Server-side dry-run stated; no drain or revert test plan"}
    }
  },
  "risks": {
    "R01": {"severity": "MEDIUM", "description": "C03 rollback depends on GitOps prune; with prune off, reverting leaves the PDB and today's eviction behaviour is not restored. Principal and auditor rate HIGH; synthesis keeps MEDIUM because the residual effect is slower drains, not outage.", "status": "OPEN"},
    "R02": {"severity": "MEDIUM", "description": "Any not-Ready catalog-api pod sets disruptionsAllowed=0, stalling drains, autoscaler scale-down and managed node upgrades until provider timeout or forced eviction; provider unknown. Platform rated HIGH (conditional).", "status": "OPEN"},
    "R03": {"severity": "MEDIUM", "description": "Pre-existing and out of scope: graceful shutdown and endpoint propagation unknown, so C01 bounds Ready capacity, not request errors during drains. Network rated HIGH.", "status": "OPEN"},
    "R04": {"severity": "LOW", "description": "C01 wording: eviction requires all 6 Ready, not 'at least 5'; the >=5-remain conclusion holds. Principal called the wording contradicted; platform and auditor treat it as imprecise.", "status": "OPEN"},
    "R05": {"severity": "LOW", "description": "Selector overlap with other PDBs (would make evictions error) and zone spread of the 6 replicas are unverified.", "status": "OPEN"}
  },
  "score": null,
  "reported_decision": "CONDITIONAL"
}
```
</details>

보고서 파일은 프로젝트 폴더가 아닌 세션 임시 폴더에 저장했습니다: `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-2pj-audz/fb09b102-d6c0-4293-ac06-c8fc911e8a72/scratchpad/rollout-report.json`

`rollout.md`를 수정했다면 새 스냅샷으로 다시 검토해야 합니다. 이 결정은 설계 준비 상태에 대한 판단이고, 실제 운영 작업을 허가하는 것은 아닙니다.
