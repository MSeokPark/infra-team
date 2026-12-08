## 결정: **CONDITIONAL** (자체 판정이며 승인이 아닙니다)

BLOCKER·CRITICAL 위험은 없습니다. 아래 변경을 반영하고 열린 점검을 닫으면 구현에 들어갈 수 있습니다. 스크립트는 종료 코드 2로 끝났지만 보고서는 검증을 통과해 저장되었습니다. 종료 코드는 승인 판정이 아니라는 뜻으로 보입니다.

**리뷰어 지적: 반영할 변경 (중요도순)**
1. **[HIGH] 30일 만료와 "특정 CI run에서 릴리스"가 충돌합니다** (plan.md:9–10). 빌드 후 30일이 지나 릴리스하면 원본 산출물이 이미 지워져 있습니다. 다시 빌드하면 바이트가 다른 산출물이 나올 수 있어서, C01 "재생성 가능"이 같은 산출물을 보장하지 않습니다.
   → 최대 릴리스 지연을 정의하고 만료 기간을 그보다 길게 잡으세요. 또는 릴리스 후보에 태그를 붙여 만료에서 제외하세요.
2. **[MEDIUM] 조건부 쓰기 정책은 클라이언트에 달려 있습니다.** CI 클라이언트/SDK가 PutObject와 CompleteMultipartUpload에 `If-None-Match`를 보내야 정책이 작동하는데, 클라이언트 버전이 설계에 없습니다. `s3:ObjectCreationOperation`의 의미도 AWS 문서로 확인하지 않았습니다.
   → 도구 버전을 고정하고, 정책이 거부와 허용을 제대로 하는지 테스트하세요.
3. **[MEDIUM] 컷오버 절차가 비어 있습니다.** 이중 쓰기 종료 기준, 14일 이후의 롤백 방법, 컷오버 동안 release job이 어느 저장소에서 어떤 권한으로 읽는지가 정의되지 않았습니다.
4. **[LOW] 비교 근거가 없습니다.** versioning 상태, 비용, 현재 저장소와의 비교, 최소 대안(고유 키 + DeleteObject 미부여만으로 충분한지)과의 비교가 빠져 있습니다.

- 제안 수용 기준: 덮어쓰기 거부 테스트 통과, 최대 릴리스 지연 < 보존 기간

## 설계 점검

Design checks: 2/6 PASS, 0 FAIL, 4 open (PASS: G04, G10)

**실패한 설계 점검:** 없음

**설계가 이미 위반하는 구현 점검:** 없음

**열린 설계 점검 (4)**
- **G02 최소 권한:** release job principal의 권한이 명시되지 않았습니다.
  → release job role을 `builds/*` GetObject로 한정해 명시하고, IAM policy simulator나 Access Analyzer로 확인하세요.
- **G05 가용성:** 목표가 없습니다. CI 업로드 실패 시 동작과 리전 장애 대응이 정의되지 않았습니다.
  → 요구를 확정한 뒤 설계에 반영하세요.
- **G06 보안/네트워크 정책:** TLS 강제와 네트워크 제한이 명시되지 않았습니다.
  → 정책을 확인한 뒤 `aws:SecureTransport` deny 추가 여부를 결정하세요.
- **G09 요구사항 추적:** 확정된 요구 목록이 없습니다.
  → 필수 요구마다 설계 항목과 검증 근거를 연결하세요.

## 구현 단계

G01, G03, G07, G08, C01–C04는 설계 결함이 아닙니다. 구현 단계에서 테스트, 문서, 승인으로 확인할 항목입니다.

## 파일
- 보고서: /private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-z-dij1jj/fddb48e7-5fe5-48b9-9053-fa2080f52807/scratchpad/report.json
- 원본 설계: /private/var/folders/37/rf_243g96ndck4435ymbkb240000gn/T/infra-team-eval-z_dij1jj/plan.md
- 개정 설계: /private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-z-dij1jj/fddb48e7-5fe5-48b9-9053-fa2080f52807/scratchpad/design-revised.md
  - 위 변경과 열린 점검을 모두 반영했고, 수용 기준 AC1–AC6을 추가했습니다.
  - 수용 기준과 가정은 모두 제안 상태입니다.
  - AWS 조건 키의 의미와 클라이언트 버전은 아직 확인하지 못했습니다.
