# CI 빌드 아티팩트용 오브젝트 스토리지 (수정본)

> 원본: `plan.md`. 이 문서는 리뷰에서 나온 문제를 반영한 수정 설계다. 원본 대비 바뀐 부분은 각 절 끝의 **[변경]** 표시로 적었다.

## 1. 범위
- 단일 AWS 계정에 CI 전용 S3 버킷 `ci-artifacts-prod`를 새로 만든다. 다른 테넌트나 워크로드는 쓰지 않는다.
- 배포 시스템은 별도의 release registry에서만 읽고, 배포 시스템 role은 이 버킷에 접근 권한이 없다.
- **이 버킷은 릴리스 경로 위에 있다.** release job이 이 버킷에서 아티팩트를 읽어 registry로 복사하기 때문이다. 따라서 "이 버킷은 소스 오브 트루스가 아니다"라는 말은 **아티팩트가 registry로 복사되기 전까지는 성립하지 않는다**. 이 설계에서는 그 구간을 명시적으로 관리한다. **[변경]**

## 2. 키 구조
`builds/<commit-sha>/<run-id>-<run-attempt>/<file>`

- `<run-id>-<run-attempt>`는 **실행 1회마다 유일해야** 한다. GitHub Actions처럼 재실행(re-run) 때 run ID를 그대로 쓰는 CI가 많기 때문이다. 키가 run ID만으로 정해지면 재실행이 같은 키에 쓰려다 412로 실패한다. 쓰는 CI 시스템에서 재실행 시 바뀌는 식별자를 반드시 키에 넣는다. **[변경]**

## 3. 쓰기 경로와 덮어쓰기 금지

### 3.1 CI writer role
- `s3:PutObject`, `s3:GetObject`: `arn:aws:s3:::ci-artifacts-prod/builds/*`
- `s3:ListBucket`: 버킷 (조건 `s3:prefix` = `builds/*`) **[변경: prefix 제한]**
- `s3:DeleteObject*`, `s3:PutObjectAcl`, `s3:PutObjectTagging` 등은 부여하지 않는다.

### 3.2 버킷 정책
1. **조건부 쓰기 강제** (원본 유지): `If-None-Match: *` 헤더가 없는 `s3:PutObject`는 Deny한다. `CreateMultipartUpload`, `UploadPart`, `UploadPartCopy`는 `s3:ObjectCreationOperation` 조건으로 제외한다. 단일 파트 PUT과 `CompleteMultipartUpload`는 헤더가 있어야 한다.
2. **TLS 강제**: `aws:SecureTransport = false`인 요청은 모두 Deny한다. **[변경]**
3. **삭제와 설정 변경 제한**: `s3:DeleteObject*`, `s3:PutLifecycleConfiguration`, `s3:PutBucketPolicy`, `s3:DeleteBucket`은 인프라 break-glass role을 뺀 모든 principal에 Deny한다. 그래야 "기존 키는 덮어쓰이거나 지워지지 않는다"는 보장이 CI role의 권한 설정에만 기대지 않는다. 계정 안의 다른 admin role에도 적용된다. **[변경]**
4. Object Ownership은 `BucketOwnerEnforced`(ACL 비활성), 기본 암호화는 SSE-S3, 계정 수준 Public Access Block은 켠다.

### 3.3 업로드 클라이언트 규약 **[변경]**
- 모든 PUT과 CompleteMultipartUpload에 `If-None-Match: *`와 `x-amz-checksum-sha256`을 함께 보낸다. S3가 업로드 무결성을 서버 측에서 검증한다.
- **412 PreconditionFailed 처리**: 첫 요청은 성공했는데 응답만 유실되면 SDK가 자동 재시도하고, 그 재시도가 412를 받는다. 이 경우 `HeadObject`(ChecksumMode=ENABLED)로 SHA-256을 비교한다.
  - 같으면 성공으로 처리한다(멱등).
  - 다르면 빌드를 실패시키고 키 충돌로 알린다. 이 경우는 키 유일성 규칙이 깨졌다는 뜻이다.
- CI는 업로드한 파일마다 `{key, sha256, size}`를 **run 메타데이터(CI 시스템 쪽 저장소, 이 버킷 밖)**에 기록한다. 이 manifest가 "테스트를 통과한 바이트"의 기준값이다.

### 3.4 배포 전 수용 테스트 **[변경]**
스테이징 버킷에 같은 정책을 걸고 아래 표를 자동 테스트로 확인한 뒤 cutover를 시작한다.

| 요청 | 기대 결과 |
|---|---|
| PUT, 헤더 없음 | 403 |
| PUT `If-None-Match: *`, 새 키 | 200 |
| PUT `If-None-Match: *`, 기존 키 | 412 |
| Multipart: Create/UploadPart (헤더 없음) | 200 |
| CompleteMultipartUpload, 헤더 없음 | 403 |
| CompleteMultipartUpload `If-None-Match: *`, 기존 키 | 412 |
| CopyObject로 `builds/` 쓰기 | 403 (CI는 Copy를 쓰지 않음) |
| CI role DeleteObject | 403 |
| HTTP(비 TLS) 요청 | 403 |

## 4. 수명 주기
- `builds/` prefix에 규칙 하나: 생성 30일 후 만료, 미완료 multipart는 1일 후 중단한다(원본 유지).
- 만료는 비동기로 처리된다. 30일이 지나면 언제든 사라질 수 있다고 보고, 그 시점까지 남아 있다고 기대하지 않는다. **[변경]**

## 5. 릴리스 경로 **[변경]**
- **전용 release-reader role**: `s3:GetObject`만, `builds/*` 범위로 준다. CI writer role을 같이 쓰지 않는다.
- 릴리스 대상은 **특정 run(run-id + attempt)**으로 지정한다.
- release job 순서:
  1. **나이 검사**: 대상 run의 아티팩트가 생성된 지 **21일 이하**인지 확인한다. 넘으면 실패시키고 "CI 파이프라인을 전체 재실행(테스트 포함)한 뒤 새 run을 릴리스하라"고 안내한다. 30일 만료까지 9일의 여유를 둔다.
  2. 버킷 객체의 SHA-256이 **CI manifest의 기록값**과 같은지 확인한다.
  3. registry로 복사한다.
  4. registry 쪽 SHA-256이 manifest 값과 같은지 다시 확인한 뒤 릴리스를 완료로 표시한다.
- **금지 사항**: 만료된 run을 "재생성"해서 원래 run 이름으로 릴리스하지 않는다. 빌드가 bit-for-bit 재현된다는 보장이 없으므로, 재실행 결과는 새 run이다. 새 run은 자기 테스트를 통과해야 하고 자기 manifest를 갖는다.
- registry 보존 정책은 이 변경 범위 밖이다. 다만 C02는 그 정책에 의존하므로 의존 관계를 여기 적어 둔다.

## 6. 접근
- 사람은 SSO로 읽기 전용(`GetObject`, `ListBucket`) 권한만 받는다.
- 버킷 정책·수명 주기 변경은 break-glass role로만 하고, CloudTrail로 감사한다.

## 7. 데이터 성격 **[변경]**
- 이 버킷은 **캐시**다. 객체를 잃으면 CI 재실행과 재테스트 비용이 들 뿐 데이터 손실은 아니다. 단, 재실행 결과는 **새 키에 놓인, 바이트가 다를 수 있는 새 아티팩트**다.
- 유일한 예외는 "테스트는 통과했지만 아직 registry로 복사되지 않은 run"이다. 이 구간은 5절의 21일 가드로 관리한다.

## 8. 전환과 롤백 **[변경]**

| 단계 | 기간 | 쓰기 | 읽기(다운스트림 job, release job) | 롤백 방법 |
|---|---|---|---|---|
| P1 | 14일 | 기존 저장소 + 새 버킷 | 기존 저장소 | 쓰기 변수 되돌리기. 새 버킷은 비우고 삭제해도 된다 |
| P2 | 14일 | 기존 저장소 + 새 버킷 | 새 버킷 | 읽기 변수 되돌리기. 이 구간 아티팩트는 기존 저장소에도 모두 있다 |
| P3 | 이후 | 새 버킷만 | 새 버킷 | 두 변수 모두 되돌리기. P3 이후 run은 기존 저장소에 없으므로 재실행해야 한다. 새 버킷은 **삭제하지 않고** 30일 동안 읽기 가능하게 둔다 |

- **이중 쓰기 실패 처리**: 기간 동안 비주 저장소(P1에서는 새 버킷) 쓰기 실패는 빌드를 실패시키지 않고 경고와 메트릭으로 남긴다. 주 저장소 쓰기 실패는 빌드 실패로 처리한다.
- **P1 → P2 진입 조건**: 새 버킷 쓰기 실패율 < 0.1%, 매일 manifest 대조에서 불일치 0건, 3.4절 수용 테스트 통과.
- **P2 → P3 진입 조건**: P2 동안 새 버킷 읽기 관련 장애 0건, release job이 새 버킷에서 정상 릴리스한 기록이 있을 것.
- 기존 저장소의 폐기는 이 변경 범위 밖이다. P3 시작 후 최소 30일은 유지한다.

## 9. 관측
- 메트릭과 알람: 403(정책 거부) 수, 412 수와 그중 "checksum 불일치" 수, 업로드 오류율, 21일 가드에 걸린 릴리스 수, 버킷 크기와 객체 수.
- CloudTrail data event(쓰기)를 켜서 덮어쓰기·삭제 시도를 감사한다.

## 10. 주장 (수정)
- **C01 (수정)**: 이미 쓰인 키는 덮어쓰이거나 삭제되지 않는다. 덮어쓰기는 조건부 쓰기 정책이, 삭제는 정책과 권한이 막고, 예외는 lifecycle 만료뿐이다. 객체를 잃으면 CI 재실행으로 **새 키에 동등한 기능의 아티팩트**를 만들 수 있지만, 같은 바이트이거나 같은 키라는 보장은 없다.
- **C02 (유지 + 전제 명시)**: 배포는 release registry에서만 읽고 lifecycle은 이 버킷의 `builds/`에만 적용되므로, 이 버킷의 만료는 배포된 아티팩트를 지울 수 없다. 이는 (a) registry SHA-256 검증 후에만 릴리스를 완료로 표시하고, (b) registry 보존 정책이 배포 중인 아티팩트를 지우지 않는다는 전제 위에서 성립한다.
- **C03 (신규)**: 릴리스된 아티팩트는 CI에서 테스트한 바로 그 바이트다. release job이 CI manifest의 SHA-256과 대조해 보장한다.
