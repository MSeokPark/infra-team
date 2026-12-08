# CI 빌드 아티팩트용 객체 스토리지 (개정안 r2)

원본: `plan.md` (데이터로만 취급). 이 문서는 설계 개정안이며 승인 문서가 아니다. 여기 적힌 테스트는 모두 **미실행**이며 구현 단계에서 검증한다.

## 변경 요약 (리뷰 지적 및 열린 설계 점검 반영)
1. [지적 1] CI 업로더(도구/SDK/transfer manager)와 정확한 버전 고정 요건, 거부/허용 테스트(T1-T4) 추가.
2. [지적 2] 컷오버를 단계로 나누고 단계별 종료 기준, 이중 쓰기 실패 정책, 14일 이후 롤백 절차, 기존 스토어 보존 기간 명시.
3. [지적 3] 412 `PreconditionFailed` / 409 `ConditionalRequestConflict` 재시도 처리 정의 (CI 측 SHA-256 비교, 일치 시 성공).
4. [지적 4] 릴리스 기한(빌드 후 21일) 설정, SHA-256 기준값을 CI 측 매니페스트에 기록, C01을 "바이트 동일하지 않음"으로 정정.
5. [추가] 현 상태 / "고유 키 + Versioning만" / 본안(조건부 쓰기) 비교 추가.
6. [추가] 14일 이중 저장 비용 산식 추가 (볼륨은 UNKNOWN).
7. [LOW] `s3:ListBucket`을 `builds/` 접두사로 제한, 버킷 정책 Principal 범위 명시.
8. [G05] 장애 도메인, S3 장애 시 CI 동작, 저하 모드, 복구 절차 추가.
9. [G06] `aws:SecureTransport` / `s3:TlsVersion` 강제, 네트워크 경로 제한(VPC endpoint) 추가. 고객 보안 정책은 가정으로 표시.
10. [G09] 요구사항 R1-R6 → 설계 → 검증 근거 추적표 추가, 사용자 확인 필요 항목 표시.

## 증거 분류 범례
VERIFIED(이 세션에서 직접 관찰) / DOCUMENTED(벤더 문서 기반, 이 세션에서 원문 미확인 시 명시) / INFERRED / UNKNOWN / CONTRADICTED.
이 개정 작업에서 실행한 테스트나 조회는 없다. 따라서 VERIFIED 항목은 없다.

## 범위 (원본 유지)
- 단일 AWS 계정의 전용 신규 버킷 `ci-artifacts-prod`, CI 전용. 다른 테넌트 없음.
- 릴리스된 아티팩트는 여기 저장하지 않는다. 배포 시스템은 별도 release registry만 읽고 이 버킷 접근 권한이 없다.
- 리전: UNKNOWN (사용자 확인 Q1).

## 요구사항 (원본에서 도출한 가정, 사용자 확인 필요)
| ID | 요구사항 (가정) | 상태 |
|---|---|---|
| R1 | 기존 키를 절대 덮어쓰지 않는다 (불변성) | 가정, 확인 필요 |
| R2 | 빌드 아티팩트는 30일 후 자동 만료, 미완료 multipart는 1일 후 정리 | 가정, 확인 필요 |
| R3 | 릴리스 시 무결성(SHA-256) 검증 후 registry로 복사 | 가정, 확인 필요 |
| R4 | 최소 권한, 암호화, 공개 차단, 전송 구간 TLS | 가정, 확인 필요 |
| R5 | 서비스 중단 없는 컷오버와 롤백 가능 | 가정, 확인 필요 |
| R6 | 가용성: 업로드 성공률 목표 및 S3 장애 시 허용 동작 | **신규, 원본에 없음. 목표 수치 UNKNOWN (Q2)** |

## 대안 비교
| 항목 | 현 상태 (기존 스토어) | 대안 A: 고유 키 + Versioning만 | 본안 B: 고유 키 + 조건부 쓰기 정책 |
|---|---|---|---|
| 덮어쓰기 방지 | UNKNOWN (기존 스토어 사양 미제공) | 방지 안 함. 덮어쓰면 이전 버전이 noncurrent로 남아 복구 가능 | 서버 측 거부 (412). 덮어쓰기 자체가 발생하지 않음 |
| 업로더 의존성 | 해당 없음 | 없음 (모든 SDK 호환) | 업로더가 `If-None-Match: *`를 PutObject와 CompleteMultipartUpload에 보내야 함 (지적 1) |
| 추가 비용 | 기존 | noncurrent 버전 저장 비용 + `NoncurrentVersionExpiration` 규칙 필요 | 없음 (412 응답 요청 비용만) |
| 운영 복잡도 | 기존 | 낮음. 단, 덮어쓰기 탐지는 사후 | 중간. 412/409 재시도 로직 필요 |
| 정책 오설정 위험 | - | 낮음 | 정책이 업로드 전체를 막을 수 있음 → T1-T4로 검증 |

결정(제안, 승인 아님): **B 채택.** 키에 `<ci-run-id>`가 포함되어 정상 경로에서는 덮어쓰기가 없으므로 B의 정책은 오류/악성 덮어쓰기에 대한 방어선이다. **폴백:** 고정한 업로더 버전에서 T1-T4가 PASS하지 않으면 A로 전환 (Versioning 활성화 + noncurrent 7일 만료, 버킷 정책에서 조건부 쓰기 Deny 제거). 둘을 동시에 쓰는 안은 비용만 늘리므로 제외. (INFERRED)

## 설계

### 1. 구성 요소와 버전
| 구성 요소 | 값 | 증거 |
|---|---|---|
| 버킷 | `ci-artifacts-prod`, S3 Standard, Versioning 비활성 (본안 B) | 설계 결정 |
| CI 업로더 | **정확한 버전 고정 필수.** 후보: AWS CLI v2 `aws s3api put-object --if-none-match '*'` 및 `create-multipart-upload`/`upload-part`/`complete-multipart-upload --if-none-match '*'` 조합, 또는 동등한 SDK 직접 호출. 고정값 형식: `aws-cli/2.X.Y` (정확한 패치 버전) 또는 `boto3==X.Y.Z` + `botocore==X.Y.Z` | 버전 UNKNOWN. 어떤 버전이 두 API 모두에서 헤더를 보내는지 이 세션에서 미확인 → T1-T4로 확정 |
| 고수준 전송 도구 | `aws s3 cp` / boto3 `upload_file`(s3transfer) 등 transfer manager는 **CompleteMultipartUpload에 `If-None-Match` 전달 여부가 UNKNOWN** → 고정 버전에서 T2가 PASS하지 않으면 사용 금지, s3api 하위 호출로 대체 | UNKNOWN |
| 버전 고정 위치 | CI 러너 이미지 태그(다이제스트 고정) 또는 lock 파일. 업그레이드 시 T1-T4 재실행이 머지 조건 | 설계 결정 |
| 업로드 체크섬 | 업로드 시 `--checksum-algorithm SHA256` (전송 무결성) + 사용자 메타데이터 `x-amz-meta-sha256=<전체 파일 SHA-256>` | multipart의 S3 SHA256 체크섬은 파트 합성값(composite)일 수 있어 전체 파일 해시와 다름 (DOCUMENTED, 원문 미확인) → 비교 기준은 메타데이터 및 CI 매니페스트 사용 |

### 2. 쓰기 경로와 IAM (최소 권한)
- CI 역할 `ci-artifacts-writer` (이름은 가정) identity policy:
  - `s3:PutObject`, `s3:GetObject` on `arn:aws:s3:::ci-artifacts-prod/builds/*`
  - `s3:AbortMultipartUpload` on `arn:aws:s3:::ci-artifacts-prod/builds/*` (실패한 multipart 즉시 정리용. 생략 시 lifecycle 1일 규칙에 의존. 포함 여부 Q5)
  - `s3:ListBucket` on `arn:aws:s3:::ci-artifacts-prod`, 조건 `StringLike s3:prefix = builds/*` **[LOW 지적 반영]**
  - `s3:DeleteObject`, `s3:PutObjectAcl`, `s3:PutBucket*` 없음.
- 키: `builds/<commit-sha>/<ci-run-id>/<file>` (원본 유지).

### 3. 버킷 정책 (Principal 범위 명시)
모든 Deny는 `"Principal": "*"`로 계정 내 모든 주체(관리자 포함)에 적용한다. 허용은 identity policy로만 부여하고 버킷 정책에는 Allow를 두지 않는다.

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "DenyNonTLS",
      "Effect": "Deny", "Principal": "*", "Action": "s3:*",
      "Resource": ["arn:aws:s3:::ci-artifacts-prod", "arn:aws:s3:::ci-artifacts-prod/*"],
      "Condition": { "Bool": { "aws:SecureTransport": "false" } }
    },
    {
      "Sid": "DenyOldTLS",
      "Effect": "Deny", "Principal": "*", "Action": "s3:*",
      "Resource": ["arn:aws:s3:::ci-artifacts-prod", "arn:aws:s3:::ci-artifacts-prod/*"],
      "Condition": { "NumericLessThan": { "s3:TlsVersion": "1.2" } }
    },
    {
      "Sid": "RequireIfNoneMatchOnObjectCreation",
      "Effect": "Deny", "Principal": "*", "Action": "s3:PutObject",
      "Resource": "arn:aws:s3:::ci-artifacts-prod/*",
      "Condition": {
        "Null": { "s3:if-none-match": "true" },
        "Bool": { "s3:ObjectCreationOperation": "true" }
      }
    },
    {
      "Sid": "DenyWritesOutsideCIRole",
      "Effect": "Deny", "Principal": "*",
      "Action": ["s3:PutObject", "s3:DeleteObject", "s3:AbortMultipartUpload"],
      "Resource": "arn:aws:s3:::ci-artifacts-prod/*",
      "Condition": { "ArnNotEquals": { "aws:PrincipalArn": "arn:aws:iam::<ACCOUNT_ID>:role/ci-artifacts-writer" } }
    },
    {
      "Sid": "DenyCIWritesOutsideNetworkPath",
      "Effect": "Deny", "Principal": "*", "Action": "s3:PutObject",
      "Resource": "arn:aws:s3:::ci-artifacts-prod/*",
      "Condition": {
        "ArnEquals": { "aws:PrincipalArn": "arn:aws:iam::<ACCOUNT_ID>:role/ci-artifacts-writer" },
        "StringNotEquals": { "aws:SourceVpce": "<VPCE_ID>" }
      }
    }
  ]
}
```
- `RequireIfNoneMatchOnObjectCreation`: `s3:ObjectCreationOperation`이 PutObject/CopyObject/CompleteMultipartUpload에서 true, CreateMultipartUpload/UploadPart/UploadPartCopy에서 false로 평가된다는 것은 AWS 예시 기반(DOCUMENTED, 이 세션에서 원문 미확인). 실제 동작은 T1-T4로 확정.
- `DenyWritesOutsideCIRole`은 lifecycle 만료(S3 서비스 수행)에는 영향이 없다고 판단(INFERRED, C02 검증 시 확인). 버킷 정리/삭제용 break-glass 역할이 필요하면 예외 ARN 추가 (Q6).
- `DenyCIWritesOutsideNetworkPath`는 CI 러너가 AWS VPC 내부에 있을 때만 적용. SaaS 러너면 `aws:SourceIp` 허용 목록으로 대체하거나 생략 (Q3).

### 4. 보안 및 네트워크 정책 [G06]
- **가정 A1: 고객의 보안/네트워크 정책 문서가 제공되지 않았다.** 아래는 일반적 기준이며 고객 정책과의 일치 여부는 사용자 확인 필요 (Q3).
- 전송 구간: `aws:SecureTransport=false` 거부, TLS 1.2 미만 거부.
- 네트워크 경로: CI 러너 → S3 Gateway VPC endpoint `<VPCE_ID>` (endpoint 정책도 `ci-artifacts-prod`로 제한). 인간 읽기 접근(SSO)은 경로 제한 없음 (가정, Q3).
- 저장 암호화: SSE-S3 기본 암호화 (원본 유지). SSE-KMS 요구 여부 UNKNOWN (Q3).
- 계정 수준 public access block 활성 (원본 유지), 버킷 수준 Object Ownership `BucketOwnerEnforced`(ACL 비활성).
- 인간 접근: SSO 읽기 전용 (`s3:GetObject`, prefix 제한 `s3:ListBucket`).

### 5. 412 / 409 재시도 처리 [지적 3]
업로드 전에 CI가 파일 SHA-256을 계산해 매니페스트에 기록한다(6절). 업로드 응답별 처리:

| 응답 | 의미 | 처리 |
|---|---|---|
| 2xx | 생성 성공 | 성공 |
| 412 `PreconditionFailed` | 같은 키가 이미 존재 (이전 시도가 실제로는 성공했을 수 있음) | `HeadObject`로 `x-amz-meta-sha256` 조회 → 로컬 해시와 **일치하면 성공으로 처리**, 불일치하면 **즉시 실패**(재시도 금지, 경보: 키 충돌/무결성 이상) |
| 409 `ConditionalRequestConflict` | 동일 키에 대한 동시 조건부 쓰기 충돌 | 지수 백오프로 재시도 (최대 3회, 가정). 재시도 결과가 412면 위 412 처리 |
| 5xx / 503 SlowDown / 네트워크 오류 | 일시 장애 | SDK standard retry 모드, 최대 시도 5회(가정). 소진 시 7절 장애 처리 |
| 403 | 정책 거부 | 재시도 금지, 실패. 헤더 누락이면 업로더 버전/설정 결함 |

multipart의 경우 412는 CompleteMultipartUpload에서 발생하며, 이때 업로드 ID는 `AbortMultipartUpload`로 정리(권한 없으면 lifecycle 1일).

### 6. 릴리스와 해시 기준값 [지적 4]
- **해시 기준값(source of truth): CI 측 매니페스트.** 각 CI run은 `<file>, size, sha256, commit-sha, ci-run-id`를 CI 시스템의 run 메타데이터(빌드 로그/아티팩트 레코드)에 기록하고, 같은 내용을 `builds/<commit-sha>/<ci-run-id>/manifest.json`으로도 업로드한다. 릴리스 검증은 CI 시스템 쪽 레코드를 기준으로 하고 버킷 안의 manifest나 메타데이터는 기준으로 쓰지 않는다(버킷 내용만으로 자기 검증하지 않기 위함).
- 릴리스 작업: 지정 run의 아티팩트를 읽음 → 로컬 SHA-256 계산 → CI 레코드와 비교 → registry로 복사 → registry에서 다시 SHA-256 검증 → 완료 표시.
- **릴리스 기한: 빌드 후 21일 이내** (30일 만료 전 9일 여유, 가정, Q4). 기한 초과 또는 만료된 run은 릴리스 불가. 이 경우 커밋을 재빌드해 **새 run ID와 새 해시**로 릴리스한다. 이전 run의 해시를 새 산출물에 재사용하지 않는다.
- 릴리스 작업은 run 생성 시각을 확인하고 21일 초과 시 거부한다 (T8).

### 7. 가용성, 장애 도메인, 저하 모드, 복구 [G05]
- **가정 A2: 가용성 요구사항이 제공되지 않았다 (R6, Q2).** 아래는 기본 제안.
- 장애 도메인:
  | 도메인 | 영향 | 탐지 |
  |---|---|---|
  | S3 리전 장애/성능 저하 | 업로드/다운로드 실패 | 업로드 실패율 지표, AWS Health |
  | IAM/STS 장애 또는 역할 오설정 | 403/자격증명 실패 | 403 비율 지표 |
  | 버킷 정책 오설정 (예: 조건부 쓰기 Deny가 정상 업로드 차단) | 전체 업로드 403 | 정책 변경 후 T1-T4 스모크 테스트 |
  | VPC endpoint/러너 네트워크 | 타임아웃 | 연결 오류 지표 |
  | 업로더 버전 변경 | 헤더 누락 → 403 | 이미지 고정 + T1-T4 게이트 |
- CI 동작 (S3 장애 시): 5절 재시도 소진 후 업로드 단계 **실패**, run 상태는 "infra failure"로 구분 표시. 아티팩트 없이 성공 처리하지 않는다. 동일 커밋 재실행은 새 run ID를 쓰므로 안전.
- 저하 모드:
  - 컷오버 1단계(8절): 기존 스토어가 primary이므로 새 버킷 장애는 CI에 영향 없음 (경고만).
  - 컷오버 후: 대체 스토어 없음. 아티팩트 업로드가 필요한 파이프라인은 실패하고, 업로드 불필요한 단계(테스트 등)는 계속 진행 가능하도록 업로드를 별도 단계로 분리 (INFERRED, CI 구조 UNKNOWN).
  - 다중 리전 복제(CRR)는 데이터가 재생성 가능하므로 채택하지 않음 (비용 대비 효용 낮음, 가정. R6 목표가 높으면 재검토).
- 복구: S3 복구 후 실패 run을 재실행. 미완료 multipart는 lifecycle 1일 규칙이 정리. 정책 오설정이면 직전 버킷 정책 JSON(IaC 버전 관리)으로 되돌림.

### 8. 데이터 보호, 백업, 복원
- 버킷 데이터는 재생성 가능하며 source of truth가 아니다 (원본). 따라서 백업 없음.
- 단, 재생성은 **바이트 동일하지 않을 수 있다** (C01 정정). 릴리스된 산출물의 보존은 registry 책임(범위 밖).
- 복원 = 해당 커밋 CI 재실행 → 새 run ID, 새 해시.
- Lifecycle: `builds/` 접두사 30일 만료, 미완료 multipart 1일 중단 (원본 유지).

## 컷오버와 롤백 [지적 2, G05]
| 단계 | 기간 | 쓰기 | 읽기 | CI 실패 조건 |
|---|---|---|---|---|
| P1 이중 쓰기 | 0-14일 | 기존(primary) + 신규(secondary) | 기존 | 기존 스토어 쓰기 실패 시만 실패. 신규 버킷 실패는 경고+지표, CI 통과 |
| P2 신규 primary | 15-44일 | 신규(primary) + 기존(secondary, best-effort) | 신규 | 신규 버킷 쓰기 실패 시 실패. 기존 실패는 경고 |
| P3 기존 쓰기 중단 | 45일- | 신규만 | 신규 | 신규 실패 시 실패 |

- **P1 → P2 종료 기준 (모두 충족):** T1-T8 PASS 기록, 14일 연속 신규 버킷 쓰기 성공률 ≥ 99.9%(가정, Q2), 일일 표본 비교에서 양쪽 SHA-256 불일치 0건, 릴리스 작업이 신규 버킷에서 최소 1회 스테이징 릴리스 성공.
- **P2 → P3 종료 기준:** 30일 연속(= lifecycle 기간) 신규 primary 운영 중 인프라 원인 실패율이 기존 스토어 기준선 이하 (기준선 UNKNOWN, Q2), 미해결 롤백 사유 없음.
- **롤백 절차:**
  - P1 중: CI 변수 1개 되돌림 (원본과 동일). 기존 스토어에 모든 아티팩트 존재.
  - P2 중 (14일 이후): CI 변수를 P1 값으로 되돌림. P2 기간 기존 스토어 쓰기는 best-effort였으므로 누락 가능 → 롤백 직후 지난 30일 이내 run 중 기존 스토어 누락분을 신규 버킷에서 기존 스토어로 복사(백필, 해시 비교 포함). 복사 실패분은 해당 커밋 재실행.
  - P3 이후: 기존 스토어에 데이터가 없으므로 롤백 = 기존 스토어 쓰기 재활성화 + 최근 30일 백필. 기존 스토어 해체 전까지만 가능.
- **기존 스토어 보존:** P3 시작 후 최소 30일 읽기 전용 유지. 해체(삭제)는 별도 사용자 결정 (Q7). 신규 버킷 폐기(롤백 확정 시): 비우고 삭제, 다른 시스템 영향 없음 (원본).

## 비용 [추가 지적]
일일 업로드량 V(GB/day), 일일 객체 수 N은 **UNKNOWN** (Q1). 리전 단가도 미확인이며 아래 단가는 us-east-1 S3 Standard 공시가 기준 근사치(DOCUMENTED, 이 세션에서 미확인, 구현 전 AWS Pricing으로 재확인).
- 신규 버킷 정상 상태 저장: 약 30·V GB 보관 → 월 ≈ 30·V × $0.023.
- P1 14일 이중 저장의 **추가** 비용(신규 버킷 측): 누적 평균 약 7·V GB × 0.5개월 × $0.023 ≈ 0.08·V 달러 + PUT 요청 ≈ 14·N × $0.005/1000.
- P2 30일 기존 스토어 best-effort 쓰기: 기존 스토어 단가 UNKNOWN.
- 예: V = 50 GB/day면 P1 추가 저장비 약 $4, 정상 상태 월 약 $35 (계산 예시일 뿐, 실제 값 아님).
- 대안 A 선택 시 noncurrent 버전 비용 추가 (덮어쓰기 빈도에 비례, 정상 경로 0에 가까움, INFERRED).

## 요구사항 추적 [G09]
| 요구 | 설계 위치 | 검증 근거 (구현 시) | 사용자 확인 |
|---|---|---|---|
| R1 덮어쓰기 금지 | 설계 1, 3, 5 | T1, T2, T3, T4, T5 | 필요 |
| R2 30일 만료 | 설계 8 | G-list C02, lifecycle 설정 조회 | 필요 (기간) |
| R3 릴리스 무결성 | 설계 6 | T6, T7, T8 | 필요 (21일 기한) |
| R4 최소 권한/보안 | 설계 2, 3, 4 | T9, T10, T11 | 필요 (고객 정책 A1) |
| R5 컷오버/롤백 | 컷오버 절 | T12 (롤백 리허설) | 필요 |
| R6 가용성 | 설계 7 | 업로드 성공률 지표, T13 | **필요 (수치 없음)** |

## 구현 시 테스트 (모두 미실행)
- T1: 고정 업로더로 헤더 없는 단일 PutObject → 403 (거부).
- T2: 헤더 없는 CompleteMultipartUpload → 403. CreateMultipartUpload/UploadPart(헤더 없음) → 허용.
- T3: `If-None-Match: *` 단일 PutObject 신규 키 → 200, 같은 키 재시도 → 412.
- T4: `If-None-Match: *` multipart 전체 흐름 신규 키 → 200, 같은 키 재완료 → 412.
- T5: 412 처리 — 동일 내용이면 성공, 다른 내용이면 실패. 409 재현 시 재시도 동작.
- T6: 릴리스 해시 일치/불일치 판정이 CI 레코드 기준인지.
- T7: registry 측 SHA-256 재검증.
- T8: 21일 초과 run 릴리스 거부.
- T9: HTTP(비TLS) 요청 거부, TLS 1.1 이하 거부.
- T10: CI 역할 외 주체의 PutObject 거부, `builds/` 외 접두사 ListBucket 거부.
- T11: VPC endpoint 외 경로 CI 쓰기 거부 (해당 시).
- T12: P2 롤백 리허설 (변수 되돌림 + 백필 + 해시 비교).
- T13: S3 접근 차단 모의 시 CI가 "infra failure"로 실패하는지.
- 스크립트 지정 후속 검증 항목 (설계 결함 아님, 구현 시 검증): **G01, G03, G07, G08, C01, C02, C03**.

## 주장 (개정)
- C01 (정정): 모든 객체는 해당 커밋의 CI 재실행으로 **기능적으로 동등하게** 재생성할 수 있으나 **바이트 동일은 보장하지 않는다**. 재실행은 새 run ID 아래 쓰며 기존 키는 덮어쓰지 않는다. 재생성 산출물은 새 해시를 가진다. (INFERRED, 빌드 재현성 UNKNOWN)
- C02 (유지): 만료는 배포된 아티팩트를 제거할 수 없다. 배포는 registry만 읽고 lifecycle 규칙은 이 버킷의 `builds/`에만 적용된다. 단, 릴리스 전 만료로 릴리스 불가가 될 수 있으며 이는 6절 기한으로 관리. (DOCUMENTED-원본 주장, 구현 시 검증)

## 가정
- A1 고객 보안/네트워크 정책 미제공 (4절 기준은 일반 제안).
- A2 가용성 요구 미제공 (7절, 99.9% 등 수치는 가정).
- A3 CI 러너가 AWS VPC 내부에서 실행 (VPC endpoint 제한 전제).
- A4 R1-R5는 원본에서 도출.
- A5 재시도 횟수, 21일 기한, 종료 기준 수치는 제안값.

## 사용자만 답할 수 있는 질문
- Q1 리전, 일일 업로드량(GB)과 객체 수, 기존 스토어 종류와 단가.
- Q2 가용성 목표(업로드 성공률, 허용 중단 시간), 기존 스토어 실패율 기준선.
- Q3 고객 보안/네트워크 정책: TLS 최소 버전, SSE-KMS 요구, CI 러너 위치(VPC/SaaS), 허용 네트워크 경로.
- Q4 릴리스 기한 21일 수용 여부, 또는 30일 만료 기간 변경 여부.
- Q5 CI 역할에 `s3:AbortMultipartUpload` 부여 여부.
- Q6 버킷 정리/break-glass 관리자 역할 필요 여부와 ARN.
- Q7 기존 스토어 해체 시점과 승인자.
- Q8 현재 CI가 쓰는 업로더(도구, 버전)와 transfer manager 사용 여부.
