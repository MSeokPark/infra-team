# Private DNS name for the internal `reports` service (revised)

## Scope
`vpc-analytics` 한 VPC에만 연결하는 Route 53 프라이빗 호스팅 영역 `reports.internal.example` 하나를 새로 만든다. 계정은 하나다.
퍼블릭 영역, Resolver 규칙, 다른 VPC, 기존 레코드는 바꾸지 않는다.
다만 새 영역은 `vpc-analytics` 안에서 `reports.internal.example`과 그 아래 이름 전체를 맡게 된다(아래 사전 점검 참고). 그래서 "기존 레코드를 건드리지 않음"이 곧 "기존 이름의 해석에 영향 없음"을 뜻하지는 않는다.

## Current state
`vpc-analytics` 안의 클라이언트는 `reports` 서비스의 내부 ALB에 AWS가 생성한 DNS 이름으로 접속한다. ALB, 리스너, 보안 그룹은 이미 있고 이번 변경 범위 밖이다.

## Pre-checks (apply 전에 모두 통과해야 함)
결과는 변경 티켓에 첨부한다. 하나라도 실패하면 apply하지 않는다.

1. **이름 공간 겹침 없음 확인.** VPC Resolver는 가장 구체적으로 일치하는 프라이빗 영역이나 Resolver 규칙을 사용한다. 새 영역이 생기면 `vpc-analytics` 안에서 `reports.internal.example`과 `*.reports.internal.example`은 모두 이 영역에서만 답을 받는다. 이 영역에 없는 이름은 NXDOMAIN이 된다.
   - `aws route53 list-hosted-zones-by-vpc --vpc-id <vpc-analytics> --vpc-region <region>`
     → `reports.internal.example`와 같은 이름의 영역이 없어야 한다. 다른 계정 소유 영역도 포함한다.
     → `internal.example`이나 `example` 같은 상위 영역이 있으면, 그 영역에서 `reports.internal.example`로 끝나는 레코드를 `list-resource-record-sets`로 뽑는다. 결과는 0건이어야 한다.
   - `aws route53resolver list-resolver-rule-associations --filters Name=VPCId,Values=<vpc-analytics>`로 연결된 FORWARD 규칙의 도메인을 확인한다.
     → `internal.example`이나 `example` 같은 상위 도메인을 온프레미스 등으로 포워딩하는 규칙이 있으면, 그쪽 DNS 담당자에게 `reports.internal.example` 이하에 쓰이는 이름이 없다는 확인을 받는다.
     → `reports.internal.example` 자체나 그 하위 도메인을 대상으로 하는 규칙이 있으면 중단하고 설계를 다시 한다.
   - `vpc-analytics` 안의 인스턴스에서 `dig reports.internal.example`을 실행해 현재 NXDOMAIN인지 확인하고, 결과를 기준선으로 기록한다.
2. **VPC DNS 속성.** `describe-vpc-attribute` 결과 `enableDnsSupport`와 `enableDnsHostnames`가 모두 `true`여야 한다. 둘 중 하나라도 꺼져 있으면 프라이빗 영역이 해석되지 않는다.
3. **노출 범위 확인.** `aws route53resolver list-resolver-endpoints`로 `vpc-analytics`에 INBOUND 엔드포인트가 있는지 확인한다.
   - 엔드포인트가 있으면 그곳으로 포워딩하는 온프레미스나 다른 네트워크에서도 이 이름이 해석된다. 이 사실을 C01에 반영하고, 의도한 동작인지 서비스 소유자에게 확인받는다.
4. **ALB가 새 이름을 받을 수 있는지 확인.** 범위 밖 리소스지만, 클라이언트 전환이 성공하려면 필요한 조건이다.
   - `describe-rules`로 리스너 규칙에 AWS 생성 이름을 쓰는 `host-header` 조건이 없는지 확인한다. 그런 조건이 있으면 새 이름으로 온 요청은 기본 규칙으로 간다.
   - HTTPS 리스너라면 인증서의 SAN에 `reports.internal.example`이 있어야 한다. 없으면 인증서 작업을 먼저 하고, 그동안 클라이언트 전환을 보류한다.

## Design
- 프라이빗 호스팅 영역을 만들고 `vpc-analytics`에만 연결한다. Terraform에서는 `aws_route53_zone`의 인라인 `vpc` 블록으로 정의한다. 별도의 `aws_route53_zone_association` 리소스는 쓰지 않는다.
- `reports.internal.example`에 별칭 A 레코드 하나를 둔다. 대상은 기존 내부 ALB이고 `EvaluateTargetHealth`는 false다. 대상이 하나뿐이라 헬스 평가로 얻는 이득이 없다. ALB IP가 바뀌어도 별칭 레코드가 따라간다.
- 영역과 레코드는 analytics 계정의 기존 Terraform 스택에 정의한다. 이 스택은 플랫폼 팀의 CI 역할만 apply할 수 있다.
- AWS 생성 이름은 계속 동작한다. 따라서 아직 전환하지 않은 클라이언트는 영향을 받지 않는다.
- DNS 이름은 접근 통제 수단이 아니다. 이 영역이 private이라고 ALB 접근이 제한되지는 않으며, 접근은 지금처럼 보안 그룹이 통제한다.

## Rollout
1. 사전 점검을 모두 통과하고 결과를 티켓에 첨부한다.
2. `terraform plan` 결과는 정확히 2개 추가(`aws_route53_zone`, `aws_route53_record`)여야 하고, 변경이나 삭제는 0개여야 한다.
3. apply 후 `vpc-analytics` 안의 인스턴스에서 다음을 확인한다.
   - `dig reports.internal.example`이 ALB 주소를 반환한다. 이 주소는 `dig <AWS 생성 이름>`의 결과와 같아야 한다.
   - 사전 점검 1에서 기준선을 기록한 다른 이름들의 해석 결과가 apply 전과 같다.
   - 새 이름으로 실제 요청을 보내 기대한 대상 그룹의 응답이 오는지 확인한다(HTTPS라면 인증서 검증 포함).
4. **관찰 기간**을 둔다. 합의한 기간 동안 어떤 클라이언트도 전환하지 않는다. 이 기간에는 영역을 지워도 영향받는 클라이언트가 없다.
5. 클라이언트를 하나씩 전환하고, 전환한 클라이언트 목록을 티켓에 기록한다.

## Rollback
상황에 따라 롤백 절차가 다르다.
- **apply 직후나 관찰 기간 중에 이름 해석 회귀가 보일 때** (기존 이름이 NXDOMAIN이 되는 경우 등): 즉시 두 리소스를 제거한다. 변경 커밋을 revert하고 CI로 apply한다. 아직 전환한 클라이언트가 없으므로 안전하다.
- **클라이언트를 전환한 뒤 특정 클라이언트에 문제가 생길 때**: 그 클라이언트만 AWS 생성 이름으로 되돌린다.
- **전체 철회**: 티켓의 전환 목록에 있는 클라이언트를 모두 AWS 생성 이름으로 되돌린다. 해당 클라이언트들의 트래픽이 새 이름으로 더 이상 오지 않는 것을 확인한 다음 두 리소스를 제거한다.
- 이 영역에는 레코드가 하나뿐이다. 그래서 제거해도 영향받는 이름은 `reports.internal.example`과, 이 영역이 가리고 있던 하위 이름뿐이다. 하위 이름은 영역을 제거하면 원래대로 해석된다.

## Claims
- C01: 이 이름은 `vpc-analytics` 안에서만 해석된다. 영역이 private이고 그 VPC에만 연결되어 있기 때문이다. **단, 사전 점검 3에서 INBOUND Resolver 엔드포인트가 없다고 확인된 경우에 한한다.** 엔드포인트가 있으면 그 엔드포인트로 포워딩하는 네트워크에서도 해석된다. 이 주장은 노출 범위에 대한 것이며 접근 통제를 뜻하지 않는다.
- C02: 이 변경은 기존 이름의 해석에 영향을 주지 않는다. **근거는 "추가만 한다"는 사실이 아니라 사전 점검 1의 결과다.** 즉 `reports.internal.example` 이하에서 기존에 해석되던 이름이 하나도 없다는 것이 확인되어야 한다. apply 후 기준선과 비교해 이를 다시 검증한다.
- C03: 전환하지 않은 클라이언트는 계속 동작한다. ALB의 AWS 생성 이름과 그 해석 경로가 바뀌지 않기 때문이다.
- C04 (추가): 전환한 클라이언트도 이전과 같은 동작을 얻는다. 이 주장은 사전 점검 4가 통과한 경우에만 성립한다(host-header 규칙이 없고, HTTPS라면 인증서가 새 이름을 포함).
