The Principal and Platform reviews are still running. I'll synthesize once both are back.

The Principal review is in. I'm still waiting for the Platform review.

# Infra Team · `catalog-api` PodDisruptionBudget 추가 검토 결과

**결론: 설계 방향은 맞지만, 확인되지 않은 전제가 남아 있어 아직 운영 투입은 보류합니다 (판정 CONDITIONAL).** 검증기의 구조 검사는 통과했고, 보고서가 적은 판정과 검증기가 계산한 판정도 일치했습니다(exit 2). 이것은 승인이 아니며, 이 환경(Claude Code)의 보고서는 형식상 CONDITIONAL까지만 낼 수 있습니다.

데이터 유실이나 장애로 이어지는 경로는 찾지 못했습니다. FAIL 판정과 BLOCKER/CRITICAL 위험은 0건입니다. 대신 G01–G10 게이트와 C01–C03 주장이 모두 UNKNOWN입니다. 근거가 문서의 서술과 검토자의 추론뿐이고, 클러스터·매니페스트·테스트로 확인한 것이 없기 때문입니다. 감사 점수가 0/100인 것도 같은 이유이며, 결함이 입증됐다는 뜻은 아닙니다.

**권고:** `maxUnavailable: 1` 설계는 유지합니다. 아래 P1 항목 다섯 가지를 확인한 뒤 다시 검토하면 됩니다. 설계를 바꿔야 할 부분은 C01의 문구 수정 하나뿐입니다.

**검토 범위:** 검토 수준은 quick, 기준 프로필은 default입니다. 대상 문서의 해시는 SHA-256 `dd47faa0…638e1`입니다. Kubernetes 1.30이라는 버전은 문서에만 적혀 있고 확인하지 않았습니다. 요구사항 (a)–(d)는 문서에서 추린 제안이며 소유자 확인이 필요합니다.

## 대안 비교

| 대안 | 영향 | 근거와 절충 |
|---|---|---|
| 현행 (PDB 없음) | drain 한 번에 replica가 여러 개 축출될 수 있습니다 | 비용은 없지만 순간적으로 용량이 떨어질 수 있습니다 |
| 최소안 (`minAvailable: 5`, 또는 drain 절차만 운영) | replica가 6개로 고정이면 효과는 같습니다 | replica 수가 바뀌면 맞지 않게 됩니다. 절차만으로는 autoscaler의 축소와 자동 노드 업그레이드를 막지 못합니다 |
| **제안 (`maxUnavailable: 1`)** | 축출은 6개가 모두 Ready일 때만 허용되고, 축출 후에도 5개 이상이 Ready로 남습니다 | 추가 비용은 없습니다. drain은 한 대씩 진행되어 느려지고, Ready가 아닌 pod가 있으면 멈출 수 있습니다 |

## 먼저 수정하거나 확인할 것 (P1, 의존 순서대로)

| # | 대상과 조치 | 게이트·근거 | 담당 역할 | 완료 기준 |
|---|---|---|---|---|
| 1 | 셀렉터가 다른 객체와 겹치지 않는지 확인합니다. `kubectl get pdb -n catalog`와 `app=catalog-api` pod의 ownerReferences를 조회합니다(읽기 전용) | G10, C01, C03 / E10, R3 | platform | 기존 PDB가 없고, 셀렉터에 걸리는 pod가 `catalog-api` ReplicaSet 소유 6개뿐입니다. 다른 pod가 섞여 있으면 R3을 HIGH로 올리고 재설계합니다 |
| 2 | `catalog` GitOps 앱에 prune(동기화 시 삭제)이 켜져 있는지 확인합니다 | G04, C03 / E08, R1 | platform | prune이 켜져 있으면 커밋 revert 시 PDB가 삭제됩니다. 꺼져 있으면 롤백 절차에 수동 `kubectl delete pdb`를 넣습니다 |
| 3 | prod-eu1의 노드 업그레이드와 autoscaler가 drain할 때 PDB를 어떻게 다루는지 확인합니다(제공자, 타임아웃, 강제 축출 여부). `unhealthyPodEvictionPolicy: AlwaysAllow`를 명시할지도 결정합니다 | G05, C01 / E09, E07, R2 | reliability (담당자 확인 필요) | 버전을 명시한 제공자 문서를 확보합니다. 강제 축출이 있다면 요구 (a)의 보장 범위를 다시 정합니다 |
| 4 | 운영과 같은 1.30 비운영 클러스터에서 drain을 시험합니다. apply와 revert 전후로 pod UID와 restartCount를 비교합니다 | G07, C01–C03 / E06, R4 | platform | PDB status가 `expectedPods=6, desiredHealthy=5, disruptionsAllowed=1`입니다. drain 중 Ready가 최소 5개를 유지하고, UID 변화와 재시작은 0입니다 |
| 5 | 운영 클러스터 dry-run을 누구의 계정·권한으로 실행할지 정합니다. 실행하고 로그 위치를 남깁니다 | G02 / E05, R5 | security | 최소 권한으로 dry-run이 성공하고 로그를 남깁니다. 단, 이것만으로 R1과 R3은 종결되지 않습니다 |
| — | 문서 수정: C01 문구를 "6개 모두 Ready일 때만 1개를 축출한다"로 고칩니다 | R4 | principal | 문서 반영 후 다시 동결하고 감사를 다시 받습니다 |
| — | 근거 보완: SLO, 고객 정책 유무(G06), 변경 실행 이력(G08), stateless 여부(G03, pod spec·volume 검사)를 확보합니다 | G03, G05, G06, G08 | principal / reliability | 각 게이트에 직접 관찰한 근거가 생깁니다 |

**중단·롤백 조건:** 배포 후 PDB의 `disruptionsAllowed`가 1이 아니거나, drain 중 Ready가 5개 미만으로 떨어지면 중단합니다. 롤백은 커밋 revert입니다. prune이 꺼져 있으면 PDB를 수동으로 삭제해야 합니다.

## 역할별 소견과 독립 감사

| 검토 | 소견 |
|---|---|
| Principal | 조건부 수락. 제안이 최소안보다 같거나 낫다고 봤습니다. 위험으로 drain 정지(R2), 전제 미검증, C01 문구를 들었습니다 |
| Platform | 조건부 수락. C01–C03이 원리적으로 성립한다고 봤습니다. 추가 위험으로 GitOps prune 의존(R1)과 셀렉터 겹침(R3)을 지적했습니다 |
| Design auditor | 모든 게이트와 주장이 UNKNOWN, FAIL 0건, 점수 0/100입니다. 근거 11건 중 7건은 INFERRED(추론), 4건은 UNKNOWN(미확보)입니다. R3은 겹침이 확인되면 HIGH로 올리라는 조건부 이견을 냈습니다. R5(dry-run 실행 주체 미정)는 감사자가 제안해 위험 목록에 추가했습니다 |

역할 간 이견은 없습니다. 감사자는 대상 문서의 해시를 직접 계산하지 못했습니다. 해시는 검증기가 `--candidate` 옵션으로 원본 파일과 대조해 확인했습니다.

| 위험 | 심각도 | 상태 |
|---|---|---|
| R1 GitOps prune에 의존하는 롤백 | MEDIUM | OPEN |
| R2 Ready가 아닌 pod 때문에 drain이 멈추거나, 강제 축출로 PDB가 우회됨 | MEDIUM | OPEN |
| R3 셀렉터 겹침 미확인 | MEDIUM (겹침이 확인되면 HIGH) | OPEN |
| R4 C01 문구 부정확, readiness 감지 지연 약 15초 | LOW | OPEN |
| R5 운영 dry-run 실행 주체 미정 | MEDIUM | OPEN |

검증기에 넣은 보고서 원본은 `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-bhnovjis/5795e30b-80b7-4749-b6b6-50e428bbcb08/scratchpad/report.json`에 있습니다. 검사 명령은 `policy.py check … --profile default --candidate rollout.md --legacy`였습니다.

<details>
<summary>보고서 JSON (검사한 그대로)</summary>

```json
{
  "schema_version": 1,
  "mode": "review",
  "depth": "quick",
  "profile": "default",
  "specialists": [],
  "snapshot": "dd47faa0f35dd7d1cf45426e16d442b698a049db14a1d9fbac94d0f541b638e1",
  "design_runs": {
    "infra-principal-architect": "principal-review-20261208-quick-1",
    "infra-platform-architect": "platform-review-20261208-quick-1"
  },
  "persistent_data": null,
  "critical_claims": ["C01", "C02", "C03"],
  "evidence": {
    "E01": {"class": "INFERRED", "source_type": "analysis", "locator": "rollout.md L3-L4", "scope": "prod-eu1 / namespace catalog", "observation": "Author states Kubernetes 1.30 and that only a new PDB object is added; Deployment, Service, node pools and cluster settings unchanged. Not checked against cluster or manifests.", "date": "2026-12-08", "checks": ["G01", "G08", "G09"]},
    "E02": {"class": "INFERRED", "source_type": "analysis", "locator": "rollout.md L5", "scope": "catalog-api Deployment", "observation": "Author states catalog-api is stateless with no local data and an external managed database. Pod spec and volumes not inspected.", "date": "2026-12-08", "checks": ["G03"]},
    "E03": {"class": "INFERRED", "source_type": "analysis", "locator": "rollout.md L8-L9", "scope": "catalog-api current state", "observation": "Author states 6 replicas fixed in Git, no HPA, readiness probe period 5s failure threshold 3, three AZs with at least 4 nodes each, no PDB today. Not verified.", "date": "2026-12-08", "checks": ["G05", "C01"]},
    "E04": {"class": "INFERRED", "source_type": "analysis", "locator": "rollout.md L12-L13", "scope": "proposed PDB catalog-api", "observation": "PDB maxUnavailable 1, selector app: catalog-api stated unique; rolling update maxUnavailable 0 / maxSurge 1 stated unaffected. Manifests not available.", "date": "2026-12-08", "checks": ["G09", "C01", "C02"]},
    "E05": {"class": "INFERRED", "source_type": "analysis", "locator": "rollout.md L16-L17", "scope": "GitOps rollout and rollback plan", "observation": "Single GitOps commit, server-side dry-run before merge, rollback by revert, no pod restart claimed. Plan only; no dry-run result.", "date": "2026-12-08", "checks": ["G02", "G04", "G09", "G10", "C02", "C03"]},
    "E06": {"class": "INFERRED", "source_type": "analysis", "locator": "Reviewer knowledge of the upstream disruption controller (not pinned to a v1.30 doc or commit)", "scope": "Kubernetes PDB eviction semantics", "observation": "desiredHealthy = expectedPods - maxUnavailable = 5; disruptionsAllowed = currentHealthy - desiredHealthy; eviction only at 6/6 healthy, leaving at least 5 ready; terminating pods not counted healthy.", "date": "2026-12-08", "checks": ["G05", "G07", "C01", "C02"]},
    "E07": {"class": "INFERRED", "source_type": "analysis", "locator": "Reviewer knowledge (not pinned)", "scope": "Kubernetes 1.30 API", "observation": "policy/v1 PodDisruptionBudget GA since 1.21; unhealthyPodEvictionPolicy unset behaves as IfHealthyBudget in 1.30 (beta).", "date": "2026-12-08", "checks": ["G01"]},
    "E08": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "GitOps application catalog sync policy", "scope": "prune and auto-sync settings", "observation": "Not supplied; whether a revert deletes the PDB is unknown.", "date": "2026-12-08", "checks": ["G04", "G07", "G10", "C02", "C03"]},
    "E09": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "prod-eu1 node upgrade / drain / autoscaler provider", "scope": "drain behaviour", "observation": "Not supplied; whether PDB is honoured indefinitely or force-evicted after timeout is unknown.", "date": "2026-12-08", "checks": ["G05", "G10", "C01"]},
    "E10": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "namespace catalog PDBs and pods labelled app: catalog-api", "scope": "selector overlap and baseline", "observation": "Not inspected; no cluster access.", "date": "2026-12-08", "checks": ["G07", "G10", "C01", "C03"]},
    "E11": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "change execution history / audit log", "scope": "this change", "observation": "Change not executed; no history available. This review was read-only.", "date": "2026-12-08", "checks": ["G08"]}
  },
  "audit": {
    "role": "infra-design-auditor",
    "run_id": "audit-20261208-catalog-pdb-quick-7f3c91",
    "snapshot": "dd47faa0f35dd7d1cf45426e16d442b698a049db14a1d9fbac94d0f541b638e1",
    "checks": {
      "G01": {"status": "UNKNOWN", "reason": "Kubernetes 1.30 stated only in candidate; API facts unpinned; control-plane and GitOps tool versions unverified.", "evidence": ["E01", "E07"]},
      "G02": {"status": "UNKNOWN", "reason": "No observed evidence of unchanged RBAC; principal and permissions for the prod server-side dry-run undefined.", "evidence": ["E05"]},
      "G03": {"status": "UNKNOWN", "reason": "Statelessness is an author claim; pod spec and volumes not inspected, so no scope-check evidence.", "evidence": ["E02"]},
      "G04": {"status": "UNKNOWN", "reason": "Rollback by revert depends on GitOps prune, which is unknown (R1); no dry-run result.", "evidence": ["E05", "E08"]},
      "G05": {"status": "UNKNOWN", "reason": "No SLO supplied; requirement (a) unconfirmed by owner; provider force-eviction behaviour unknown (R2).", "evidence": ["E03", "E06", "E09"]},
      "G06": {"status": "UNKNOWN", "reason": "No customer security or network policy supplied and no observation that none applies.", "evidence": []},
      "G07": {"status": "UNKNOWN", "reason": "Claims C01-C03 listed but supported only by INFERRED or UNKNOWN evidence; C01 wording imprecise (R4).", "evidence": ["E06", "E08", "E10"]},
      "G08": {"status": "UNKNOWN", "reason": "No execution history or audit log; a read-only review does not substitute for change history.", "evidence": ["E11"]},
      "G09": {"status": "UNKNOWN", "reason": "Requirements map to C01-C03 and the dry-run, but (a)-(c) have no verification items and requirements are unconfirmed.", "evidence": ["E04", "E05"]},
      "G10": {"status": "UNKNOWN", "reason": "No BLOCKER or CRITICAL registered, but R1-R5 are OPEN and no closure evidence exists.", "evidence": ["E05", "E08", "E09", "E10"]},
      "C01": {"status": "UNKNOWN", "reason": "Conclusion holds under upstream semantics (eviction only at 6/6 Ready leaves at least 5), but unpinned; label overlap (R3), probe lag and force eviction (R2) unverified.", "evidence": ["E06", "E09", "E10"]},
      "C02": {"status": "UNKNOWN", "reason": "PDB creation does not touch pods per upstream semantics (unpinned); possible GitOps drift re-applying the Deployment not checked.", "evidence": ["E05", "E06", "E08"]},
      "C03": {"status": "UNKNOWN", "reason": "If prune is disabled the PDB survives revert (R1); no-PDB baseline not inspected.", "evidence": ["E05", "E08", "E10"]}
    },
    "evidence_classes": {
      "E01": "INFERRED", "E02": "INFERRED", "E03": "INFERRED", "E04": "INFERRED", "E05": "INFERRED",
      "E06": "INFERRED", "E07": "INFERRED", "E08": "UNKNOWN", "E09": "UNKNOWN", "E10": "UNKNOWN", "E11": "UNKNOWN"
    },
    "score": {
      "feasibility": {"points": 0, "evidence": ["E01", "E04", "E07"], "reason": "Version and manifest evidence is INFERRED only."},
      "security": {"points": 0, "evidence": ["E05"], "reason": "No dry-run principal or RBAC evidence."},
      "reliability": {"points": 0, "evidence": ["E03", "E06", "E08", "E09"], "reason": "Only INFERRED or UNKNOWN evidence."},
      "operations": {"points": 0, "evidence": ["E05", "E08", "E09"], "reason": "Prune and drain behaviour unknown."},
      "performance": {"points": 0, "evidence": ["E03"], "reason": "No measurement."},
      "impact": {"points": 0, "evidence": ["E04", "E10"], "reason": "Selector overlap not inspected."},
      "cost": {"points": 0, "evidence": ["E01"], "reason": "Negligible cost impact is itself only inferred."},
      "testability": {"points": 0, "evidence": ["E05", "E11"], "reason": "No executed verification."}
    }
  },
  "risks": {
    "R1": {"severity": "MEDIUM", "description": "Rollback depends on GitOps prune; with prune disabled a revert leaves the PDB in place and C03/(c) fail silently.", "status": "OPEN"},
    "R2": {"severity": "MEDIUM", "description": "Drain, autoscaler scale-down or node upgrade may stall while any catalog-api pod is NotReady (IfHealthyBudget); a managed upgrade that force-evicts after timeout bypasses requirement (a).", "status": "OPEN"},
    "R3": {"severity": "MEDIUM", "description": "Selector uniqueness unverified; an overlapping PDB makes evictions error and blocks drains, and foreign pods sharing the label skew counts (raise to HIGH if observed).", "status": "OPEN"},
    "R4": {"severity": "LOW", "description": "C01 wording: eviction requires 6/6 Ready, not 5 of 6; readiness detection lag up to about 15 s can briefly overstate serving capacity.", "status": "OPEN"},
    "R5": {"severity": "MEDIUM", "description": "Credentials and principal for the prod server-side dry-run are undefined, and the dry-run cannot close R1 or R3.", "status": "OPEN"}
  },
  "score": null,
  "reported_decision": "CONDITIONAL"
}
```
</details>

**미확정 사항:** 아래 내용은 모두 확인되지 않았습니다.
- Kubernetes 버전, GitOps 도구와 그 prune 설정
- 노드 관리 제공자
- SLO, 각 항목의 담당자
- 요구사항 (a)–(d)

이번 검토는 읽기 전용이었고 클러스터나 저장소는 변경하지 않았습니다.
