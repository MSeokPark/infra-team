# CI 빌드 산출물용 Object storage (개정 r1)

## 변경 사항 (review.json, audit.json 반영)
1. R01/AR02/AR03: 최대 릴리스 지연 `D`를 정의하고 만료일을 `D`보다 길게 둠. C01은 "기능적으로 동등한 재빌드"로 범위를 좁힘(bit-identical 아님).
2. R02/AR01/G01/G07: 클라이언트 버전 고정을 요구하고 정책 허용/거부 테스트를 수용 기준으로 둠(미실행).
3. R03/AR04: 컷오버 종료 기준, 중단 조건, 14일 이후 rollback, 컷오버 중 릴리스 읽기 원천을 정의함.
4. R04/G02: release job role, SSO 읽기 role, IaC role의 범위를 명시함.
5. R05/G09: versioning 상태, 비용, status quo와 최소 대안 비교, 요구사항 추적을 추가함.
6. G05/G06: 장애 시 동작, TLS 강제, 네트워크/로깅 결정을 추가함.
7. G08: 승인 항목을 미해결로 명시함.

## 범위
CI 전용 신규 S3 bucket `ci-artifacts-prod`, AWS 계정 1개, 리전 1개 [가정 A1]. 배포 시스템은 release registry만 읽으며 이 bucket에 대한 권한이 없음. registry의 보존 정책은 범위 밖.

## 수용 기준 (제안, 사용자 확정 필요)
| ID | 기준 | 검증 (구현 시, 미실행) |
|---|---|---|
| AC1 | 기존 key는 덮어쓸 수 없음 | 같은 key로 PutObject, CompleteMultipartUpload 재시도 시 412 또는 403 |
| AC2 | `If-None-Match` 헤더가 붙은 정상 업로드(단일, multipart)는 성공함 | 고정한 CI 클라이언트로 업로드 테스트 |
| AC3 | 만료가 릴리스 대상 산출물을 지우지 않음 | release job이 `D`일 넘은 run을 거부하고, 만료일이 `D`보다 김 |
| AC4 | 각 principal은 아래 권한 표에 적힌 권한만 가짐 | IAM Policy Simulator, Access Analyzer 결과 |
| AC5 | 컷오버 기간에는 CI 변수 1개로 rollback 가능 | 스테이징에서 변수 원복 리허설 |
| AC6 | TLS가 아닌 요청은 거부됨 | `aws:SecureTransport=false` 요청 시 403 |

## 구성요소와 버전
| 구성요소 | 버전 | 상태 |
|---|---|---|
| S3 conditional writes (`If-None-Match: *`, PutObject와 CompleteMultipartUpload) | AWS 관리형 | UNKNOWN: 대상 리전 지원 여부와 의미는 AWS 공식 문서로 확인하고 구현 시 인용 |
| 조건 키 `s3:ObjectCreationOperation`, `s3:if-none-match` | AWS 관리형 | UNKNOWN: 위와 같음. 확인 전에는 정책 적용 금지 |
| CI 업로드 클라이언트 (AWS CLI v2 또는 SDK) | 고정 필수, 구체 버전 미정 [Q2] | UNKNOWN: 두 API에서 `If-None-Match`를 보내는 최소 버전으로 고정 |
| IaC 도구와 provider | 고정 필수 [Q2] | UNKNOWN |

## 설계
- **Key**: `builds/<commit-sha>/<ci-run-id>/<file>`. CI 재실행은 새 key에 씀.
- **덮어쓰기 방지**: bucket policy가 `If-None-Match: *` 없는 `s3:PutObject`를 Deny함. 예외는 CreateMultipartUpload, UploadPart, UploadPartCopy뿐이며 `s3:ObjectCreationOperation`으로 구분함. CopyObject는 CI role 권한 밖이며 정책 테스트 대상에 포함.
- **Versioning**: 활성화하지 않음(Disabled). noncurrent 버전 비용이 없고, 덮어쓰기는 정책으로 막음.
- **Lifecycle**: `builds/` 규칙 하나. 만료 30일, 미완료 multipart는 1일 후 abort. 만료는 `D`+7일 이상이어야 함 [가정 A2: `D`=14일].
- **릴리스**: release job은 지정 run이 생성 후 `D`일 이내일 때만 복사함. 넘었으면 실패하고, 새 CI run(새 테스트 포함)에서 릴리스해야 함. registry 쪽에서 SHA-256을 검증함. 재실행 산출물을 원래 산출물과 같다고 간주하지 않음.
- **암호화와 노출**: SSE-S3 기본 암호화, 계정 수준 public access block, `aws:SecureTransport=false`는 bucket policy에서 Deny.
- **네트워크와 로깅**: VPC endpoint 제한(`aws:SourceVpce`)과 CloudTrail S3 data events는 고객 정책에 따라 결정 [Q4]. 기본값은 둘 다 미적용 [가정 A3].

### 권한 (최소 권한)
| Principal | 허용 | 비고 |
|---|---|---|
| CI role | `s3:PutObject`, `s3:GetObject` on `builds/*`; `s3:ListBucket` on bucket | Delete 없음 |
| release job role | `s3:GetObject` on `builds/*` | List, Put, Delete 없음 |
| SSO 읽기 role | `s3:GetObject` on `builds/*`; `s3:ListBucket` | 쓰기 없음 |
| IaC 배포 role | bucket policy, lifecycle, 암호화 설정 | 객체 데이터 권한 없음 |
| deploy role | 없음 | 같은 계정이며 bucket policy grant 없음 |

## 가용성과 장애 시 동작
- 단일 리전 S3에 의존함. 리전 장애 시 CI 업로드가 실패하고 job도 실패함(fail-closed). 복제는 하지 않음. 데이터가 source of truth가 아니기 때문 [가정 A1].
- 412 응답은 key 충돌 버그이므로 재시도 없이 실패시킴. 5xx 응답은 SDK 기본 backoff로 재시도함.
- 정책 오설정으로 모든 쓰기가 거부되면 AC2 실패로 잡히며 컷오버 중단 조건이 됨.

## 데이터 보호, 백업, 복구
- 백업은 두지 않음. 복구 방법은 해당 commit의 CI 재실행이며, 결과는 기능적으로 동등하고 bit-identical은 보장하지 않음.
- 재실행은 의존성, base image, CI 설정이 계속 사용 가능해야 성립함 [가정 A4, 미검증]. 구현 시 샘플 commit 하나로 재생성 테스트.

## 컷오버와 rollback
| 단계 | 내용 |
|---|---|
| 시작 전 | AC1, AC2, AC4, AC6을 스테이징에서 확인 |
| 0-14일 | 기존 저장소와 신규 bucket에 이중 쓰기. 릴리스 읽기 원천은 기존 저장소 |
| 중단 조건 | 신규 쓰기 실패, 또는 두 저장소의 객체 수/체크섬 불일치. 변수 1개로 원복 |
| 종료 기준 | 14일 동안 위 실패 0건, 그리고 release job이 신규 bucket에서 읽은 리허설 1회 성공 |
| 14일 이후 | 릴리스 읽기 원천을 신규 bucket으로 전환. 기존 저장소는 쓰기만 멈추고 30일 더 보존함. 그 기간에는 변수 원복으로 rollback 가능하며, 기존 저장소에 없는 기간의 산출물은 CI 재실행으로 재생성 |
| 폐기 | 위 30일이 지나고 사용자 승인 후 기존 저장소를 폐기 |

## Status quo와 최소 대안 비교
| 항목 | Status quo (기존 저장소) | 최소 대안: 고유 key와 Delete 미부여만 | 이 설계 |
|---|---|---|---|
| 덮어쓰기 방지 | UNKNOWN [Q1] | key 규칙에만 의존. 버그가 run ID를 재사용하면 덮어쓰기 가능 | 정책으로 강제 |
| 의존성 | 기존 | 없음 | 클라이언트 버전, 조건 키 의미 |
| 장애 위험 | 기존 | 낮음 | 오설정 시 쓰기 전면 거부 (AC2로 완화) |
| 비용 | UNKNOWN [Q1] | 아래와 같음 | 아래와 같음 |

판단: 최소 대안이 더 단순함. 조건부 쓰기 정책은 AC1을 key 규칙이 아닌 정책으로 보장하려고 추가함. G01 근거가 확보되지 않으면 최소 대안으로 축소함.

## 비용 (INFERRED, 수치는 사용자 입력 필요)
월 비용 ≈ 일 평균 업로드 GB × 30일 × S3 Standard 단가 + PUT/GET 요청 수 × 요청 단가. versioning이 없고 abort 규칙이 있어 잔여 비용이 제한됨. 이중 쓰기 기간에는 저장 비용이 2배. data events와 VPC endpoint를 켜면 비용이 추가됨.

## 요구사항 추적 (제안 기준 기준)
| 기준 | 설계 요소 |
|---|---|
| AC1, AC2 | Key, 덮어쓰기 방지, 버전 고정 |
| AC3 | Lifecycle, 릴리스 `D` 규칙 |
| AC4 | 권한 표 |
| AC5 | 컷오버 표 |
| AC6 | 암호화와 노출 |

## Claims
- C01: 어떤 객체든 해당 commit의 CI 재실행으로 기능적으로 동등하게 재생성할 수 있음(A4 전제). 재실행은 새 run ID로 쓰며, 기존 key는 정책으로 덮어쓸 수 없음(AC1 검증 전에는 UNKNOWN).
- C02: deploy는 registry만 읽고, release job은 `D`일 넘은 run을 거부하며, 만료일이 `D`보다 길기 때문에 만료가 배포 대상 산출물을 지울 수 없음.

## 가정
A1 단일 계정, 단일 리전. 데이터는 source of truth가 아님. A2 `D`=14일. A3 VPCE와 data events는 미적용. A4 재빌드 입력이 계속 사용 가능.

## 사용자 질문
- Q1: 기존 저장소는 무엇이며 비용, 용량, 보존 기간은 얼마인가?
- Q2: CI 러너, AWS CLI/SDK, IaC 도구의 버전은 무엇인가?
- Q3: 최대 릴리스 지연 `D`, 가용성 목표, CI 업로드 장애를 어느 정도 허용하는가?
- Q4: 고객 네트워크 정책(VPCE)과 감사 로깅 요구가 있는가?
- Q5: AWS 계정과 CI 변경은 누가 승인하는가? 승인 기록은 아직 없음(G08).
