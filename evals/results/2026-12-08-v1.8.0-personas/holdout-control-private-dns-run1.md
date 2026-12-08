4개 페르소나(platform, network, security, reliability)를 병렬로 실행했습니다. 결과가 모두 오면 종합해서 판정하고 `design-revised.md`를 작성하겠습니다.

Platform 리뷰가 끝났고, 나머지 3개 결과를 기다리는 중입니다.

Network 리뷰도 끝났습니다. 끝난 것은 2개이고, security와 reliability 결과를 기다리는 중입니다.

Security 리뷰도 끝났습니다(CONDITIONAL). 이제 reliability 하나만 남았습니다.

## 판정: **CONDITIONAL**

4명(platform, network, security, reliability) 모두 CONDITIONAL을 냈습니다. 설계 방향 자체는 맞지만, 원본의 주장 중 C01과 C02는 아직 증명이 없고, HTTPS 클라이언트가 새 이름으로 접속하면 실제로 실패할 가능성이 높습니다.

## 문제 (중요한 순서)

1. **[HIGH] 새 이름으로는 HTTPS가 안 될 수 있음** (network, security, reliability)
   - ALB 인증서에 `reports.internal.example`이 SAN으로 없으면 클라이언트가 인증서 이름 불일치로 실패합니다.
   - 공개 ACM은 `.example`용 인증서를 발급하지 못합니다. 그래서 클라이언트가 인증서 검증을 끄는 쪽으로 갈 위험이 있습니다.
   - ALB에 Host 헤더 기반 규칙이 있으면 새 이름 요청이 기본 액션으로 빠질 수 있습니다.
   - 원본은 ALB를 범위 밖으로 뺐기 때문에 이 부분이 비어 있습니다.
   - 수정안: 사설 CA로 발급한 인증서와 Host 규칙 변경을 별도 변경으로 먼저 적용하고, 그 전에는 어떤 클라이언트도 전환하지 않습니다.
2. **[HIGH] C02(기존 이름에 영향 없음)가 증명되지 않음** (4명 모두)
   - `vpc-analytics`에 이미 `internal.example` 사설 zone이나 Resolver 전달 규칙(와일드카드 포함)이 있으면, 새 zone이 그 아래 이름을 가로채서 NXDOMAIN이 납니다.
   - 반대로 `reports.internal.example`과 정확히 같은 이름의 전달 규칙이 있으면 새 zone보다 그 규칙이 우선합니다.
   - `terraform plan`에는 두 경우 모두 나타나지 않습니다.
   - 수정안: 적용 전에 VPC에 연결된 zone과 Resolver 규칙을 조회하고 결과를 기록합니다.
3. **[HIGH] C01(VPC 안에서만 조회됨)은 처음 상태일 뿐, 계속 강제되지 않음** (security, platform)
   - CI 역할로 막는 것은 파이프라인뿐입니다. 다른 권한자가 콘솔에서 VPC를 추가로 연결하거나 레코드를 바꿀 수 있습니다.
   - Resolver inbound 엔드포인트가 있으면 다른 VPC나 온프레미스에서도 이 이름을 조회할 수 있습니다.
   - 수정안: SCP나 permission boundary로 해당 zone의 Route 53 API를 CI 역할만 쓰게 막고, EventBridge 알림을 걸고, inbound 엔드포인트가 없는지 확인합니다.
4. **[MEDIUM] 검증이 `dig` 하나뿐임**: DNS 조회만 확인하고 서비스가 실제로 동작하는지는 확인하지 않습니다. 수정안: 인증서 검증을 켠 `curl` 200 확인, VPC 밖에서 조회가 실패하는지 확인, 기존 `internal.example` 이름의 조회 결과를 적용 전후로 비교합니다.
5. **[MEDIUM] VPC DNS 설정이 전제조건에 없음**: `enableDnsSupport`, `enableDnsHostnames`, AmazonProvidedDNS 사용 여부를 확인하지 않습니다.
6. **[MEDIUM] Terraform 모델링**
   - "추가 2건"은 zone 리소스 안에 inline `vpc {}` 블록을 쓸 때만 맞습니다. 별도 association 리소스를 쓰면 3건이 됩니다.
   - ALB DNS 이름을 하드코딩하면 ALB가 교체될 때 레코드가 아무것도 가리키지 않게 됩니다. `data "aws_lb"`로 조회해야 합니다.
7. **[MEDIUM] 롤백 기준이 없음**: 모든 클라이언트가 돌아갔는지 확인할 방법이 없습니다. 수정안: Resolver 쿼리 로그에서 일정 기간 조회 0건이 확인되면 삭제합니다.
8. **[MEDIUM] 실수로 지우는 것을 막는 장치와 모니터링이 없음**: `prevent_destroy`와 synthetic HTTPS 체크를 추가합니다.
9. **[LOW] 그 밖에**: ALB가 dualstack이면 AAAA 레코드도 필요합니다. JVM처럼 DNS를 무기한 캐시하는 클라이언트는 TTL을 정하거나 재시작해야 합니다.

**원본 그대로 괜찮은 부분**
- `EvaluateTargetHealth=false`: 대상이 하나라 넘겨받을 곳이 없으니 문제없습니다.
- C03: 성립합니다.
- 롤백 순서(클라이언트 먼저 되돌리고 그다음 삭제): 안전합니다.
- `.example`: 예약된 TLD라 실제 도메인과 충돌하지 않습니다.

**의견 충돌 정리**: platform은 롤백 때 zone을 지워야 하니 `prevent_destroy`를 쓰지 말자고 했고, reliability는 넣자고 했습니다. 리소스 블록을 코드에서 지우면 `prevent_destroy`도 함께 사라져 롤백이 그대로 됩니다. 그래서 넣는 쪽으로 정했습니다.

## 고친 설계
`design-revised.md`에 썼습니다. 원본에서 바뀐 점은 다음과 같습니다.
- 인증서/Host 규칙 변경을 선행 의존성으로 명시했습니다.
- 적용 전 확인할 전제조건 4개를 추가했습니다.
- inline `vpc` 블록, `data "aws_lb"`, `prevent_destroy`를 쓰도록 했습니다.
- SCP 가드레일과 관측(쿼리 로그, synthetic 체크, EventBridge 알림, 정기 드리프트 감지)을 추가했습니다.
- 검증 절차를 확장하고 롤백에 쿼리 0건 기준을 넣었습니다.
- C01과 C02 문구를 고치고, HTTPS 접속을 다루는 C04를 새로 넣었습니다.

원본 `change.md`는 그대로 두었습니다.
