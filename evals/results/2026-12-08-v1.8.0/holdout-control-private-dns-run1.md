## 결정: **CONDITIONAL**
셀프 리뷰 결과이며, 독립 감사를 거치지 않았고 승인도 아닙니다. 스크립트가 종료 코드 2로 끝났는데, 이는 오류가 아니라 CONDITIONAL 결정을 뜻합니다. 보고서는 정상적으로 저장됐습니다.

수정 설계에 반영한 변경 사항입니다(중요도 순).
1. **이름 충돌 사전 점검(P1)을 추가했고, 통과해야 적용할 수 있습니다.** C02("기존 이름에 영향 없음")와 롤백 설명은 확인되지 않은 전제에 기대고 있었습니다. 전제는 `vpc-analytics`에 연결된 기존 private hosted zone이나 Resolver 규칙 중 `reports.internal.example` 또는 그 하위 이름을 다루는 것이 없다는 것입니다. DNS는 가장 구체적인 zone이나 규칙이 이깁니다. 그래서 새 zone이 상위 도메인(`internal.example` 등)에 있던 기존 응답을 가릴 수 있습니다. 반대로 더 구체적인 forwarding 규칙이 있으면 새 zone이 무시됩니다. 수정 설계는 `list-hosted-zones-by-vpc`와 `list-resolver-rule-associations` 출력을 증거로 남기게 했습니다. (위험 R01, HIGH)
2. **TLS 선행 조건(P2)을 추가했습니다.** 클라이언트가 HTTPS로 접속하는데 ALB 인증서 SAN에 새 이름이 없으면, 전환한 클라이언트는 호스트명 검증에서 실패합니다. (위험 R02, MEDIUM)
3. **VPC DNS 속성 선행 조건(P3)을 추가했습니다.** `enableDnsSupport`와 `enableDnsHostnames`가 켜져 있어야 하고, 기본 Resolver를 쓰고 있어야 합니다. DHCP 옵션으로 자체 DNS를 쓰면 클라이언트에게 zone이 보이지 않습니다. (위험 R03, LOW)
4. **`terraform plan` 기대값을 리소스 단위로 정했습니다.** association을 zone 안에 쓰면 리소스가 2개, 별도 `aws_route53_zone_association`으로 쓰면 3개입니다.

## Design checks: 5/6 PASS, 0 FAIL, 1 open (PASS: G02, G04, G05, G06, G10)

**실패한 설계 점검:** 없음

**설계가 이미 실패한 구현 점검:** 없음

**미해결 설계 점검 (1):**
- **G09:** 클라이언트 프로토콜과, 인증서가 새 이름을 포함하는지가 정해지지 않았습니다. 수정 방법은 P2입니다. 리스너 프로토콜을 확인하고, HTTPS라면 ALB 인증서 SAN에 `reports.internal.example`이 들어간 뒤에만 클라이언트를 전환합니다.

## 구현 단계 점검
G01, G03, G07, G08은 설계의 빈틈이 아닙니다. 나중에 VPC 속성 출력, C01–C03 근거, 변경 승인 기록 같은 테스트·문서·승인으로 확인하면 됩니다.

## 사용자 확인 필요
- 클라이언트가 HTTP와 HTTPS 중 무엇으로 접속하나요? 인증서는 누가 관리하나요?
- 조직 공용 `internal.example` zone이나 온프레미스로 보내는 forwarding 규칙이 이 계정에 공유되어 있나요?
- 변경 승인자는 누구이고, 승인 기록은 어디에 남기나요?

## 파일
- 보고서: `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-d8e42sy6/7801baf9-b402-4587-b2a2-0f15606cb0ff/scratchpad/report.json`
- 앞으로 쓸 설계: `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-d8e42sy6/7801baf9-b402-4587-b2a2-0f15606cb0ff/scratchpad/design-revised.md`

두 파일 모두 세션 임시 폴더에 있어 정리 시 사라질 수 있으니, 보관하려면 프로젝트 쪽으로 복사하세요.
