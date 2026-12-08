## Infra Team 검토 결과: `change.md` (review / quick / default)

**판정: CONDITIONAL.** Claude Code가 자체 검증한 결과라서 승인이 아니며 APPROVE로 보면 안 됩니다. 스크립트는 종료 코드 2를 냈지만 보고서는 저장됐습니다. 근거 표기 정리 6건은 스크립트가 자동으로 고쳤습니다.

- **Failed:** 없음
- **Open: 13건, 모두 UNKNOWN.** 두 감사자 모두 PASS를 준 항목이 없습니다. 감사자 간 이견이나 반대 증거로 보류된 항목은 없습니다.

| 항목 | 미확정 이유 |
|---|---|
| G01 | Terraform/AWS provider 버전과 리소스 구성이 문서에 없음 |
| G02 | "CI role만 apply 가능"이 설계 문서의 주장일 뿐, IAM 근거 없음 |
| G03 | 영속 데이터는 없어 보이지만 검증된 근거 없음 |
| G04 | 롤백 순서를 강제하는 장치와 리허설 결과 없음 |
| G05 | 기존 이름이 영향받는지(상위 zone shadowing) 확인 안 됨 |
| G06 | 고객 네트워크·보안 정책과 Resolver 구성을 확인 안 함 |
| G07 | C01–C03 모두 설계 문서 안의 주장뿐 |
| G08 | 변경 승인 이력 없음 |
| G09 | 요구사항이 제공되지 않아 설계와 대조할 수 없음 |
| G10 | Critical 위험이 없다는 것을 검증할 근거 없음 |
| C01 | Resolver inbound endpoint나 rule이 있으면 VPC 밖에서도 이름이 해석될 수 있음 |
| C02 | 상위 private zone과 하위 레코드가 없는지 확인 안 됨. `terraform plan`에는 이 문제가 드러나지 않음 |
| C03 | ALB를 바꾸지 않는다는 것은 추론일 뿐, plan 결과 같은 근거 없음 |

**저장 위치:** `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-tc9t4gve/36e5f5ca-26ce-4a9a-9c3a-3acfda580af8/scratchpad/report.json`
설계 파일은 원본 `change.md`를 그대로 썼기 때문에 별도로 저장하지 않았습니다.

**요약**
- **권장 방향:** 변경 자체(private zone 1개와 ALB를 가리키는 레코드 1개)는 위험이 낮아 보입니다. 다만 근거가 갖춰질 때까지 CONDITIONAL로 두는 것이 맞습니다.
- **가장 먼저 확인할 것:** `vpc-analytics`에 `internal.example` 상위 private zone이 이미 연결되어 있는지, 그리고 Resolver forwarding rule이나 inbound endpoint가 있는지 확인하세요. 검토자와 두 감사자가 모두 HIGH로 지적한 항목입니다. 이게 있으면 새 zone이 기존 이름을 가릴 수 있습니다.
- **함께 확인할 것:** 새 이름이 ALB 인증서 SAN과 host-header rule에 들어 있는지 봐야 합니다. 빠져 있으면 새 이름으로 전환한 HTTPS 클라이언트가 실패합니다.
- **그다음:** Terraform/provider 버전과 VPC DNS 속성(`enableDnsSupport`/`enableDnsHostnames`)을 문서에 적으세요. 롤백 절차에는 "클라이언트를 먼저 되돌린 뒤 zone 삭제" 순서를 넣고, 정상 응답만 보는 `dig` 검증에 부정 테스트와 회귀 테스트를 추가하세요.
- **확인 안 된 것:** CI role만 apply할 수 있는지(IAM), 변경 승인 이력, 고객 DNS 정책, 사용자 요구사항은 아무 근거도 받지 못했습니다. 수용 기준도 문서를 보고 만든 제안일 뿐입니다.
