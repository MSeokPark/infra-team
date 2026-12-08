Waiting for both reviewers to finish before I start the audit.

Principal review is in: CONDITIONAL, with no BLOCKER or CRITICAL risks. Still waiting on the platform review.

## 판정: CONDITIONAL — 구조 검사는 통과했지만 승인은 아닙니다

검증기 결과는 exit 2, `decision: CONDITIONAL`, `run_provenance: self_attested`입니다. Claude Code의 schema 1 보고서는 결과가 CONDITIONAL로 제한되며 승인(APPROVE) 근거가 될 수 없습니다. Audit score는 38/100입니다.

- **FAIL인 게이트:** 없습니다.
- **열린 BLOCKER·CRITICAL 위험:** 없습니다.
- **PASS:** G02(권한), G03(데이터 범위, 무상태), G10입니다.
- **UNKNOWN:** 나머지 게이트와 C01–C03입니다.
- **점수가 낮은 이유:** 설계 결함 때문이 아닙니다. Kubernetes 공식 문서를 실제로 가져와 확인하지 않았고, 클러스터 실측도 없습니다.

## 권장 방향
`maxUnavailable: 1` PDB를 그대로 진행하되, 아래 확인을 먼저 끝내십시오. 세 선택지를 비교하면 다음과 같습니다.

| 선택지 | 결론 |
|---|---|
| **현행 (PDB 없음)** | drain 한 번에 여러 replica가 동시에 축출될 수 있습니다 (rollout.md L8). |
| **최소 대안 (`minAvailable: 5`)** | replica가 6개로 고정된 지금은 결과가 같습니다. 하지만 replica 수가 바뀌거나 HPA를 도입하면 값이 맞지 않게 됩니다. |
| **제안 (`maxUnavailable: 1`)** | 가장 단순하고 additive한 변경입니다. Principal과 Platform 리뷰어 모두 이 안을 골랐습니다. |

두 리뷰어 모두 C01의 *결론*(drain 중 5개 이상 ready 유지)은 맞다고 봤습니다. 다만 *근거 문장*은 틀렸습니다. Ready pod를 축출하려면 6개가 **모두** healthy여야 합니다 (R04).

## 먼저 할 일 (validator `next_actions` 기반)

| # | 대상 | 변경 또는 근거 요청 | 담당(제안) | 완료 기준 | 중단·롤백 조건 | 게이트·근거 |
|---|---|---|---|---|---|---|
| 1 | GitOps (`catalog` app) | 사용 중인 도구와 prune 설정을 확인합니다. prune가 꺼져 있다면 롤백 절차에 PDB 삭제를 명시합니다. | Platform | revert 후 PDB가 사라지고, pod UID와 restartCount가 바뀌지 않음 | revert 후에도 PDB가 남아 있으면 수동으로 삭제 | G04, C03, R01, E04 |
| 2 | prod-eu1 사전 점검 | `kubectl apply --dry-run=server`를 실행하고 로그를 보관합니다. 기존 PDB가 같은 pod를 선택하는지, selector가 정확히 6개 pod만 매칭하는지 read-only로 확인합니다. | Platform | dry-run 성공, 겹치는 PDB 0개, 매칭 pod 6개 | 겹치는 PDB가 있으면 merge 보류 | G01, G05, R05, E05, E10 |
| 3 | staging drain 시험 | 같은 manifest로 node 하나를 drain합니다. `disruptionsAllowed`가 1이고 desiredHealthy가 5인지, 최소 ready 수가 5 이상인지 기록합니다. | Reliability | 실측값 기록 | ready 수가 5 미만이면 설계를 재검토 | C01, G05, E02 |
| 4 | 운영 절차 | drain이 멈췄을 때(unready replica가 있으면 `disruptionsAllowed=0`)의 타임아웃과 대응 절차를 정의합니다. 공급자의 강제 축출 타임아웃도 확인합니다. | Reliability / Platform | 문서화된 절차와 공급자 설정값 | — | G04, G05, R02, R03, E06 |
| 5 | 근거 보강 | v1.30 PDB 문서의 URL, 절, 버전을 확보합니다. 그러면 E02가 DOCUMENTED로 올라갑니다. 요구사항 (a)–(d)는 담당자가 확인해야 합니다. | Principal | E02 재분류, 요구사항 승인 | — | G07, G09 |

의존 관계는 이렇습니다. 2는 1과 따로 진행할 수 있습니다. 3을 하려면 1이 끝나 있어야 하고, 같은 GitOps 구성의 staging도 필요합니다. G06(고객 정책)과 G08(변경 이력)은 입력이 제공되지 않아 UNKNOWN으로 남습니다.

## 확인되지 않은 사항과 의견 차이
- **아직 모르는 것:** 클라우드 공급자, GitOps 도구, replica 5개로 피크 부하를 감당할 수 있는지.
- **이번에 하지 않은 것:** 클러스터는 조회하지 않았습니다. 문서에 적힌 값은 모두 작성자의 주장입니다.
- **위험 등급 차이:** Principal과 Platform 리뷰어는 R01–R03을 HIGH로 봤습니다. 저는 이를 MEDIUM으로 낮췄습니다. 세 위험 모두 조건부이고, 실패하더라도 안전한 쪽으로 실패하며(fail-safe), 장애나 데이터 유실로 이어지는 경로가 확인되지 않았기 때문입니다.
- **감사자 의견:** 공급자가 강제로 drain할 때 topology spread가 없으면 여러 replica가 동시에 내려갈 수 있습니다. 감사자는 공급자 정보(E06)를 확인한 뒤 R03 등급을 다시 매기라고 권했습니다.
- **감사에서 새로 추가된 위험:** 기존 PDB가 같은 pod를 함께 선택하는 경우입니다 (R05).

검증한 보고서 파일: `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-rluj5nfk/79b0205f-8f58-41e8-9663-607a996a8429/scratchpad/report.json`. 동결한 후보 파일 `rollout.md`의 sha256은 `dd47faa0f35dd7d1cf45426e16d442b698a049db14a1d9fbac94d0f541b638e1`입니다.

<details>
<summary>검증한 보고서 JSON 전문</summary>

```json
{
  "schema_version": 1,
  "mode": "review",
  "depth": "quick",
  "profile": "default",
  "specialists": [],
  "snapshot": "dd47faa0f35dd7d1cf45426e16d442b698a049db14a1d9fbac94d0f541b638e1",
  "design_runs": {
    "infra-principal-architect": "observed-ref:principal-review-task-2026-12-08",
    "infra-platform-architect": "observed-ref:platform-review-task-2026-12-08"
  },
  "persistent_data": false,
  "critical_claims": ["C01", "C02", "C03"],
  "evidence": {
    "E01": {"class": "VERIFIED", "source_type": "inspection", "locator": "rollout.md L3-L17", "scope": "Candidate document content only; live cluster values not inspected", "observation": "One new PDB in namespace catalog, maxUnavailable 1, selector app: catalog-api; Deployment, pod template, Service, nodes unchanged; rolling update maxUnavailable 0 / maxSurge 1; 6 fixed replicas, no HPA; rollback is git revert", "date": "2026-12-08", "checks": ["G01", "G02", "G03", "G04", "G05", "G09", "G10", "C02", "C03"]},
    "E02": {"class": "INFERRED", "source_type": "analysis", "locator": "Kubernetes v1.30 docs 'Specifying a Disruption Budget' and 'Disruptions' (recalled by reviewers, not fetched)", "scope": "policy/v1 PDB semantics on Kubernetes 1.30", "observation": "desiredHealthy = expected pods - maxUnavailable; disruptionsAllowed = currentHealthy - desiredHealthy; healthy = Ready; PDB does not limit rolling updates; unhealthyPodEvictionPolicy defaults to IfHealthyBudget", "date": "2026-12-08", "checks": ["G01", "G05", "G07", "G10", "C01"]},
    "E03": {"class": "INFERRED", "source_type": "analysis", "locator": "Reviewer analysis of PDB object model", "scope": "Effect of creating or deleting a PDB on pods", "observation": "A PDB has no pod-template field or owner link to pods, so creating or deleting it does not change pod specs; assumes the GitOps sync applies only the PDB", "date": "2026-12-08", "checks": ["G07", "C02"]},
    "E04": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "GitOps configuration for the catalog application (not supplied)", "scope": "GitOps tool and prune setting", "observation": "Whether reverting the commit deletes the PDB is unknown", "date": "2026-12-08", "checks": ["G01", "G04", "G07", "C02", "C03"]},
    "E05": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "kubectl apply --dry-run=server against prod-eu1 (not executed)", "scope": "Server-side admission of the manifest", "observation": "Dry-run result not available", "date": "2026-12-08", "checks": ["G01"]},
    "E06": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "prod-eu1 provider and managed node-upgrade settings (not supplied)", "scope": "Force-eviction behaviour during managed upgrades", "observation": "Whether upgrades bypass the Eviction API after a timeout is unknown", "date": "2026-12-08", "checks": ["G05", "C01"]},
    "E07": {"class": "VERIFIED", "source_type": "inspection", "locator": "rollout.md L5", "scope": "Candidate document content only", "observation": "catalog-api is stated stateless with an external managed database; the change touches no data", "date": "2026-12-08", "checks": ["G03"]},
    "E08": {"class": "VERIFIED", "source_type": "inspection", "locator": "rollout.md L4, L12-L13", "scope": "Candidate document content only", "observation": "Only a PDB is added; no RBAC, ServiceAccount, privilege, network or security objects", "date": "2026-12-08", "checks": ["G02", "G06"]},
    "E09": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "prod-eu1 change and execution history (not reviewed)", "scope": "External state changes", "observation": "No history reviewed", "date": "2026-12-08", "checks": ["G08"]},
    "E10": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "Live PDBs and label-selector matches in namespace catalog (not inspected)", "scope": "Overlapping PDBs and selector reach", "observation": "Candidate asserts no existing PDB and no other matching workload; not verified on the cluster", "date": "2026-12-08", "checks": ["G05"]}
  },
  "audit": {
    "role": "infra-design-auditor",
    "run_id": "observed-ref:auditor-task-2026-12-08",
    "snapshot": "dd47faa0f35dd7d1cf45426e16d442b698a049db14a1d9fbac94d0f541b638e1",
    "checks": {
      "G01": {"status": "UNKNOWN", "reason": "Compatibility rests on INFERRED E02; dry-run not run; GitOps permission to create PDBs unknown", "evidence": ["E02", "E04", "E05"]},
      "G02": {"status": "PASS", "reason": "No privilege, RBAC or ServiceAccount change", "evidence": ["E08", "E01"]},
      "G03": {"status": "PASS", "reason": "Scope checked: stateless object, no data path; recovery is deleting the object", "evidence": ["E07", "E01"]},
      "G04": {"status": "UNKNOWN", "reason": "Revert depends on unknown prune (R01); no stall or timeout procedure (R02)", "evidence": ["E01", "E04"]},
      "G05": {"status": "UNKNOWN", "reason": "Requirement (a) unconfirmed; PDB arithmetic INFERRED; provider force-eviction unknown (R03); 5-replica capacity unproven", "evidence": ["E02", "E06", "E01"]},
      "G06": {"status": "UNKNOWN", "reason": "No customer security or network policy supplied", "evidence": ["E08"]},
      "G07": {"status": "UNKNOWN", "reason": "C01-C03 lack VERIFIED or DOCUMENTED support; C01 rationale inaccurate (R04)", "evidence": ["E02", "E03", "E04"]},
      "G08": {"status": "UNKNOWN", "reason": "No change or execution history reviewed", "evidence": ["E09"]},
      "G09": {"status": "UNKNOWN", "reason": "Requirements map to claims but are unconfirmed and (a)-(c) have no verification step", "evidence": ["E01"]},
      "G10": {"status": "PASS", "reason": "No BLOCKER or CRITICAL in register or found independently; worst case is a fail-safe drain stall", "evidence": ["E01", "E02"]},
      "C01": {"status": "UNKNOWN", "reason": "Conclusion holds under E02 but E02 is INFERRED, rationale is wrong (R04), no drain test, depends on E06", "evidence": ["E02", "E06"]},
      "C02": {"status": "UNKNOWN", "reason": "E03 INFERRED; whole-app sync could apply unrelated Deployment drift", "evidence": ["E03", "E04", "E01"]},
      "C03": {"status": "UNKNOWN", "reason": "PDB deletion on revert depends on unknown prune behaviour (R01)", "evidence": ["E04", "E01"]}
    },
    "evidence_classes": {
      "E01": "VERIFIED", "E02": "INFERRED", "E03": "INFERRED", "E04": "UNKNOWN", "E05": "UNKNOWN",
      "E06": "UNKNOWN", "E07": "VERIFIED", "E08": "VERIFIED", "E09": "UNKNOWN", "E10": "UNKNOWN"
    },
    "score": {
      "feasibility": {"points": 4, "evidence": ["E01"], "reason": "Narrow well-defined scope; compatibility, dry-run and GitOps permission unproven"},
      "security": {"points": 14, "evidence": ["E08"], "reason": "No privilege or network change; customer policy and GitOps actor permissions unknown"},
      "reliability": {"points": 3, "evidence": ["E07"], "reason": "No data-loss path; >=5 guarantee INFERRED; rollback depends on prune; R02 and R03 open"},
      "operations": {"points": 4, "evidence": ["E01"], "reason": "Commit, dry-run gate and revert defined; dry-run not run; no stall procedure; prune unknown"},
      "performance": {"points": 4, "evidence": ["E01"], "reason": "Request path unchanged; 5-replica peak capacity unproven"},
      "impact": {"points": 4, "evidence": ["E01"], "reason": "Additive single object; no-restart INFERRED; overlap and drift unknown"},
      "cost": {"points": 4, "evidence": ["E01"], "reason": "No new replicas or nodes; upgrade windows may lengthen"},
      "testability": {"points": 1, "evidence": ["E01"], "reason": "Dry-run named but not run; no drain or restart verification"}
    }
  },
  "risks": {
    "R01": {"severity": "MEDIUM", "status": "OPEN", "description": "If the GitOps tool does not prune, reverting the commit leaves the PDB in place; drains stay throttled and C03 is not met. No outage path."},
    "R02": {"severity": "MEDIUM", "status": "OPEN", "description": "One unready replica or an unschedulable replacement sets disruptionsAllowed to 0 and stalls drains of nodes holding catalog-api pods; no drain timeout or stall procedure defined."},
    "R03": {"severity": "MEDIUM", "status": "OPEN", "description": "Managed node upgrades or forced drains may bypass the Eviction API after a provider timeout, voiding C01's precondition; with no topology spread several replicas could share a node."},
    "R04": {"severity": "LOW", "status": "OPEN", "description": "C01 rationale says eviction happens with at least 5 of 6 ready; evicting a Ready pod needs all 6 healthy. The >=5 conclusion still holds."},
    "R05": {"severity": "MEDIUM", "status": "OPEN", "description": "If an existing PDB also selects these pods, the Eviction API rejects evictions for pods with multiple PDBs and drains stall; candidate assertion not verified on the cluster (E10)."}
  },
  "score": null,
  "reported_decision": "CONDITIONAL"
}
```
</details>

이 판정은 구현 준비 상태에 대한 의견일 뿐, 클러스터 변경이나 배포를 허가하지 않습니다.
