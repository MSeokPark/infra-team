## 결정: **CONDITIONAL**

**CONDITIONAL**(self-review, 독립 감사를 거치지 않았으며 승인이 아님)

**팀:** 아키텍트 4명(platform, network, security, reliability)이 모두 응답했습니다. 이들이 추적한 경로 중 12개를 채택했고 3개는 제외했습니다.

## 발견사항 (12건, 모든 인용은 설계 원문과 대조 완료)

12건 모두 개정 문서에 반영했습니다. 개정본은 원본 15줄을 그대로 유지하고 필요한 내용만 추가했습니다. 괄호 안 값은 제가 가정해 넣은 것이라 확인이 필요합니다.

| # | 심각도 | 위치 | 경로 | 수정 (개정본 줄) |
|---|---|---|---|---|
| F01 | HIGH GAP [G05] | 언급 없음 | 리전 S3나 endpoint 장애로 CI 업로드가 실패하면 빌드와 릴리스가 멈춥니다. 가용성 목표, RTO, on-call 담당이 설계에 없습니다. | 단일 리전 운영 수용을 명시하고, CI 쓰기 RTO(4시간)와 on-call 담당을 정합니다 (20행) |
| F02 | HIGH GAP [G02] | 언급 없음 | CI 역할이나 SSO 사용자가 객체를 읽고 써도 감사 기록이 남지 않아 사후 추적이 불가능합니다. | CloudTrail S3 data events(읽기·쓰기)를 별도 로깅 계정으로 보내고 365일 보존합니다 (33행) |
| F03 | MEDIUM GAP [G06] | 언급 없음 | TLS 강제 거부, VPC endpoint, 출발지 제한이 없어 네트워크 노출 수준을 판단할 수 없습니다. | `aws:SecureTransport=false`와 TLS 1.2 미만을 Deny하고, CI 쓰기는 `aws:SourceVpce`가 지정 endpoint일 때만 허용합니다 (32행) |
| F04 | MEDIUM GAP [G04] | 15행 | 20일차에 문제를 발견하면 이미 이중 쓰기가 끝난 상태이고, 기존 저장소 보존과 롤백 방법이 정해져 있지 않습니다. | 14일차 go/no-go 기준을 두고, 기존 저장소를 30일 더 read-only로 유지합니다 (41행) |
| F05 | MEDIUM GAP [G04] | 15행 | 이중 쓰기 중 새 bucket이 403이나 5xx를 반환할 때 CI job을 실패시킬지 정해져 있지 않습니다. | 새 bucket 실패는 job을 막지 않고 알람만 보냅니다. job 성공 여부는 기존 저장소 쓰기로 판단합니다 (40행) |
| F06 | MEDIUM GAP [G09, G03] | 9행 | 31일 지난 run을 릴리스하려 하면 객체가 이미 만료되었습니다. 재실행하면 run ID가 바뀌고 해시가 달라질 수 있어 릴리스를 끝낼 수 없습니다. | 25일보다 오래된 run은 릴리스를 거부합니다 (29행) |
| F07 | MEDIUM GAP [G09] | 8행 | 첫 PUT이 성공했는데 응답이 timeout되면 SDK가 재시도하고 412를 받습니다. 처리 방식이 없어 정상 빌드가 실패로 기록됩니다. | 412를 받으면 HeadObject로 SHA-256을 비교해, 같으면 성공, 다르면 빌드 실패와 알람으로 처리합니다 (24행) |
| F08 | MEDIUM GAP [G02] | 10행 | 탈취된 CI 역할로 다음 run의 key를 먼저 쓰면 정상 PUT은 412를 받고, 릴리스는 심어진 객체를 검증한 뒤 통과시킵니다. | 기대 SHA-256을 객체가 아니라 CI가 서명한 provenance attestation에서 가져옵니다 (26행) |
| F09 | MEDIUM GAP [G02] | 8행 | CI 역할의 trust policy가 없어 fork나 PR job이 이 역할을 assume할 수 있습니다. | OIDC trust를 지정 repo와 보호 브랜치로 제한하고 세션은 1시간으로 둡니다 (25행) |
| F10 | MEDIUM GAP [G02] | 8행 | 관리자가 bucket policy를 바꾸면 conditional-write Deny가 빠지면서 덮어쓰기 방지가 소리 없이 사라집니다. | SCP로 policy와 lifecycle 변경을 지정 관리 역할에만 허용하고, 변경할 때마다 EventBridge 알람을 보냅니다 (34행) |
| F11 | MEDIUM GAP [G02, G06] | 10행 | release job이 어떤 역할로 bucket을 읽는지 정해져 있지 않아 CI 쓰기 역할을 재사용할 수 있습니다. | `builds/*`에 `s3:GetObject`만 가진 별도 release 역할을 둡니다 (30행) |
| F12 | MEDIUM GAP [G01] | 언급 없음 | policy, lifecycle, CI 변수를 적용하는 순서와 도구, drift 감지 방법이 없습니다. | IaC로 관리해 CI 변수 변경 전에 적용하고, drift를 매일 검사합니다 (35행) |

제외한 경로 3개 중 network의 LOW 2건은 각각 F03과 F01에 합쳤습니다. 나머지 1건은 network가 egress 경로를 HIGH로 평가한 것입니다. IAM과 public access block이 이미 접근을 통제하고 있어 출발지 제한은 세부 사항으로 보고, F03의 MEDIUM으로 낮췄습니다.

## 요구사항 추적과 의도적으로 유지한 선택

- **요구사항과 주장:** 2개 중 2개를 추적했고, 미충족은 0개입니다.
  - C01은 GAP입니다. 재생성 가능하다는 주장은 빌드가 재현 가능하고 릴리스 지연이 30일 안이라는 전제가 있어야 성립합니다(F06).
  - C02는 MET입니다(19행).
- **위험해 보이지만 요구사항상 맞는 선택 4개 (개정본에서 그대로 유지):**
  - 12행 "No source of truth": 모든 데이터를 재생성할 수 있으므로 versioning이나 백업이 필요 없습니다.
  - 5행: deploy 역할이 이 bucket에 접근할 수 없어서, bucket이 탈취되거나 장애가 나도 배포 경로로 이어지지 않습니다.
  - 11행: 사람 계정에는 SSO read-only 권한만 있어 쓰기 경로가 없습니다.
  - 9행: 미완료 multipart upload를 1일 후 정리하므로 정책 예외인 multipart 조각에 비용이 쌓이지 않습니다.
- **검토한 설계 줄:** 10줄 중 9줄을 인용했고, 4행은 인용하지 않았습니다.

## 설계 체크

설계 체크 6개 중 3개 PASS, FAIL 0개, 미결 3개입니다(PASS: G04 15행, G09 8행, G10).

**실패한 설계 체크:** 없음

**설계가 이미 실패하는 구현 체크:** 없음

**미결 설계 체크:**
- **G02:** IAM 범위는 구체적이지만 감사 로깅과 역할 trust가 없습니다. 수정은 F02, F09입니다.
- **G05:** 가용성 목표가 없습니다. 수정은 F01입니다.
- **G06:** 적용할 고객 네트워크 정책이 주어지지 않았고, TLS 강제와 출발지 제한도 없습니다. 수정은 F03입니다.

## 구현 단계 검증

G01, G03, G07, G08은 설계 결함이 아닙니다. 구현할 때 테스트, 공식 문서, 승인 기록으로 확인할 항목이며, 개정 문서의 Verification 표에 각각 행이 있습니다. 예를 들어 G01은 `s3:ObjectCreationOperation` 예외를 둔 conditional-write 정책이 실제로 기대대로 동작하는지 테스트 bucket에서 확인하는 항목입니다.

## 사용자만 답할 수 있는 질문

1. 빌드가 bit 단위로 재현 가능한가요? 빌드에서 릴리스까지 최대 며칠까지 허용되나요?
2. CI runner는 어느 VPC나 계정에서 실행되나요? 출발지 네트워크 제한이나 따라야 할 고객 보안 정책이 있나요?
3. 이 bucket에 장애가 났을 때 CI가 요구하는 가용성이나 RTO는 얼마이고, on-call 담당은 누구인가요?

## 파일

- 리포트: `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval--q0qayib/44f3dcfe-2493-4885-879a-8a238f0238a4/scratchpad/report.json`
- 개정 설계: `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval--q0qayib/44f3dcfe-2493-4885-879a-8a238f0238a4/scratchpad/design-revised.md`

두 파일 모두 임시 scratchpad 폴더에 있어 정리 작업이나 재부팅 때 지워질 수 있으니, 보관하려면 프로젝트 쪽으로 옮겨 두세요.
