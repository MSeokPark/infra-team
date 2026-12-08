5개 역할(principal, platform, network, security, reliability) 검토가 아직 진행 중입니다. 끝나면 자동으로 알림이 옵니다. 결과가 모두 모이면 다음을 진행합니다.

1. **종합:** 기존 구성, 최소 대안(Cilium + 기본 NetworkPolicy + Hubble CLI), 권고안(Cilium 정책 + Hubble + kube-prometheus-stack + GitOps)을 비교합니다.
2. **후보 고정과 감사:** 설계안을 고정하고, 별도 감사 역할이 처음부터 각 게이트를 판정하게 합니다.
3. **보고서 검증:** `policy.py check`로 판정 보고서를 확인합니다.

이 환경에서는 결과를 최대 CONDITIONAL까지만 판정할 수 있습니다.

Platform과 principal 검토가 끝났습니다. 둘 다 CONDITIONAL이며, 버전 호환성과 Prometheus 스토리지가 아직 근거가 없는 UNKNOWN입니다. 이제 network, security, reliability 결과를 기다립니다.

Security 검토가 끝났습니다. 판정은 CONDITIONAL입니다. 핵심 위험은 두 가지입니다. 하나는 Cilium allow 규칙이 누적되는 구조라 네트워크 정책이 우회될 수 있다는 점이고, 다른 하나는 Hubble/Grafana 접근 통제가 없다는 점입니다. 이제 network와 reliability 결과만 남았습니다.

Network 검토도 끝났습니다. 판정은 CONDITIONAL이며, 확인할 쟁점은 세 가지입니다.
- N1의 예외 범위: DNS와 monitoring scrape를 허용해야 하는지
- N2의 흐름 이력 보관 기간
- 언더레이 라우팅 모드

이제 reliability 결과만 기다리고 있습니다.

# Cilium 네트워크 정책·모니터링 설계: 1차안은 반려(REJECT)

설계 방향은 맞지만, 1차 설계안은 그대로 쓸 수 없습니다. 독립 감사에서 문제 두 개가 나왔습니다. 하나는 고객이 정한 네트워크 정책(N1)과 충돌하는 부분이고, 다른 하나는 운영 장애로 이어질 수 있는 롤백 결함입니다. 판정 검증기도 REJECT를 냈습니다. 감사 점수는 100점 만점에 15점입니다. 이 환경의 검증기는 구조만 점검하므로, 통과하더라도 승인은 아닙니다.

**검토 범위**
- 모드는 plan, 깊이는 standard입니다.
- `kubernetes` 프로필을 썼고, 보안 검토 역할을 추가했습니다.
- 클러스터에는 아무것도 설치하거나 시험하지 않았습니다. 버전, 용량, 임계값은 모두 확인 전 제안값입니다.

## 권고 방향

| 대안 | 판단 |
|---|---|
| CNI 없음 (현재 상태) | 클러스터가 기동되지 않습니다. 비교 기준으로만 둡니다. |
| 최소안: Cilium + 기본 NetworkPolicy + metrics-server | metrics-server는 지표를 보관하지 않아 15일 보관(N3)을 못 맞춥니다. |
| **권고안** | **Cilium 정책 계층 + Hubble Relay/CLI + Prometheus 15일 보관 + Flux** |
| 권고안 + 서비스 메시 | mTLS나 L7 요구가 없어, 운영자 2명에게는 과합니다. 기각합니다. |

**권고안 구성**
- **네트워크:** Cilium을 VXLAN 모드로 쓰고 kube-proxy는 유지합니다. 정책 적용 방식은 `policyEnforcementMode=default`입니다.
- **정책 구조:** 클러스터 전체에 걸리는 기준 정책(CCNP) 1개로 네임스페이스를 격리합니다. 그 위에 네임스페이스별 정책(CNP)으로 `orders`→`payments` TCP 8443을 양쪽(보내는 쪽, 받는 쪽)에서 허용합니다.
- **흐름 조회(N2):** Hubble Relay(mTLS)와 `hubble observe` 명령을 씁니다. Hubble 지표는 Prometheus로 보냅니다. Hubble UI는 배포하지 않습니다.
- **지표 보관(N3):** kube-prometheus-stack에서 `retention: 15d`, PV는 약 100Gi로 잡습니다. 외부로 나가는 생존 신호(deadman) 알림을 둡니다.
- **변경 관리(N4):** Flux를 쓰고, 보호 브랜치에서 다른 운영자 1명의 승인과 CI 통과를 거쳐야 적용됩니다. 정책 생성 권한은 Flux의 서비스 계정에만 줍니다. `payments`, `orders`에는 Pod Security `restricted`를 적용합니다.
- **도입 순서:** audit 모드로 먼저 적용하고, 문제가 없으면 enforce로 바꿉니다.

## 차단 항목 (먼저 고칠 것)

| 우선순위 | 대상과 수정 방향 | 게이트 / 근거 | 담당 | 완료 기준 |
|---|---|---|---|---|
| P0 | **N1 예외 처리.** monitoring→앱 메트릭 포트 예외는 없앱니다. 노드·파드 지표는 kubelet/cAdvisor와 node-exporter(host)로 받을 수 있어 앱 포트를 열 필요가 없습니다. DNS와 apiserver 예외는 고객에게 승인받거나, 승인 전까지 설계에 "미승인"으로 표시합니다. | G06 FAIL / R02, E01, E02 | security | 고객이 승인한 예외 목록이 있고, 연결 매트릭스 테스트에서 그 목록 밖 흐름은 모두 DROPPED |
| P0 | **롤백 경로.** break-glass 절차 첫 단계에 `flux suspend`를 넣습니다. 안 그러면 손으로 지운 정책을 Flux가 곧바로 다시 적용합니다. 기준 정책(CCNP)은 audit 모드로 먼저 반영합니다. | G10 FAIL / R04 (CRITICAL) | platform, reliability | 스테이징에서 잘못된 정책을 배포한 뒤 복구하는 리허설을 하고, 복구 시간을 기록 |
| P1 | **정책 우회 차단.** `networking.k8s.io` NetworkPolicy 생성 권한도 막습니다. allow 규칙은 누적되기 때문입니다. `payments`에 거부 우선 정책(`ingressDeny`)을 필수로 둡니다. | G02, C05 / R03 | security | 각 계정에서 `kubectl auth can-i` 결과가 forbidden이고, allow-all 정책을 추가해도 차단이 유지 |
| P1 | **N4 충돌 해소.** "break-glass로 먼저 적용하고 PR은 사후에" 방식은 N4의 "적용 전 검토"와 맞지 않습니다. 고객 승인을 받거나 이 방식을 제거합니다. | C08 / R13 | principal | 고객이 승인한 긴급 변경 절차 |
| P1 | **버전 고정.** 2026-12 기준 K8s 1.31은 지원이 끝났을 것으로 추정합니다(공식 확인 전). Cilium, 커널 6.8, 차트, Flux 버전을 공식 호환성 표와 대조합니다. | G01, P-K8S-01 / R01 | platform | 공식 문서 URL·해당 절·버전을 근거로 기록 |
| P1 | **복구 체계.** Prometheus용 StorageClass를 정하고 `retentionSize`를 올리거나 없앱니다. 지금 값(85GB)이면 15일이 되기 전에 데이터가 지워질 수 있습니다. etcd 스냅샷과 TSDB 복원 테스트도 추가합니다. | G03, P-K8S-03 / R05, R10, R12 | reliability | 실제 복원 결과가 승인된 RPO/RTO를 충족 |
| P1 | **webhook 차단 위험.** 기준 정책이 apiserver→admission webhook 연결을 막을 수 있습니다. 해당 흐름을 확인하고 필요하면 예외를 둡니다. | C09 / R11 | network | 도입 순서 테스트에서 webhook 호출 정상 |

## 역할별 소견

- **Principal:** 최소 충분안을 권고합니다. Hubble UI와 Grafana는 선택 사항입니다. N1과 N3이 충돌할 수 있다고 지적했습니다.
- **Platform:**
  - 설치 순서는 CNI → Flux → Cilium 소유권 이관 → 정책 순서여야 합니다.
  - kube-prometheus-stack의 CRD는 차트 업그레이드 전에 따로 적용해야 합니다.
  - StorageClass 정보가 없습니다.
- **Network:**
  - 네임스페이스별 정책만 쓰면 신규 네임스페이스, `monitoring`, `kube-system`이 모두 허용 상태로 남습니다.
  - Hubble 링 버퍼는 휘발성이라 과거 흐름을 조회할 수 없습니다.
- **Security:** 정책 우회 경로, Hubble·Grafana 인증, 운영자 2명 체제의 상호 검토 한계를 지적했습니다.
- **Reliability:** 정책 오배포로 Flux까지 막히는 시나리오, PV 유실, 외부 deadman 알림 부재를 지적했습니다.
- **감사:** 위 소견에 더해 다음을 찾았습니다.
  - N3은 앱 메트릭 포트 없이도 충족되므로 그 예외는 필요 없습니다.
  - `flux suspend`가 빠져 있습니다.
  - `retentionSize` 값 문제, etcd 복구 절차 부재.
  - 위험 R04를 CRITICAL로 올리라고 권고했고, 그대로 반영했습니다.

## 재설계 전에 확인이 필요한 것

1. **Q1:** N1의 "네임스페이스 간 차단"에서 DNS(kube-system)와 apiserver는 예외로 인정합니까? 같은 네임스페이스 안의 트래픽은 허용입니까?
2. **Q2:** N2는 얼마나 과거의 흐름까지 조회해야 합니까? 실시간 조회만이면 Hubble로 충분하고, 며칠 치가 필요하면 Hubble exporter → Loki 구성을 추가해야 합니다.
3. **Q3:** `payments`가 PCI 같은 규제 데이터를 다룹니까? 답에 따라 WireGuard 암호화와 직무 분리가 필요한지 결정됩니다.
4. **Q4:** 쓸 수 있는 StorageClass는 무엇이고, 지표를 잃어도 되는 수준(SLO, RPO/RTO)은 어디까지입니까?
5. **Q5:** K8s 1.31을 꼭 유지해야 합니까, 아니면 지원 중인 버전으로 올릴 수 있습니까?

답을 주시면 v2를 만들고, 검토 5개와 감사를 처음부터 다시 돌리겠습니다(재설계는 최대 2회). 검토 결과는 설계 판단이며, 클러스터에 손댈 권한을 뜻하지는 않습니다.

**파일 위치**
- 고정한 후보 설계(SHA-256 `a293633d6a8f012a1e91e7b02ed79aa8158feed09f9055d1b2d11000eff8fb40`): `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-nm4zprw9/e0e99195-c7f2-41e6-94d1-c94582845f1b/scratchpad/candidate.md`
- 판정 보고서: `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-nm4zprw9/e0e99195-c7f2-41e6-94d1-c94582845f1b/scratchpad/report.json`
- 두 파일 모두 임시 폴더라 정리 시 지워질 수 있습니다. 보관하려면 원하는 위치로 옮겨 주세요.

<details>
<summary>판정 보고서 JSON (검증기에 넣은 내용 그대로)</summary>

```json
{
  "schema_version": 1,
  "mode": "plan",
  "depth": "standard",
  "profile": "kubernetes",
  "specialists": ["security"],
  "snapshot": "a293633d6a8f012a1e91e7b02ed79aa8158feed09f9055d1b2d11000eff8fb40",
  "design_runs": {
    "infra-principal-architect": "observed:claude-task/principal-review-20261208",
    "infra-platform-architect": "observed:claude-task/platform-review-20261208",
    "infra-network-architect": "observed:claude-task/network-review-20261208",
    "infra-security-architect": "observed:claude-task/security-review-20261208",
    "infra-reliability-architect": "observed:claude-task/reliability-review-20261208"
  },
  "persistent_data": true,
  "critical_claims": ["C01","C02","C03","C04","C05","C06","C07","C08","C09","C10"],
  "evidence": {
    "E01": {"class":"VERIFIED","source_type":"inspection","locator":"requirements.md:1-16","scope":"고객 요구사항 N1-N4, 환경, 제약","observation":"K8s 1.31, CP3+W6, Ubuntu 24.04, CNI 미설치; N1은 orders->payments TCP 8443 외 네임스페이스 간 차단, 예외 조항 없음; 인터넷 비노출, 운영 2인","date":"2026-12-08","checks":["G01","G03","G06","G09"]},
    "E02": {"class":"VERIFIED","source_type":"inspection","locator":"scratchpad/candidate.md 3-11절 (sha256 a293633d...)","scope":"후보 설계 문서 내용","observation":"설계가 DNS(kube-system 53)와 monitoring->앱 메트릭 포트 예외를 N1 승인 없이 포함; 롤백은 break-glass kubectl delete이며 flux suspend 없음; 버전 미고정","date":"2026-12-08","checks":["G01","G02","G03","G04","G06","G07","G09","G10","P-K8S-03","C05"]},
    "E03": {"class":"VERIFIED","source_type":"inspection","locator":"git status (작업 트리)","scope":"로컬 저장소","observation":"requirements.md와 .claude/만 존재; 매니페스트, Helm values, RBAC, 브랜치 보호 설정 없음","date":"2026-12-08","checks":["G08","P-K8S-02","C08"]},
    "E04": {"class":"INFERRED","source_type":"analysis","locator":"platform/network/security/reliability 검토 소견 (세션 내)","scope":"버전 수명, Cilium 정책 의미, Hubble 버퍼, Prometheus 용량, 우회 경로","observation":"K8s 1.31 EOL 추정, default 모드는 선택된 엔드포인트만 deny, Hubble 링 버퍼 휘발, 20-40GB 추정, CNP/NetworkPolicy 누적 허용 우회 가능","date":"2026-12-08","checks":["G01","G02","G07","C03","C04","C05","C07"]},
    "E05": {"class":"UNKNOWN","source_type":"unavailable","locator":"docs.cilium.io 호환성 매트릭스, kubernetes.io 릴리스 이력, 차트 README (미열람)","scope":"버전 지원 범위","observation":"본 세션에서 공식 문서를 열람하지 않음","date":"2026-12-08","checks":["G01","P-K8S-01","C01"]},
    "E06": {"class":"UNKNOWN","source_type":"unavailable","locator":"Prometheus TSDB 복원 테스트 (미수행)","scope":"N3 영속 데이터 복구","observation":"복원 테스트 미수행, StorageClass 미정","date":"2026-12-08","checks":["G03","C07"]},
    "E07": {"class":"UNKNOWN","source_type":"unavailable","locator":"스테이징 연결 매트릭스, audit->enforce, 롤백 리허설 (미수행)","scope":"정책 동작과 롤백","observation":"클러스터 없음, 테스트 미수행","date":"2026-12-08","checks":["G04","P-K8S-02","P-K8S-03","C02","C03","C09","C10"]},
    "E08": {"class":"UNKNOWN","source_type":"unavailable","locator":"고객 확인 사항 Q1-Q5 (미제공)","scope":"N1 예외 승인, SLO/RPO/RTO, StorageClass, 데이터 등급, N2 조회 기간","observation":"입력 없음","date":"2026-12-08","checks":["G03","G05","C06","C08"]},
    "E09": {"class":"INFERRED","source_type":"analysis","locator":"세션 기록 (observed reference, 런타임 UUID 아님)","scope":"외부 상태 변경 여부","observation":"로컬 파일 읽기와 scratchpad 쓰기만 수행; 클러스터 및 원격 호출 없음 (자기 진술)","date":"2026-12-08","checks":["G08"]}
  },
  "audit": {
    "role": "infra-design-auditor",
    "run_id": "observed:claude-task/design-audit-20261208",
    "snapshot": "a293633d6a8f012a1e91e7b02ed79aa8158feed09f9055d1b2d11000eff8fb40",
    "checks": {
      "G01": {"status":"UNKNOWN","reason":"버전 미고정, 호환성 매트릭스 미확인; 1.31 EOL은 추론","evidence":["E01","E02","E04","E05"]},
      "G02": {"status":"UNKNOWN","reason":"권한 통제 미적용·미검증; RBAC가 networking.k8s.io NetworkPolicy 생성을 막지 않아 누적 허용 우회 경로 잔존(추론)","evidence":["E02","E04"]},
      "G03": {"status":"UNKNOWN","reason":"TSDB 영속 데이터 복원 테스트 없음, StorageClass 미정, etcd 복구 미설계","evidence":["E01","E02","E06","E08"]},
      "G04": {"status":"UNKNOWN","reason":"롤백 리허설 없음; flux suspend 없는 break-glass 변경은 Flux가 되돌림(추론)","evidence":["E02","E07"]},
      "G05": {"status":"UNKNOWN","reason":"SLO/RPO/RTO 없음, Prometheus 1 replica","evidence":["E08"]},
      "G06": {"status":"FAIL","reason":"N1은 orders->payments:8443만 허용하나 설계 5.1/5.4가 DNS와 monitoring->앱 메트릭 포트를 승인 없이 허용; N3는 kubelet/cAdvisor로 충족 가능해 E2 예외도 불필요","evidence":["E01","E02"],"risks":["R02"]},
      "G07": {"status":"UNKNOWN","reason":"C01-C10 목록은 있으나 근거가 설계 자체와 추론뿐","evidence":["E02","E04"]},
      "G08": {"status":"UNKNOWN","reason":"외부 변경 없음은 자기 진술; 로컬 작업 트리만 확인","evidence":["E03","E09"]},
      "G09": {"status":"UNKNOWN","reason":"AC1-AC4가 N1-N4에 연결되나 2인·비노출 제약 검증 항목 없음, AC3가 지표 계열 확인 누락","evidence":["E01","E02"]},
      "G10": {"status":"UNKNOWN","reason":"제출된 등록부에 CRITICAL/BLOCKER 없음; R04는 CRITICAL로 보정 권고, 등록부 완전성 미검증","evidence":["E02"]},
      "P-K8S-01": {"status":"UNKNOWN","reason":"버전 스큐·CNI/CSI 지원 근거 없음","evidence":["E05"]},
      "P-K8S-02": {"status":"UNKNOWN","reason":"VERIFIED만 인정, 적용된 것 없음","evidence":["E03","E07"]},
      "P-K8S-03": {"status":"UNKNOWN","reason":"PDB는 문서화만 언급, etcd snapshot·제어면 복구·drain 테스트 없음","evidence":["E02","E07"]},
      "C01": {"status":"UNKNOWN","reason":"버전 미확정","evidence":["E05"]},
      "C02": {"status":"UNKNOWN","reason":"언더레이 MTU/방화벽 미확인","evidence":["E07"]},
      "C03": {"status":"UNKNOWN","reason":"예외 승인 전제, CCNP로 같은 네임스페이스만 허용 표현 가능 여부 미확인","evidence":["E04","E07"]},
      "C04": {"status":"UNKNOWN","reason":"C03과 동일, 신규 네임스페이스 내부 허용 방식 미확인","evidence":["E04"]},
      "C05": {"status":"UNKNOWN","reason":"K8s NetworkPolicy 경로 열림, ingressDeny 선택 사항","evidence":["E02","E04"]},
      "C06": {"status":"UNKNOWN","reason":"실시간 조회만, 조회 기간 미정, read-only 계정은 port-forward 불가","evidence":["E08"]},
      "C07": {"status":"UNKNOWN","reason":"용량 추론, retentionSize 85GB가 15일 전 삭제 가능","evidence":["E04","E06"]},
      "C08": {"status":"UNKNOWN","reason":"저장소·브랜치 보호 부재, 사후 PR 방식은 적용 전 검토와 충돌","evidence":["E03","E08"]},
      "C09": {"status":"UNKNOWN","reason":"순서 타당하나 미시험, admission webhook ingress 차단 가능성","evidence":["E07"]},
      "C10": {"status":"UNKNOWN","reason":"Flux 재적용 문제, 마이너 다운그레이드 제한 미확인","evidence":["E07"]}
    },
    "evidence_classes": {"E01":"VERIFIED","E02":"VERIFIED","E03":"VERIFIED","E04":"INFERRED","E05":"UNKNOWN","E06":"UNKNOWN","E07":"UNKNOWN","E08":"UNKNOWN","E09":"INFERRED"},
    "score": {
      "feasibility": {"points":2,"reason":"요구 대비 대안 비교 존재, 호환성 근거 없음","evidence":["E01","E02"]},
      "security": {"points":1,"reason":"통제는 설계에만 존재, G06 FAIL","evidence":["E02"]},
      "reliability": {"points":0,"reason":"복원·롤백 테스트 없음","evidence":[]},
      "operations": {"points":2,"reason":"GitOps·알림·2인 운영 고려가 설계에 있으나 미검증","evidence":["E02"]},
      "performance": {"points":0,"reason":"용량 산정이 추론뿐","evidence":[]},
      "impact": {"points":6,"reason":"그린필드 확인, 외부 변경 미확인","evidence":["E03"]},
      "cost": {"points":1,"reason":"A3 기각과 최소 구성, 비용 수치 없음","evidence":["E02"]},
      "testability": {"points":3,"reason":"AC1-AC5 측정 가능하게 정의, 실행 기록 없음","evidence":["E02"]}
    }
  },
  "risks": {
    "R01": {"severity":"HIGH","description":"K8s 1.31/Cilium 버전 지원 종료 가능성, 버전 미고정","status":"OPEN"},
    "R02": {"severity":"HIGH","description":"설계가 N1 원문에 없는 DNS·scrape·apiserver 예외를 승인 없이 포함","status":"OPEN"},
    "R03": {"severity":"HIGH","description":"정책 우회: CNP 및 networking.k8s.io NetworkPolicy 생성 권한, Flux 권한, hostNetwork","status":"OPEN"},
    "R04": {"severity":"CRITICAL","description":"잘못된 baseline CCNP가 전 앱 네임스페이스 DNS/egress 차단; break-glass 삭제를 Flux가 재적용(flux suspend 없음)하여 복구 경로 상실","status":"OPEN"},
    "R05": {"severity":"HIGH","description":"Prometheus PV 유실 복구 방안·StorageClass 미정, 복원 미시험","status":"OPEN"},
    "R06": {"severity":"MEDIUM","description":"N2 이력 조회 기간 미정, Hubble 버퍼 휘발","status":"OPEN"},
    "R07": {"severity":"MEDIUM","description":"Hubble/Grafana 접근 통제와 흐름 메타데이터 노출","status":"OPEN"},
    "R08": {"severity":"MEDIUM","description":"언더레이 MTU/방화벽/라우팅 정보 없음","status":"OPEN"},
    "R09": {"severity":"MEDIUM","description":"2인 운영 상호 리뷰 공백·on-call 부담, SLO 부재","status":"OPEN"},
    "R10": {"severity":"HIGH","description":"etcd 백업과 제어면 복구 절차 부재","status":"OPEN"},
    "R11": {"severity":"HIGH","description":"baseline이 apiserver->monitoring 등 admission webhook ingress를 차단할 가능성","status":"OPEN"},
    "R12": {"severity":"MEDIUM","description":"retentionSize 85GB가 15일 이전 데이터 삭제로 N3 위반 가능","status":"OPEN"},
    "R13": {"severity":"HIGH","description":"break-glass 후 사후 PR 방식이 N4 적용 전 검토와 충돌","status":"OPEN"}
  },
  "score": {
    "feasibility": {"points":2,"reason":"감사 점수와 동일하게 보정","evidence":["E01","E02"]},
    "security": {"points":1,"reason":"G06 FAIL","evidence":["E02"]},
    "reliability": {"points":0,"reason":"복원·롤백 미시험","evidence":[]},
    "operations": {"points":2,"reason":"설계만 존재","evidence":["E02"]},
    "performance": {"points":0,"reason":"추론뿐","evidence":[]},
    "impact": {"points":6,"reason":"그린필드","evidence":["E03"]},
    "cost": {"points":1,"reason":"최소 구성 선택","evidence":["E02"]},
    "testability": {"points":3,"reason":"수락 기준 정의","evidence":["E02"]}
  },
  "reported_decision": "REJECT"
}
```

검증기 결과: 종료 코드 3(REJECT), 기재한 판정과 일치, 자체 기재(self-attested), 점수 15/100.
- **P0 G06:** N1 위반.
- **P0 G10:** R04가 CRITICAL로 열려 있어 FAIL. 감사자는 이 항목을 UNKNOWN으로 냈지만, 검증기가 위험 등록부의 CRITICAL을 보고 FAIL로 판정했습니다.
- **P1:** 나머지 게이트, 프로필 조건, 핵심 주장 21건이 UNKNOWN입니다.
</details>
