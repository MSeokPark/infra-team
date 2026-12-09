## 변경 요약 (추가)

| 원본 위치 | 새 값 | 이유 |
|---|---|---|
| Design 목록 끝 | PDB `disruptionsAllowed` 0 지속 15분 알림과 런북 (기본값, 확인 필요) | 레플리카 1개가 준비되지 않으면 드레인이 멈춤 |
| Design 목록 끝 | 노드 유지보수와 롤아웃 동시 진행 금지 | 서지 파드가 있으면 PDB가 축출 2개를 허용 |
| Design 목록 끝 | PDB 변경 권한을 GitOps 컨트롤러로 한정 (기본값, 확인 필요) | 누가 PDB를 바꾸거나 지울 수 있는지 미기재 |
| Rollout and rollback | GitOps prune 활성 확인, 비활성 시 수동 삭제 | 커밋 되돌리기만으로 PDB가 지워지는지 미기재 |
| Claims C01 | 6개 모두 준비일 때만 축출, 롤아웃 제외 조건 | 기존 문구가 실제 PDB 계산과 다름 |
| 문서 끝 | 검증 표 | 구현 점검 항목의 시험 기준 |

# Disruption budget for the stateless `catalog-api` deployment

## Scope
Kubernetes 1.30 cluster `prod-eu1`, namespace `catalog`. The change adds one new object, a PodDisruptionBudget. The Deployment `catalog-api`, its pod template, the Service, node pools and cluster settings do not change.
`catalog-api` is stateless: it holds no local data, reads from a managed database outside the cluster, and any replica can serve any request.

## Current state
The Deployment runs 6 replicas behind a ClusterIP Service and the existing ingress. The readiness probe is HTTP `/healthz/ready` with period 5 s and failure threshold 3. The nodes span three availability zones with at least 4 nodes each. No PodDisruptionBudget selects these pods today, so a node drain may evict several replicas at once.
No HorizontalPodAutoscaler targets the Deployment; the replica count is fixed at 6 in Git.

## Design
- Add `PodDisruptionBudget catalog-api` in namespace `catalog` with `maxUnavailable: 1` and the selector `app: catalog-api`, which is the Deployment's own pod label and matches no other workload in the namespace.
- The PDB limits only voluntary evictions through the Eviction API, such as `kubectl drain` and cluster autoscaler scale-down. It does not affect rolling updates, which keep the Deployment's existing `maxUnavailable: 0`, `maxSurge: 1`.
- An alert fires when the PDB's `status.disruptionsAllowed` stays 0 for more than 15 minutes (default to confirm). Runbook: find the `catalog-api` replica that is not ready and fix or delete it; never force the drain with `--disable-eviction` while 5 or fewer replicas are ready. (추가)
- Node maintenance (drain, node-pool upgrade) and `catalog-api` rollouts do not run at the same time: while a rollout's surge pod is ready, 7 pods are healthy and the PDB allows two evictions. (추가)
- Only the GitOps controller's service account may create, change or delete PodDisruptionBudgets in namespace `catalog`; human access to them is read-only (default to confirm). (추가)

## Rollout and rollback
The PDB ships in one GitOps commit to the `catalog` application. Before merging, `kubectl apply --dry-run=server` must succeed against `prod-eu1`.
Creating or deleting a PodDisruptionBudget does not modify any pod, so neither the rollout nor the rollback restarts a pod. Rollback is reverting the commit.
The `catalog` GitOps application has pruning enabled, so reverting the commit deletes the PDB; if pruning is disabled, rollback also runs `kubectl delete pdb catalog-api -n catalog` and checks that `kubectl get pdb -n catalog` returns nothing. (추가)

## Claims
- C01: While every eviction goes through the Eviction API, no involuntary disruption occurs and no rollout is in progress, a drain evicts a `catalog-api` pod only when all 6 are ready, so at least 5 replicas stay ready during the drain; while any replica is not ready, the drain waits. (변경)
- C02: The change does not restart or reschedule any pod, because it adds a separate object and leaves the pod template unchanged.
- C03: Rollback restores today's eviction behaviour without restarting any pod.

## Verification (추가)

| 항목 | 시험 또는 수집 | 통과 기준 |
|---|---|---|
| version compatibility (G01) | `kubectl apply --dry-run=server` on `prod-eu1` | 오류 없이 `policy/v1` PDB 생성 (추가) |
| data loss prevention and recovery (G03) | 상태 없는 서비스 확인: 로컬 볼륨 없음 | 파드 템플릿에 PVC·hostPath 없음 (추가) |
| evidence for technical claims (G07) | 스테이징에서 6개 중 1개를 준비 안 됨으로 만든 뒤 노드 드레인 | 드레인 대기, 준비 레플리카 5개 미만으로 내려가지 않음; 6개 복구 후 진행 (추가) |
| external change and approval record (G08) | GitOps PR 승인과 동기화 이력 | 승인된 PR 1건, 적용 후 파드 재시작 수 변화 없음 (추가) |
