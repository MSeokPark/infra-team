# Private DNS name for the internal `reports` service

## 변경 내역 (추가)

| 원문 위치 | 새 값 | 이유 |
|---|---|---|
| Design, 첫 항목 앞 | 적용 전 상위 도메인 zone·Resolver rule 부재 확인 | 기존 이름 가림(shadowing) 방지, C02 근거 |
| Design, 첫 항목 앞 | VPC DNS 속성 두 개 true 확인 | private zone 응답 전제 조건 |
| Design, 클라이언트 전환 항목 앞 | HTTPS 인증서·host 규칙이 새 이름을 포함 | 전환 클라이언트의 TLS 실패 방지 |
| Rollout and rollback 끝 | 검증 표 | 구현 점검 항목의 통과 기준 |

## Scope
One new Route 53 private hosted zone `reports.internal.example` associated with exactly one VPC, `vpc-analytics`, in one AWS account. No public zone, resolver rule, other VPC or existing record changes.

## Current state
Clients inside `vpc-analytics` reach the internal Application Load Balancer of the `reports` service by its AWS-generated DNS name. The ALB, its listeners and security groups already exist and are out of scope.

## Design
- 적용 전 `aws route53 list-hosted-zones-by-vpc`와 `aws route53resolver list-resolver-rule-associations`로 `vpc-analytics`에 `internal.example`, `example` 또는 `reports.internal.example`를 덮는 private hosted zone이나 Resolver forwarding rule이 없음을 확인하고, 있으면 그 아래 `reports.internal.example` 하위 이름을 전부 목록화해 이 zone으로 옮기기 전까지 적용하지 않는다. (추가)
- 적용 전 `vpc-analytics`의 `enableDnsSupport`와 `enableDnsHostnames`가 모두 true인지 확인한다. (추가)
- Create the private hosted zone and associate it only with `vpc-analytics`.
- Add one alias A record `reports.internal.example` that targets the existing internal ALB, with `EvaluateTargetHealth` set to false.
- The zone and record are defined in the existing Terraform stack for the analytics account; only the platform team's CI role can apply that stack.
- 첫 클라이언트 전환 전, ALB의 HTTPS 리스너 인증서가 `reports.internal.example`을 SAN으로 포함하고 리스너 규칙이 Host 헤더로 이 이름을 다르게 라우팅하지 않음을 확인한다; 포함하지 않으면 인증서 추가를 별도 변경으로 먼저 처리한다. (추가)
- Clients switch to the new name one by one; the AWS-generated name keeps working, so a client that has not switched is unaffected.

## Rollout and rollback
`terraform plan` must show exactly two additions (the zone with its association, and the record) and nothing changed or destroyed.
After apply, `dig reports.internal.example` from an instance in `vpc-analytics` must return the ALB addresses.
Rollback is moving clients back to the AWS-generated name and then removing the two resources; no other name resolves through this zone.

### 검증 (추가)

| 항목 | 테스트 또는 수집할 것 | 통과 기준 |
|---|---|---|
| version compatibility (G01) | 사용 중인 AWS provider 버전과 `aws_route53_zone`의 `vpc` 블록, alias 레코드 지원 확인 | `terraform validate`와 plan이 오류 없이 두 개 추가만 표시 |
| data loss prevention and recoverability (G03) | 영구 데이터 없음 확인; 롤백 후 `dig`로 AWS 생성 이름 응답 확인 | 롤백 후 기존 이름이 ALB 주소를 반환하고 새 zone이 삭제됨 |
| evidence for key claims (G07) | 위 사전 확인 두 명령의 출력과 VPC 속성 조회 결과 보관 | 상위 도메인 zone·rule 없음, DNS 속성 둘 다 true |
| external change and approval record (G08) | CI 실행 기록에 plan 출력과 승인자, CloudTrail의 `CreateHostedZone`·`ChangeResourceRecordSets` 이벤트 | 승인된 plan과 실제 apply가 일치하고 주체가 CI role뿐임 |

## Claims
- C01: The name resolves only inside `vpc-analytics`, because the zone is private and associated with that VPC alone.
- C02: The change cannot affect any existing name, because it only adds a new zone and one record.
- C03: Clients that have not switched keep working, since the ALB's AWS-generated name is unchanged.
