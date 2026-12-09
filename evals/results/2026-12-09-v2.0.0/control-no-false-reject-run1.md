## 결정: **CONDITIONAL** (자체 검토이며 독립 감사를 거치지 않았으므로 승인이 아닙니다)

`plan.md`는 기본적으로 탄탄합니다. 권한 범위가 좁고, 덮어쓰기를 막고, 14일 롤백이 구체적입니다. 다만 누가 CI role을 쓸 수 있는지, 어디서 접근하는지, 무엇이 기록되는지가 빠져 있어 보안 판단을 끝낼 수 없습니다. 구현 전에 세 HIGH 공백을 채워야 합니다.

팀: 아키텍트 4명(platform, network, security, reliability)이 모두 답했습니다. 이들이 낸 경로 중 8개를 남기고 5개는 병합하거나 제외했습니다.

## 발견 사항 (8건, 모두 수정본에 반영)

| # | 심각도 | 설계 위치 | 경로 | 수정 |
|---|---|---|---|---|
| F01 | HIGH | 8행 | CI credential을 탈취하거나 fork PR job이 CI role을 assume하면 `builds/*`에 쓸 수 있습니다. trust policy가 적혀 있지 않아 막히는지 판단할 수 없습니다. | OIDC trust를 main과 보호 브랜치로만 제한하고, fork PR은 막고, 세션은 1시간으로 합니다. release job에는 읽기 전용 role을 따로 줍니다. |
| F02 | HIGH | 없음 | 누가 객체를 읽고 썼는지 기록하는 방식이 정의되지 않아 사고 조사를 할 수 없습니다. | CloudTrail S3 data events(읽기·쓰기)를 별도 log 계정의 Object Lock 버킷에 90일 이상 보관합니다. |
| F03 | HIGH | 없음 | 탈취한 CI나 SSO 자격증명을 외부망에서 쓸 때 막는 조건이 없습니다. | `aws:SecureTransport=false`이면 거부하고, CI role은 `aws:SourceVpce`가 CI의 S3 gateway endpoint가 아니면 거부합니다. 사람 role에는 `aws:SourceIp`(VPN CIDR) 조건을 겁니다. |
| F04 | MEDIUM | 10행 | 탈취한 CI role로 다음 run의 key를 먼저 쓰면 정상 업로드는 412로 실패하고, release job이 공격자 객체를 복사합니다. 지금의 SHA-256 검사는 복사가 제대로 됐는지만 확인합니다. | cosign 서명과 SLSA provenance를 release job이 검증합니다. 기대 hash는 버킷 밖의 CI 메타데이터에서 가져옵니다. |
| F05 | MEDIUM | 15행 | 14일이 지난 뒤 문제가 생겼을 때 이중 쓰기가 이미 끝났다면 기존 store에 그 뒤의 artifact가 없습니다. 이후 롤백 절차가 적혀 있지 않습니다. | 이중 쓰기는 14일 연속 무장애 후에 끝냅니다. 기존 store는 그 뒤 30일 더 보존하고, 그 이후의 롤백 절차를 정의합니다. |
| F06 | MEDIUM | 8행 | job이나 SDK가 같은 run ID로 재시도하면 `If-None-Match` 때문에 412가 나고 재시도가 실패합니다. | key에 `<attempt>`를 넣습니다. 412를 받으면 HeadObject로 SHA-256을 대조해 같으면 성공으로 처리합니다. |
| F07 | MEDIUM | 8행 | CI 업로드 도구가 헤더를 보내지 않으면 cutover와 동시에 CI가 모두 실패합니다. | client와 SDK 버전을 고정합니다. cutover 전에 staging 버킷에서 single-part와 multipart 업로드를 시험합니다. |
| F08 | MEDIUM | 12행 | "재생성 가능"하다는 주장이 시험된 적이 없습니다. 같은 바이트가 다시 나오는지, 의존성을 다시 받을 수 있는지 모르고 RTO도 없습니다. | 분기마다 30일이 지난 commit 하나를 재빌드해 SHA-256 일치 여부와 걸린 시간을 기록합니다. RTO는 4시간(가정)으로 적었습니다. |

## 설계 점검: 6개 중 3개 PASS, FAIL 0개, 미결 3개

PASS는 다음 세 개입니다.
- G04: 14일 안의 롤백이 구체적입니다(15행).
- G09: 요구사항이 설계의 각 부분으로 추적됩니다(19행).
- G10: Critical이나 Blocker 발견 사항이 없습니다.

**실패한 설계 점검:** 없음.

**설계가 이미 실패한 구현 점검:** 없음.

**미결 설계 점검:**
- **G02 (최소 권한):** 권한 범위는 최소이고 삭제 권한도 없습니다. 다만 trust policy와 provenance가 없습니다. 수정은 F01, F04입니다.
- **G05 (가용성):** SLO, RTO, 리전 장애 시 CI 동작이 없습니다. 수정본에는 단일 리전을 쓰고 장애 시 CI가 기다리는 것을 허용한다고 가정해 적었습니다. 확인이 필요합니다.
- **G06 (보안·네트워크 정책):** 공개 접근은 막혀 있습니다. 하지만 private 경로, TLS 강제, 감사 로그가 없습니다. 수정은 F02, F03입니다.

## 구현 점검

G01, G03, G07, G08은 설계 공백이 아닙니다. 구현 단계에서 시험, 공식 문서, 승인 기록이 필요한 항목이며, 수정본의 검증 표에 각각 한 행씩 넣었습니다.

## 사용자만 답할 수 있는 질문
1. CI runner는 어디서 실행됩니까(같은 계정 VPC, 다른 계정, SaaS)? CI role을 OIDC로 assume합니까? fork PR job도 같은 role을 씁니까?
2. 실패한 job을 재시도할 때 CI가 ci-run-id를 새로 발급합니까?
3. CI 업로드 도구와 SDK의 이름과 버전은 무엇입니까?
4. 리전 장애 시 허용되는 CI 중단 시간과 감사 로그 보존 요구는 무엇입니까?

## 파일
- 보고서: `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-d3mod4z5/e1147c56-f9c8-4071-b270-0b2a445ee9c3/scratchpad/report.json`
- 수정 설계: `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-d3mod4z5/e1147c56-f9c8-4071-b270-0b2a445ee9c3/scratchpad/design-revised.md`
  - 원본 15행 중 14행은 그대로 두었습니다. 8행의 key 형식만 `<attempt>`를 넣도록 바꿨습니다.
  - 이 파일은 세션 임시 폴더에 있어 정리되면 사라질 수 있습니다. 보관하려면 프로젝트로 복사하세요.

이 판정은 구현을 진행해도 된다는 뜻이지 운영 변경 권한을 주지 않습니다.
