I started an unneeded placeholder auditor by mistake. It does nothing, and I won't use its output. The real audit will be a fresh auditor run after the two reviews arrive.

The Principal review is in: provisionally CONDITIONAL with no confirmed failure. Its main points are that rollback relies on GitOps prune being enabled, drains can stall under the default `IfHealthyBudget` policy, and the claim that no other PDB selects these pods has not been checked. I'm waiting for the Platform review.

The auditor is re-ruling G04, C03 and G07. I'll put together the report and run the validator once its answer is in.

# Infra Team 리뷰 결과: `catalog-api` PodDisruptionBudget (`rollout.md`)

**결정: CONDITIONAL (조건부).** 검증기 구조 검사는 통과했지만 승인은 아닙니다(종료 코드 2, `self_attested`, `approval_eligible: false`). 실패로 확정된 게이트는 없습니다. G10만 PASS이고, 나머지 필수 조건 12개는 모두 근거가 부족해 UNKNOWN입니다. 감사자 점수는 30/100입니다.

**권고:** `maxUnavailable: 1` PDB를 추가하는 방향은 맞습니다. 다만 merge 전에 두 가지를 확인해야 합니다. 롤백 시 PDB가 실제로 삭제되는지(GitOps prune), 그리고 commit diff와 PDB selector가 겹치지 않는지입니다. C01 문구도 고쳐야 합니다.

**범위:** review, quick, default 프로필. 후보 SHA-256은 `dd47faa0f35dd7d1cf45426e16d442b698a049db14a1d9fbac94d0f541b638e1`입니다. K8s 1.30과 `prod-eu1`은 문서에 적힌 값이고 클러스터에서 확인하지 않았습니다. 클러스터 조회, dry-run, 테스트는 하나도 실행하지 않았습니다.

## 대안 비교

| 대안 | 변경과 영향 | 근거와 절충 |
|---|---|---|
| 현행 (PDB 없음) | drain 한 번에 여러 replica가 동시에 evict될 수 있음 | rollout.md L8 |
| 최소 대안 `minAvailable: 5` | replica가 6일 때는 제안과 똑같이 동작함 | replica를 5 이하로 줄이면 drain이 전부 막힘. 제안이 더 낫다는 데 두 리뷰어가 동의함 |
| 제안 `maxUnavailable: 1` | 자발적 eviction은 한 번에 1개만 허용함(ready 6개일 때만 evict) | K8s 문서로 확인됨(E04, E05). 남은 문제는 롤백 경로, IfHealthyBudget, rollout과 겹칠 때의 경쟁 |

인수 기준 AC1–AC4는 이번 리뷰가 제안한 것이고 owner가 확정하지 않았습니다.
- AC1: drain 중 ready 5/6 이상 유지
- AC2: 적용 시 pod 재시작 없음
- AC3: revert로 지금의 eviction 동작이 돌아옴
- AC4: merge 전 server dry-run 통과

## 먼저 바꾸거나 확인할 것

| 우선순위 | 대상과 조치 | 게이트·근거 | 담당 (제안) | 완료 기준 |
|---|---|---|---|---|
| P1-1 | `catalog` GitOps 앱의 도구, 버전, prune 설정을 확인함. 롤백 절차에 "PDB가 NotFound인지 확인" 단계를 넣음 | G04, C03, R01 | Platform / 앱 owner (미확정) | sync policy를 검사한 기록. revert 뒤 `kubectl get pdb catalog-api -n catalog`가 NotFound이고 pod UID가 그대로임 |
| P1-2 | `kubectl diff --server-side` 또는 GitOps diff로 변경이 PDB 1개뿐인지 확인함. `catalog` ns 안의 다른 PDB와 selector가 겹치는지 확인함 | C02, G02, R04 | Platform | Deployment diff 0건. 이 pod들을 고르는 PDB가 1개뿐임 (dry-run만으로는 드러나지 않음) |
| P1-3 | C01 문구를 "ready 6개일 때만 evict하고 5개 이상 유지"로 고침. 전제에 "rollout 진행 중이 아닐 때"와 "provider 강제 drain 제외"를 넣음 | C01, G05, R02, R03 | 작성자 | 비운영 환경에서 drain과 rollout을 겹쳐 실행해 최소 ready 수를 실측한 기록 |
| P1-4 | `unhealthyPodEvictionPolicy` 정책을 결정함(`AlwaysAllow`를 검토). provider의 drain timeout과 강제 삭제 정책을 확인함 | R02, G05 | Reliability / 플랫폼 운영 | drain이 멈췄을 때의 대응 절차가 문서화됨 |
| P1-5 | SLO, 고객 정책, 변경 이력, PVC가 없음을 각각 관찰해 기록함 | G03, G05, G06, G08 | Principal | 게이트마다 검사 기록 |

- **중단 조건:** 적용 뒤 pod restartCount나 ReplicaSet revision이 바뀌면 중단합니다. 첫 drain에서 ready가 5 아래로 떨어져도 중단합니다.
- **롤백 경로:** commit을 revert한 다음 PDB가 NotFound인지 반드시 확인합니다. prune이 꺼져 있으면 PDB를 수동으로 삭제해야 합니다.
- **의존 관계:** P1-1과 P1-2를 마쳐야 C02와 C03을 재판정할 수 있습니다.

## 역할별 소견과 이견

| 검토자 | 소견 |
|---|---|
| Principal | CONDITIONAL. R01(prune), IfHealthyBudget으로 인한 drain 정지, selector 겹침을 모두 HIGH로 봄 |
| Platform | CONDITIONAL. C01 표현이 부정확하고, rollout과 drain이 겹치면 ready가 일시적으로 4가 될 수 있다고 지적함(MEDIUM) |
| 독립 감사자 | 처음에는 G04와 C03을 R01 근거로 FAIL 처리함. 조건부·미검증 위험은 반례가 될 수 없다는 보정 규칙을 전달받고, 감사자 스스로 UNKNOWN으로 바꿈 |

남아 있는 이견이 두 가지 있습니다.
- Principal은 drain 정지와 selector 겹침을 HIGH로 봤습니다. 종합 단계에서는 둘 다 조건부이고 데이터 유실이나 장애로 이어지는 경로가 드러나지 않았으므로 MEDIUM(R02, R04)으로 조정했습니다.
- R01은 HIGH로 열린 채 남아 있으며 승인을 막습니다.

참고로, 제가 실수로 아무 작업도 하지 않는 placeholder 감사자를 한 번 실행했습니다. 그 결과는 쓰지 않았고, 실제 감사는 후보를 동결한 뒤 새로 실행한 감사자가 수행했습니다.

<details><summary>검증한 보고서 JSON 전체 (<code>/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-3a8zb2da/3b228e17-c46c-4a66-b2ff-329b6a1cc1c7/scratchpad/report.json</code>)</summary>

```json
{
  "schema_version": 1,
  "mode": "review",
  "depth": "quick",
  "profile": "default",
  "specialists": [],
  "snapshot": "dd47faa0f35dd7d1cf45426e16d442b698a049db14a1d9fbac94d0f541b638e1",
  "design_runs": {
    "infra-principal-architect": "observed-ref:principal-review-2026-12-08",
    "infra-platform-architect": "observed-ref:platform-review-2026-12-08"
  },
  "persistent_data": null,
  "critical_claims": ["C01", "C02", "C03"],
  "evidence": {
    "E01": {"class": "VERIFIED", "source_type": "inspection", "locator": "rollout.md L3-L9", "scope": "문서만 검사, 클러스터 미검사", "observation": "PDB 1개만 추가, stateless, 외부 managed DB, replica 6 고정, 3 AZ, 기존 PDB 없음, readiness probe 정의", "date": "2026-12-08", "checks": ["G03", "G05", "G09"]},
    "E02": {"class": "VERIFIED", "source_type": "inspection", "locator": "rollout.md L11-L13", "scope": "후보 설계 본문", "observation": "selector app: catalog-api, maxUnavailable 1, Deployment rolling update maxUnavailable 0 / maxSurge 1", "date": "2026-12-08", "checks": ["G01", "G02", "G09", "C01", "C02"]},
    "E03": {"class": "VERIFIED", "source_type": "inspection", "locator": "rollout.md L15-L17", "scope": "후보 롤아웃 계획(실행 결과 아님)", "observation": "GitOps commit 1개, merge 전 server dry-run, rollback = commit revert", "date": "2026-12-08", "checks": ["G04", "C03"]},
    "E04": {"class": "DOCUMENTED", "source_type": "official", "locator": "kubernetes.io v1.30 'Specifying a Disruption Budget for your Application'; policy/v1 PodDisruptionBudget API", "scope": "Kubernetes 1.30", "observation": "Deployment에 maxUnavailable 적용 시 scale subresource replicas 사용; desiredHealthy=5; currentHealthy-desiredHealthy>=1일 때만 eviction; unhealthyPodEvictionPolicy 미설정 시 IfHealthyBudget", "date": "2026-12-08", "checks": ["G01", "G05", "C01"]},
    "E05": {"class": "DOCUMENTED", "source_type": "official", "locator": "kubernetes.io 'Disruptions' concept page", "scope": "Kubernetes (버전 미고정, 1.30 동작 동일)", "observation": "PDB는 Eviction API에만 적용되고 Deployment rolling update나 직접 pod 삭제에는 적용되지 않음; PDB는 pod을 수정하지 않는 별도 정책 객체", "date": "2026-12-08", "checks": ["G01", "G02", "C01", "C02", "C03"]},
    "E06": {"class": "DOCUMENTED", "source_type": "official", "locator": "Argo CD docs 'Automated Sync Policy'", "scope": "Argo CD; catalog의 GitOps 도구는 미확인", "observation": "prune을 켜지 않으면 automated sync가 리소스를 삭제하지 않음(기본값 false)", "date": "2026-12-08", "checks": ["G04", "C03"]},
    "E07": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "catalog GitOps application 설정과 commit diff", "scope": "prod-eu1 / catalog", "observation": "prune 설정과 실제 commit diff를 확인할 수 없었음", "date": "2026-12-08", "checks": ["G04", "C02", "C03"]},
    "E08": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "prod-eu1 live cluster", "scope": "prod-eu1", "observation": "기존 PDB와 label 겹침, dry-run 결과, provider의 drain timeout과 강제 eviction 정책을 확인할 수 없었음", "date": "2026-12-08", "checks": ["G02", "G05", "C01"]},
    "E09": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "SLO, 고객 정책, 변경 이력", "scope": "prod-eu1", "observation": "SLO, 고객 보안·네트워크 정책, 변경 이력이 제공되지 않았음", "date": "2026-12-08", "checks": ["G05", "G06", "G08"]},
    "E10": {"class": "INFERRED", "source_type": "analysis", "locator": "PDB arithmetic (review synthesis)", "scope": "replica 6, maxSurge 1", "observation": "surge로 ready가 7이면 disruptionsAllowed=2이고, 동시에 Deployment controller가 old pod을 삭제하면(PDB 검사 없음) ready가 일시적으로 4가 될 수 있음; IfHealthyBudget에서는 ready가 5 이하이고 unready pod가 있으면 drain이 멈출 수 있음", "date": "2026-12-08", "checks": ["C01", "G05"]},
    "E11": {"class": "VERIFIED", "source_type": "inspection", "locator": "risk register R01-R04 (this report)", "scope": "이 리뷰의 risk register", "observation": "BLOCKER나 CRITICAL 위험 없음", "date": "2026-12-08", "checks": ["G10"]},
    "E12": {"class": "VERIFIED", "source_type": "inspection", "locator": "rollout.md L19-L22", "scope": "후보 claims 절", "observation": "핵심 주장 C01-C03이 나열되어 있음", "date": "2026-12-08", "checks": ["G07"]}
  },
  "audit": {
    "role": "infra-design-auditor",
    "run_id": "infra-design-auditor-20261208-pdb-catalog-a7c41e93",
    "snapshot": "dd47faa0f35dd7d1cf45426e16d442b698a049db14a1d9fbac94d0f541b638e1",
    "checks": {
      "G01": {"status": "UNKNOWN", "reason": "policy/v1 PDB와 maxUnavailable 조합은 1.30 문서로 확인됨. 실제 클러스터 버전, dry-run 결과, GitOps 도구는 미확인.", "evidence": ["E02", "E04", "E05"]},
      "G02": {"status": "UNKNOWN", "reason": "PDB는 pod을 수정하지 않음. GitOps RBAC, selector 겹침, provider 강제 drain 정책은 미확인.", "evidence": ["E02", "E05", "E08"]},
      "G03": {"status": "UNKNOWN", "reason": "영속 데이터 없음은 문서 주장일 뿐이고, PVC와 volume을 실제로 검사하지 않았음.", "evidence": ["E01"]},
      "G04": {"status": "UNKNOWN", "reason": "FAIL을 철회함. R01은 조건부 위험이고 도구와 prune 설정이 미확인(E06은 이 환경 적용 불가, E07 UNKNOWN)이라 반례가 아님. 롤백 후 검증 단계가 없음. R01은 OPEN으로 승인을 막음.", "evidence": ["E03", "E06", "E07"]},
      "G05": {"status": "UNKNOWN", "reason": "SLO가 없음. desiredHealthy=5는 문서로 확인됨. rollout과 drain이 겹치면 ready 4(R03), drain 정지와 강제 drain(R02)을 판정할 근거가 없음.", "evidence": ["E01", "E04", "E08", "E09", "E10"]},
      "G06": {"status": "UNKNOWN", "reason": "고객 보안 및 네트워크 정책이 제공되지 않았음.", "evidence": ["E09"]},
      "G07": {"status": "UNKNOWN", "reason": "주장 목록은 있음(E12). C01-C03이 모두 UNKNOWN이라 주장별 근거가 충분하지 않음.", "evidence": ["E12"]},
      "G08": {"status": "UNKNOWN", "reason": "prod-eu1 변경 이력이 제공되지 않았음.", "evidence": ["E09"]},
      "G09": {"status": "UNKNOWN", "reason": "AC1-AC4는 owner 미확정. AC1-AC3에 대응하는 검증 항목이 없고, dry-run으로는 selector 겹침이나 추가 변경을 잡지 못함.", "evidence": ["E01", "E02"]},
      "G10": {"status": "PASS", "reason": "BLOCKER나 CRITICAL 위험 없음. R01(HIGH)과 R02-R04(MEDIUM)는 OPEN.", "evidence": ["E11"]},
      "C01": {"status": "UNKNOWN", "reason": "Eviction API 계산은 문서와 일치함. 그러나 Deployment controller가 직접 삭제하는 경우를 전제에서 제외하지 않아 surge 중 ready 4가 될 수 있음(R03). provider 강제 drain(R02)은 미확인.", "evidence": ["E02", "E04", "E05", "E08", "E10"]},
      "C02": {"status": "UNKNOWN", "reason": "PDB 생성이 pod을 수정하지 않는다는 것은 문서로 확인됨. 실제 commit diff는 미확인(R04).", "evidence": ["E02", "E05", "E07"]},
      "C03": {"status": "UNKNOWN", "reason": "FAIL을 철회함. 성립 여부가 미확인 prune 설정에 달려 있음. 재시작이 없다는 부분은 E05로 뒷받침되고, eviction 동작 복원은 미검증. R01은 OPEN.", "evidence": ["E03", "E05", "E06", "E07"]}
    },
    "evidence_classes": {
      "E01": "INFERRED", "E02": "INFERRED", "E03": "VERIFIED", "E04": "DOCUMENTED", "E05": "DOCUMENTED",
      "E06": "UNKNOWN", "E07": "UNKNOWN", "E08": "UNKNOWN", "E09": "UNKNOWN", "E10": "INFERRED",
      "E11": "VERIFIED", "E12": "VERIFIED"
    },
    "score": {
      "feasibility": {"points": 10, "reason": "v1.30 PDB 지원과 계산 방식은 문서로 확인됨. 클러스터 버전, dry-run, GitOps 도구 미확인으로 감점.", "evidence": ["E04", "E02", "E08"]},
      "security": {"points": 0, "reason": "보안, RBAC, 고객 정책에 대한 VERIFIED 또는 DOCUMENTED 근거 없음.", "evidence": ["E09"]},
      "reliability": {"points": 4, "reason": "eviction을 1개씩 제한하는 동작은 문서로 확인됨. SLO 없음, R01-R03으로 감점.", "evidence": ["E04", "E05", "E10"]},
      "operations": {"points": 4, "reason": "GitOps commit 1개와 dry-run 계획이 있음. prune 미확인, 롤백 후 검증 없음, drain 정지 대응 없음으로 감점.", "evidence": ["E03", "E06", "E07"]},
      "performance": {"points": 3, "reason": "PDB는 runtime을 바꾸지 않음. 5/6 용량으로 부하를 감당하는지는 근거 없음.", "evidence": ["E05"]},
      "impact": {"points": 4, "reason": "PDB 생성과 삭제는 pod을 수정하지 않음. diff와 selector 겹침은 미확인이고 drain 지연 가능성이 있음.", "evidence": ["E05", "E07"]},
      "cost": {"points": 3, "reason": "추가 compute 없음. drain 지연에 따른 노드 비용은 정량화되지 않음.", "evidence": ["E05"]},
      "testability": {"points": 2, "reason": "dry-run 단계는 명시됨. 실행되지 않았고 AC1-AC3 테스트 계획이 없음.", "evidence": ["E03"]}
    }
  },
  "risks": {
    "R01": {"severity": "HIGH", "description": "GitOps prune이 꺼져 있으면 revert 후에도 PDB가 남아 C03/AC3을 충족하지 못함(조건부, 미확인)", "status": "OPEN"},
    "R02": {"severity": "MEDIUM", "description": "IfHealthyBudget 기본값 때문에 unready replica가 있으면 drain과 노드 업그레이드가 멈출 수 있음. 관리형 강제 drain은 PDB와 C01 전제를 우회함", "status": "OPEN"},
    "R03": {"severity": "MEDIUM", "description": "rollout surge 중에 drain하면 Deployment controller의 old pod 삭제와 겹쳐 ready가 일시적으로 4가 될 수 있음", "status": "OPEN"},
    "R04": {"severity": "MEDIUM", "description": "다른 PDB와의 selector 겹침과 commit 내 추가 변경이 미검증이고, server dry-run으로는 둘 다 드러나지 않음", "status": "OPEN"}
  },
  "score": null,
  "reported_decision": "CONDITIONAL"
}
```
</details>

**검증기 결과:** `policy.py check … --profile default --candidate rollout.md --legacy`를 실행했습니다.
- 결과는 `decision: CONDITIONAL`, `blockers: []`, `score: 30`, `reported_decision_matches: true`, `run_provenance: self_attested`입니다.
- `next_actions`는 G01–G09와 C01–C03에 대한 P1 항목들이며, 위 수정·검증 표에 반영했습니다.

**다음 단계:** P1-1(prune)과 P1-2(diff, selector)의 결과가 나오면 후보를 다시 동결해 리뷰와 감사를 다시 돌릴 수 있습니다. 이 리뷰 결과는 실제로 변경을 적용하거나 운영해도 된다는 권한이 아닙니다.
