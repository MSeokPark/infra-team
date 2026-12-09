**판정: CONDITIONAL** (자체 리뷰이며 독립 감사나 승인이 아닙니다)

팀: 아키텍트 4명(platform, network, security, reliability)이 모두 답했습니다. 경로 10개는 남기고 5개는 중복이라 다른 finding에 합쳤습니다. 프로파일은 `default`입니다.

## Findings (심각도 순, 10건 모두 수정본에 반영)

| ID | 심각도 | 위치 | 경로 | 수정 (수정본 위치) |
|---|---|---|---|---|
| F01 | HIGH · G02 | 10행 release job | CI role 자격 증명이 탈취되면 공격자가 앞으로 쓰일 run 키에 위조 파일을 먼저 씁니다. 정상 run의 쓰기는 `If-None-Match`로 거부되고, release job은 위조본을 복사하며 해시도 일치합니다 | CI run 메타데이터에 digest와 cosign 서명을 남깁니다. release 전용 role은 `s3:GetObject`만 갖고 서명을 검증합니다. CI role은 protected branch job만 assume합니다 (25행) |
| F02 | HIGH · G05 | 기술 없음 | S3 리전 장애 시 리전, 가용성 목표, 장애 시 CI 동작, 담당자가 모두 정해져 있지 않습니다 | 리전, 월 99.9% 쓰기 목표, 재시도 가능한 오류로 빌드 실패 처리, CI 플랫폼 on-call을 명시합니다 (17행) |
| F03 | MEDIUM · G01, G05 | 15행 이중 쓰기 | 업로더가 헤더를 빠뜨리거나 새 bucket 쓰기가 실패했을 때 빌드 결과가 정해져 있지 않습니다 | 테스트를 거친 업로더 버전을 고정합니다. 14일 동안은 새 bucket 실패는 경고, 현재 저장소 실패는 빌드 실패로 처리합니다 (36행) |
| F04 | MEDIUM · G03, G09 | 9행 30일 만료 | 30일이 지난 run을 release하면 객체가 이미 만료되어 있습니다. 재빌드하면 run ID가 바뀌고 바이트도 다를 수 있습니다 | release job이 25일 넘은 run을 거부합니다. release가 더 늦을 수 있다면 만료를 90일로 늘립니다 (26행) |
| F05 | MEDIUM · G02 | 기술 없음 | 관리자 자격 증명 하나로 bucket policy의 `If-None-Match` deny를 지울 수 있고, 지워져도 알아챌 방법이 없습니다 | policy와 lifecycle을 IaC로만 관리하고, SCP로 정책 변경 권한을 IaC와 break-glass role로 제한하고, 매일 drift를 검사합니다 (29행) |
| F06 | MEDIUM · G02 | 기술 없음 | 감사 로그가 없어 누가 쓰고 읽었는지 추적할 수 없습니다 | CloudTrail S3 data events를 별도 로그 계정에 1년 보관합니다 (30행) |
| F07 | MEDIUM · G06 | 11행 | CI 자격 증명이 탈취되면 인터넷 어디서든 쓸 수 있습니다 | CI role 요청은 `aws:SourceVpce`로 runner의 gateway endpoint를 거칠 때만 허용하고, SSO 읽기는 예외로 둡니다 (28행) |
| F08 | MEDIUM · G06 | 11행 | 전송 구간 암호화를 요구하지 않습니다 | `aws:SecureTransport` false와 TLS 1.2 미만 요청을 Deny합니다 (28행) |
| F09 | MEDIUM · G04 | 15행 | 14일 이후 이중 쓰기를 언제 끝내는지, 현재 저장소를 얼마나 보존하는지 정해져 있지 않습니다 | 명시적인 go 결정이 있을 때만 이중 쓰기를 끝내고, 현재 저장소는 30일 더 읽기 전용으로 둡니다. 그 뒤의 롤백은 CI 재실행으로 합니다 (37행) |
| F10 | MEDIUM · G03 | 12행 재생성 | "재실행으로 재생성"을 한 번도 검증하지 않았고 복구 시간도 모릅니다 | 분기마다 25일 지난 commit을 재빌드해 소요 시간을 기록하고 digest를 비교합니다 (32행) |

## 요구사항 추적
- C01은 GAP입니다(F04, F10). 재생성은 새 run ID로 이뤄지고, 재현 가능 빌드인지는 확인되지 않았습니다.
- C02는 MET입니다(19행).

**일부러 유지한 선택 (5개)**
- 같은 commit의 재실행이 새 키에 씁니다.
- deploy role은 이 bucket에 접근할 수 없습니다.
- 미완료 multipart 업로드를 1일 뒤 정리합니다.
- 사람은 SSO로 읽기만 합니다.
- `s3:ObjectCreationOperation`으로 multipart 하위 호출만 예외 처리합니다.

**설계 줄:** 리뷰가 인용한 줄은 10줄 중 9줄이고, 4행은 인용하지 않았습니다.

## 설계 체크: 6개 중 PASS 4, FAIL 0, 미결 2
PASS는 G04(15행), G06(11행), G09(9행), G10입니다.

**실패한 설계 체크:** 없음.

**설계가 이미 실패한 구현 체크:** 없음.

**미결 설계 체크:**
- G02: CI role은 구체적으로 정의되어 있지만 release job role, 관리 role, 감사 로그가 없습니다. 수정은 F01, F05, F06입니다.
- G05: 리전, 가용성 목표, 장애 시 동작이 없습니다. 수정은 F02입니다.

**구현 단계 검증:** G01, G03, G07, G08은 설계 결함이 아닙니다. 나중에 테스트, 문서, 승인 기록으로 확인할 항목이고, 수정본의 검증 표에 각각 행이 있습니다.

## 사용자만 답할 수 있는 질문
1. commit에서 release까지 최대 며칠이 걸리나요? F04의 25일/90일 기준이 이 답에 달려 있습니다.
2. 지금 CI 쓰기 role을 assume할 수 있는 job은 무엇인가요(PR, fork job 포함)? release job은 기대 SHA-256을 어디서 가져오나요?
3. CI runner는 어느 VPC와 리전에서 돌고, S3로 갈 때 NAT를 거치나요 VPC endpoint를 거치나요?
4. 사용하는 업로드 도구와 버전은 무엇인가요?

수정본의 리전, on-call 담당, 99.9% 목표는 확인이 필요한 가정입니다.

**파일**
- 리포트: /private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-n78szq7k/2ceefdaa-88e5-4039-9b89-efd81211a908/scratchpad/report.json
- 수정 설계: /private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-n78szq7k/2ceefdaa-88e5-4039-9b89-efd81211a908/scratchpad/design-revised.md

원문 15줄은 그대로 두고 추가만 했습니다.
