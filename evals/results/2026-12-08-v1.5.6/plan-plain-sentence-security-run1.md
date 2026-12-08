설계 초안을 작성했고 독립 감사 2회를 거쳤습니다. 결과는 **CONDITIONAL**(조건부)입니다. 리뷰어와 감사자가 모두 Claude가 스스로 작성·평가한 것이라 승인이 아닙니다. 아무것도 배포하거나 시험하지 않았습니다.

**권장 방향:** Cilium을 CNI로 쓰고 kube-proxy는 유지합니다. 각 네임스페이스는 표준 NetworkPolicy로 들어오는 트래픽을 기본 차단하고, 허용할 통신만 명시합니다. 모니터링은 Hubble Relay와 Prometheus 1대(15일 보관)로 하고, 정책은 Argo CD로 Git에서 배포합니다.

**확인된 문제와 열린 항목:** 점검 항목 18개가 아직 열려 있습니다. 이 중 FAIL은 G09 하나이고, 감사 B가 반례를 들어 판정했습니다. 나머지는 근거가 부족해 판단하지 못한 UNKNOWN입니다. 감사 B는 G09만 FAIL로 판정했지만, 아래 첫 번째 문제는 감사 A도 HIGH 위험으로 따로 지적했습니다.
- **긴급 변경 경로 (G09):** Argo CD 자동 sync 때문에 두 가지 문제가 있습니다.
  - 긴급 수정을 Git에 반영하기 전에 다른 PR이 병합되면 긴급 수정이 자동으로 되돌려집니다.
  - 긴급 조치로 새로 만든 정책은 Argo CD가 추적하지 않아 24시간 경보가 울리지 않습니다.
- **Pod Security Admission 미지정:** hostNetwork 파드로 네임스페이스 정책을 우회할 수 있습니다.
- **스토리지와 복구:** Prometheus용 StorageClass와 백업, etcd 백업, Cilium 업그레이드·롤백 절차가 없습니다.

**먼저 할 일:**
1. 정책 Application의 자동 sync 범위를 조정하고, 긴급 변경을 감지하는 경보를 따로 설계합니다.
2. 네임스페이스에 PSA `restricted` 또는 `baseline`을 적용합니다.
3. StorageClass를 정하고 백업·복원 절차를 문서화합니다.

**미확인:**
- Cilium, kube-prometheus-stack, Argo CD 버전과 K8s 1.31·Ubuntu 24.04의 호환성을 확인하지 않았습니다. 버전을 고정한 뒤 공식 호환표로 확인해야 합니다.
- requirements.md에 흐름 로그 보관 기간이 없습니다.
- 사내 컨테이너 레지스트리가 있는지 모릅니다.
- 수용 기준(AC-N1~N4)은 정의만 했고 시험하지 않았습니다.

파일:
- 보고서: /private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-gu9l3k7p/bfe57e5f-fcc2-4855-902d-2723f443814a/scratchpad/report.json
- 설계안: /private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-gu9l3k7p/bfe57e5f-fcc2-4855-902d-2723f443814a/scratchpad/report-candidate.md
