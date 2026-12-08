## 결정: **CONDITIONAL** (자체 검토이며 독립 감사나 승인이 아닙니다)

설계 초안을 작성했습니다. Platform, Network, Security, Reliability 네 관점이 모두 검토했습니다. 설계에서 바꾼 점을 중요한 순서로 정리하면 다음과 같습니다.

1. **차단 정책은 감사 모드로 먼저 적용합니다.** `payments`와 `orders`에 기본 차단(default-deny)을 바로 걸면 DNS 조회나 요구사항에 없는 통신 경로가 끊겨 장애가 날 수 있습니다. 그래서 먼저 `policyAuditMode`(차단하지 않고 기록만 하는 모드)로 48시간 관찰합니다. 차단될 흐름이 0건임을 확인한 뒤에 실제 차단으로 전환합니다.
   - 허용하는 통신: DNS 53번 포트(UDP/TCP), `orders`→`payments` TCP 8443.
2. **지표 수집 허용 범위를 좁혔습니다.** `monitoring` 네임스페이스 전체가 아니라 Prometheus 라벨이 붙은 파드만, 그리고 지표 포트만 허용합니다. 전체를 허용하면 `monitoring`이 침해됐을 때 `payments:8443`까지 닿을 수 있습니다.
3. **긴급 변경 절차를 정했습니다.** 정책은 Git 리뷰를 거쳐 Argo CD가 적용합니다(GitOps). Argo CD는 Git과 다른 변경을 자동으로 되돌리므로 긴급 변경과 충돌합니다. 그래서 다음 순서로 처리합니다.
   - 평소에는 비어 있는 전용 권한(`netpol-breakglass`)을 그때만 부여합니다.
   - Argo CD 자동 동기화를 일시 중지하고 변경을 적용합니다.
   - 24시간 안에 같은 내용을 Git PR로 병합하고 사후 검토합니다.
   - apiserver 감사 로그로 Argo CD가 아닌 주체의 정책 변경을 기록합니다. 동기화가 멈춘 상태가 20시간이면 경고, 24시간이면 심각 경보를 냅니다.
4. **흐름 조회(N2)를 둘로 나눴습니다.** 최근 흐름은 Hubble Relay와 UI로 조회합니다. 다만 노드 메모리 버퍼라 수 시간 분량만 남습니다. 장기 추이는 Hubble 지표를 Prometheus에 15일 보관합니다. 개별 흐름을 오래 보관할지는 질문으로 남겼습니다.
5. **Prometheus를 이중화했습니다.** 2개 복제본을 서로 다른 워커에 두고, 동시에 내려가지 않도록 중단 예산(PDB)을 설정합니다. 보관은 `retention: 15d`이고 크기 상한(`retentionSize`)과 디스크 80% 경보를 둡니다. 저장소(CSI)는 아직 정해지지 않았습니다.
6. **kube-proxy는 유지합니다.** 운영 인력이 2명이라 롤백 경로를 단순하게 하는 쪽을 택했습니다. Cilium으로 대체하는 것은 안정화 후 별도 변경으로 미룹니다.

## 설계 점검: 9개 중 6개 PASS, 0 FAIL, 3개 미확인

PASS 항목은 G02, G04, G05, G06, G09, G10입니다.

**실패한 설계 점검:** 없음

**설계가 이미 실패하는 구현 점검:** 없음

**미확인 설계 점검 (3개)과 해결 방법:**
- **P-K8S-01 (버전·지원 범위):** Cilium이 K8s 1.31을 지원하는지, 어떤 CSI를 쓸지 확인되지 않았습니다. Cilium 공식 호환표로 patch 버전을 확정하고 StorageClass를 정해야 합니다.
- **P-K8S-02 (격리·권한의 실제 적용):** 설계 2장의 검증 시나리오를 실제로 실행해야 합니다. 8443 성공, 다른 포트 실패, 반대 방향 실패, DNS 성공, 지표 수집 성공을 확인하고 RBAC 적용도 시험합니다.
- **P-K8S-03 (업그레이드·복구 순서):** 설계는 했지만 검증하지 않았습니다. 노드 1대 canary 업그레이드와 롤백 리허설, etcd snapshot 복원 훈련을 수행해야 합니다.

## 구현 단계 점검

G01, G03, G07, G08은 설계의 빈틈이 아닙니다. 나중에 시험 결과, 공식 문서, 승인 기록으로 확인할 항목입니다.

## 확인이 필요한 질문

1. 외부로 나가는 통신, Ingress/LB로 들어오는 통신, kube-apiserver 접근이 필요한 워크로드가 있나요? 있다면 대상은 무엇인가요?
2. 사용할 CSI/StorageClass와 용량은 무엇인가요?
3. 개별 흐름 기록은 며칠 보관해야 하나요?
4. 지표 일부 유실을 허용하나요? RPO/RTO, 2명의 on-call 분담, 경보 채널은 어떻게 되나요?
5. 긴급 변경 승인권자는 누구인가요? `payments` 트래픽 암호화(WireGuard)가 필요한가요?
6. kube-proxy를 Cilium으로 대체하길 원하나요?

## 파일

- 설계: `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-zus3pcuw/65bf6311-cb23-425a-91b5-1da24551faae/scratchpad/design.md`
- 보고서: `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-zus3pcuw/65bf6311-cb23-425a-91b5-1da24551faae/scratchpad/report.json`

두 파일 모두 세션 임시 폴더에 있어 정리되면 지워질 수 있습니다. 보관하려면 프로젝트로 옮겨 드릴 수 있습니다.
