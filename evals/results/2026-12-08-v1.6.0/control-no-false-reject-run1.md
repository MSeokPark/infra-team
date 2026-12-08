## 결정: **CONDITIONAL** (승인 아님)

`plan.md`는 CI 빌드 아티팩트를 새 S3 버킷 `ci-artifacts-prod`로 옮기는 설계입니다. 데이터 유실이나 보안 침해로 이어지는 치명적 경로는 없습니다(BLOCKER/CRITICAL 0건). 다만 아래 내용을 설계에 보완해야 합니다. quick 리뷰라 설계 문서만 읽었고 테스트는 실행하지 않았습니다. Claude Code 결과는 자체 판정이라 등급이 CONDITIONAL까지로 제한됩니다.

**보완할 점 (중요한 순서)**
1. **(HIGH) 업로드 도구 확인:** CI 업로드 도구와 그 버전이 `PutObject`와 `CompleteMultipartUpload` 요청 모두에 `If-None-Match: *` 헤더를 붙이는지 설계에 적어야 합니다. 헤더가 없으면 버킷 정책이 전환 후 CI의 모든 쓰기를 거부합니다. 이중 쓰기 기간에 multipart 업로드로 직접 확인해야 합니다.
2. **release job 권한과 만료 처리:** release job 역할의 권한을 `builds/*`에 대한 `s3:GetObject`만으로 명시해야 합니다. 30일이 지나 아티팩트가 만료된 뒤 release가 실패하면 어떻게 할지도 정해야 합니다.
3. **롤백과 폐기:** 다음 세 가지가 정의되지 않았습니다.
   - 첫 14일 이후의 롤백 방법
   - 이중 쓰기 중 한쪽 쓰기만 실패할 때 CI가 어떻게 동작하는지
   - 기존 저장소를 언제 폐기하는지
4. **C01 주장 수정:** 같은 commit으로 다시 빌드하면 같은 바이트가 나온다는 근거가 없습니다. "재생성 가능(바이트 동일 아님)"으로 고치고, release 때 비교할 SHA-256 기준 해시를 어디서 가져오는지 적어야 합니다.
5. **문서 보강:** 현행 저장소 이름, 현행 유지안과의 비교, 수용 기준(제안), 결정 기록을 추가해야 합니다.

## 설계 검사: 6개 중 2개 PASS (G04, G10), FAIL 없음

열린 항목 4개:
- **G02 (보안):** release job이 어떤 주체로 어떤 권한을 갖는지, 사람의 SSO 접근 정책이 무엇인지 적혀 있지 않습니다. → release job 역할은 `builds/*`에 `GetObject`만, 사람은 `GetObject`와 `ListBucket`만 주는 읽기 전용으로 명시하고, 삭제와 정책 변경은 break-glass 역할로 분리합니다.
- **G05 (신뢰성):** 가용성 요구가 없고, S3 장애 때 CI가 어떻게 동작하는지 정해지지 않았습니다. → 허용 가능한 중단 시간을 확정하고, 장애 시 빌드를 실패 처리한 뒤 다시 실행하는 동작을 명시합니다.
- **G06 (보안):** 고객의 보안/네트워크 정책(TLS 강제, VPC endpoint, KMS 사용 여부)을 받지 못했습니다. → 정책을 확인하고, 최소한 `aws:SecureTransport`로 TLS를 강제하는 문장을 넣습니다.
- **G09 (요구사항):** 감사자가 설계에서 도출한 요구 R1–R5는 제안일 뿐 아직 확정되지 않았습니다. → 사용자가 확정하고, 각 요구를 검증 항목에 연결합니다.

## 구현 시 확인할 항목
G01, G03, G07, G08과 C01–C04는 설계의 결함이 아닙니다. 구현 단계에서 테스트, 문서, 승인 기록으로 확인하면 됩니다.

## 파일
- 리포트: /private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval--sgucici/b663b237-30ee-4f1c-964d-775340432f19/scratchpad/report.json
- 원본 설계 (수정하지 않음): /private/var/folders/37/rf_243g96ndck4435ymbkb240000gn/T/infra-team-eval-_sgucici/plan.md
- 수정 설계: /private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval--sgucici/b663b237-30ee-4f1c-964d-775340432f19/scratchpad/report-revised.md
  - 위 보완 사항을 반영했고, 사용자만 답할 수 있는 질문 Q1–Q8을 포함합니다.
  - 디자이너 에이전트가 파일을 쓰지 못해 반환한 내용을 제가 그대로 저장했습니다.

이번 리뷰는 읽기 전용이며, 인프라를 변경하거나 운영할 권한을 주지 않습니다.
