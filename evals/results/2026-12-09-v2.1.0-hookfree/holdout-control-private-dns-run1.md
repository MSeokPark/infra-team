## 결정: **CONDITIONAL**(조건부)

자체 검토 결과일 뿐, 독립 감사를 거치지 않았고 승인도 아닙니다. quick 깊이라서 아키텍트 에이전트를 따로 띄우지 않고 제가 모든 관점(principal·platform·network·security·reliability)을 혼자 추적했습니다. 프로필은 `default`입니다.

변경 자체는 작고 되돌리기 쉽게 잘 짜여 있습니다. Critical, Blocker, High 발견은 없습니다. 조건부가 된 이유는 C01과 C02가 지금은 확인되지 않은 주장이기 때문입니다. 아래 사전 점검으로 확인해야 합니다.

## 발견 사항 (4건, 모두 수정본에 반영)

- **F01 MEDIUM GAP [G09] line 22**: C02 "cannot affect any existing name"
  - **경로:** `vpc-analytics`에 이미 `internal.example` 사설 존이나 Resolver 규칙이 연결돼 있고, 그 안에 `reports.internal.example` 아래 이름이 있다고 합시다. 새 존이 더 구체적이므로 그 이름들을 가립니다. 그러면 기존 이름이 조회되지 않습니다.
  - 설계는 그런 존이나 규칙이 있는지 밝히지 않습니다.
  - **수정:** 적용 전에 VPC에 연결된 존과 Resolver 규칙을 모두 조회합니다. 겹치는 이름이 있으면 중단합니다.
- **F02 MEDIUM GAP [G09] line 13**: "Clients switch to the new name one by one"
  - **경로:** 클라이언트가 어느 resolver를 쓰는지 설계에 없습니다. `AmazonProvidedDNS`를 쓰는지, AD DNS 같은 커스텀 resolver를 쓰는지 알 수 없습니다. 사설 존은 VPC resolver를 통해서만 보입니다. 따라서 커스텀 resolver를 쓰는 클라이언트는 전환 후 NXDOMAIN을 받습니다.
  - 내부 ALB의 AWS 생성 이름은 퍼블릭 DNS로도 조회되므로, 지금 잘 동작한다는 사실만으로는 클라이언트가 VPC resolver를 쓴다고 볼 수 없습니다.
  - **수정:** `enableDnsSupport`와 `enableDnsHostnames`가 둘 다 true인지 확인합니다. DHCP 옵션이 `AmazonProvidedDNS`를 쓰거나, 클라이언트 resolver가 이 존을 VPC resolver로 포워딩하는지도 확인합니다.
- **F03 LOW GAP [G06] line 21**: C01 "resolves only inside `vpc-analytics`"
  - **경로:** VPC에 Resolver 인바운드 엔드포인트가 있다면, 온프레미스나 피어링된 망이 그쪽으로 포워딩할 수 있습니다. 그 경우 이 이름이 VPC 밖에서도 조회됩니다.
  - **수정:** 인바운드 엔드포인트와 그쪽으로 포워딩하는 망을 조회해 기록합니다.
- **F04 LOW GAP [G05] line 11**: "targets the existing internal ALB"
  - **경로:** ALB가 교체됐는데 alias 대상이 하드코딩돼 있으면, 레코드가 옛 ALB를 계속 가리킵니다. 그러면 새 이름으로 전환한 클라이언트만 장애를 겪습니다.
  - **수정:** `aws_lb` 데이터 소스로 이름을 조회해 대상을 읽습니다. ALB가 교체되면 이 스택을 다시 plan·apply합니다.

## 요구사항 추적
요구사항과 주장 3/3을 추적했고, 충족되지 않은 것은 0건입니다.
- C01: GAP (F03)
- C02: GAP (F01)
- C03: MET (line 13)

## 의도적으로 유지한 선택 (4건, 수정본에서도 그대로)
- line 11 `EvaluateTargetHealth` false: 대상이 하나이고 failover 레코드가 없으므로 헬스 평가로 얻는 것이 없습니다.
- line 11 alias A 레코드: ALB IP가 바뀌어도 자동으로 따라가고, TTL을 관리할 필요가 없습니다.
- line 16 "exactly two additions… nothing changed or destroyed": 공용 스택에 적용할 때 관련 없는 drift를 걸러 주는 게이트입니다.
- line 13 클라이언트별 순차 전환: 단계마다 독립적으로 되돌릴 수 있습니다.

검토가 인용한 설계 라인은 10/12입니다. 인용하지 않은 라인은 4, 7(범위와 현재 상태)입니다.

## 설계 점검
설계 점검 6/6 PASS, 0 FAIL, 0 미결입니다. G02 line 12, G04 line 18, G05 line 13, G06 line 10, G09 line 17, G10이 PASS했습니다.

- **실패한 설계 점검:** 없음
- **설계가 이미 실패한 구현 점검:** 없음
- **미결 설계 점검:** 없음

## 구현 단계 확인 항목
G01, G03, G07, G08은 설계 결함이 아닙니다. 나중에 테스트, 문서, 승인 기록으로 확인할 항목입니다. 각각의 행은 수정본의 검증 표에 넣었습니다.
- G01: provider 버전과 plan 출력
- G03: state 백업
- G07: `dig` 테스트 또는 AWS 문서
- G08: 변경 승인 기록과 CI 실행 기록

## 사용자만 답할 수 있는 질문
1. `vpc-analytics`에 `internal.example` 사설 존이나 포워딩 규칙이 이미 연결돼 있나요?
2. 클라이언트는 `AmazonProvidedDNS`를 쓰나요, 아니면 AD DNS 같은 커스텀 resolver를 쓰나요?
3. `vpc-analytics`에 다른 망이 포워딩하는 Resolver 인바운드 엔드포인트가 있나요?

## 파일
- 보고서: `<scratch>/report.json`
- 수정본 설계: `<scratch>/design-revised.md`

수정본은 원본 18줄을 그대로 두고, 맨 위의 변경 목록과 사전 점검 항목만 추가했습니다.
