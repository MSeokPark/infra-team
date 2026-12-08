# CI 빌드 아티팩트용 오브젝트 스토리지 (개정안)

> plan.md를 platform / network / security / reliability 관점에서 검토한 뒤 고친 설계입니다. 바뀐 항목에는 **[개정]** 표시를 달았습니다.

## 범위
- 새 전용 S3 버킷 `ci-artifacts-prod`를 한 AWS 계정 안에 만듭니다. CI 시스템만 사용하고, 다른 테넌트나 워크로드는 이 버킷을 쓰지 않습니다.
- 릴리스된 아티팩트는 여기에 저장하지 않습니다. 배포 시스템은 별도의 릴리스 레지스트리에서만 읽고, 배포 role은 이 버킷에 접근할 수 없습니다.
- **[개정]** 버킷, CI 러너, 릴리스 레지스트리의 리전을 명시합니다. 셋 다 같은 리전에 두는 것이 원칙입니다.
- **[개정]** CI가 AWS 밖(SaaS 러너)에서 실행된다면 그 사실과 인터넷 경로를 이 문서에 적습니다.

## 버킷 기본 설정 [개정]
- 계정 수준 Public Access Block을 켭니다.
- Object Ownership은 `BucketOwnerEnforced`로 둡니다. ACL은 사용하지 않습니다.
- Versioning은 **비활성**으로 명시합니다. 나중에 켜게 되면 `NoncurrentVersionExpiration`(예: 1일) 규칙을 함께 추가해야 합니다.
- 기본 암호화는 SSE-S3입니다. 데이터는 재생성할 수 있고 비밀 정보가 아니므로 KMS를 쓰지 않습니다.

## 쓰기 경로와 키 설계
- **[개정] role 분리**
  - 신뢰 빌드용 `ci-trusted-writer`: 보호 브랜치 / main 빌드용입니다. `builds/trusted/*`에만 씁니다.
  - 비신뢰 빌드용 `ci-untrusted-writer`: fork PR 등 신뢰할 수 없는 빌드용입니다. `builds/untrusted/*`에만 씁니다.
  - 두 role 모두 `s3:PutObject`와 자기 prefix의 `s3:GetObject`만 가집니다.
  - `s3:ListBucket`은 `s3:prefix` 조건으로 자기 prefix로 제한합니다.
  - 두 role 모두 `s3:DeleteObject` 권한이 없습니다.
- **[개정] run 경로 고정**
  - CI의 OIDC 세션 태그(예: `run_id`)를 써서 쓰기 Resource를 `builds/<tier>/*/${aws:PrincipalTag/run_id}-*/*`로 제한합니다.
  - 이렇게 하면 한 job이 다른 run의 키를 먼저 차지할(squatting) 수 없습니다.
- **조건부 쓰기** (기존 설계 유지, AWS 예시와 같음)
  - 버킷 정책이 `s3:PutObject`를 Deny합니다. 조건은 `s3:if-none-match`가 Null이고 `s3:ObjectCreationOperation`이 true인 경우입니다.
  - 그 결과 단일 PUT과 `CompleteMultipartUpload`에는 `If-None-Match: *`가 필요합니다.
  - CreateMultipartUpload, UploadPart, UploadPartCopy는 이 조건에서 제외됩니다.
  - CopyObject도 같은 Deny가 적용되므로 덮어쓰기 우회 경로가 아닙니다.
- **[개정] 키 형식**
  - 형식: `builds/<tier>/<commit-sha>/<ci-run-id>-<run-attempt>/<file>`
  - GitHub Actions 같은 CI는 재실행해도 run ID가 그대로입니다. 그래서 attempt 번호를 키에 넣어, 재실행이 412로 실패하지 않게 합니다.
- **[개정] 업로드 도구**
  - 사용할 업로더와 버전을 정합니다.
  - 단일 업로드와 멀티파트 업로드 모두 `If-None-Match: *`를 보내는지 컷오버 전 CI 테스트로 검증합니다.
- **[개정] 재시도 규칙**
  - 412 PreconditionFailed를 받으면 HEAD로 기존 객체의 `x-amz-checksum-sha256`을 확인합니다. 업로드하려던 값과 같으면 성공으로 처리하고, 다르면 실패로 처리합니다.
  - 409 ConditionalRequestConflict는 백오프 후 재시도합니다.

## 무결성과 출처 증명 [개정]
- 업로드할 때는 `x-amz-checksum-sha256`을 지정해서, 전송 중 무결성을 S3가 검증하게 합니다.
- 신뢰 빌드는 빌드 단계에서 아티팩트마다 SHA-256 매니페스트와 서명된 provenance를 만듭니다(Sigstore/cosign, SLSA provenance). 이것들은 CI writer role이 쓸 수 없는 별도 저장소에 기록합니다.
- 릴리스 job은 레지스트리 사본의 SHA-256을 **서명된 빌드 시점 해시**와 대조합니다. 일치하고 서명 검증까지 통과해야 릴리스를 완료합니다.
- 레지스트리에서 사본의 해시를 다시 계산해 비교하는 것만으로는 충분하지 않습니다. 그 비교는 복사가 정확했다는 것만 보여 줄 뿐입니다.
- 릴리스 job은 `builds/trusted/*`에서만 읽습니다.

## 네트워크 [개정]
- **S3 Gateway Endpoint**
  - CI 서브넷 라우트 테이블에 연결합니다. 비용이 없고, NAT 처리 요금이 사라집니다.
  - 엔드포인트 정책은 이 버킷과 CI에 꼭 필요한 버킷으로 좁힙니다.
- **TLS 강제**
  - 버킷 정책에서 `aws:SecureTransport = false`인 모든 `s3:*` 요청을 Deny합니다.
  - `s3:TlsVersion < 1.2`인 요청도 Deny합니다.
- **출발지 제한**
  - CI writer role(`aws:PrincipalArn`)의 요청이 지정된 엔드포인트를 거치지 않으면(`aws:SourceVpce` 불일치) Deny합니다.
  - 사람의 SSO 읽기는 이 조건에서 제외합니다.
  - CI가 AWS 밖에서 실행되는 경우에는 이 항목 대신 OIDC trust 조건(repo, branch)으로 제한합니다.

## 접근과 감사 [개정]
- 사람은 SSO로 읽기 전용 접근만 합니다(기존 설계 유지).
- 버킷 정책으로 다음을 Deny합니다: `s3:DeleteObject`, `s3:PutBucketPolicy`, `s3:DeleteBucketPolicy`, `s3:PutLifecycleConfiguration`.
  - break-glass role 하나는 예외로 둡니다. 예외를 두지 않으면 버킷을 관리할 수 없게 됩니다.
  - lifecycle 만료는 버킷 정책의 영향을 받지 않으므로 그대로 동작합니다.
- CloudTrail S3 data event(쓰기, 삭제)를 켭니다. 로그는 별도 로그 계정의 버킷에 보관합니다.

## Lifecycle
- `builds/` prefix에 대해 30일 후 만료하고, 미완료 멀티파트 업로드는 1일 후 중단합니다(기존 설계 유지).
- **[개정]** 만료는 비동기로 처리되고 UTC 자정 기준으로 반올림됩니다. 그래서 릴리스 대상은 **25일 이내** run으로 제한합니다.
- **[개정]** 릴리스 시 원본이 없으면(404) fail-closed로 중단합니다.
- **[개정]** 만료된 run을 릴리스하려면 새로 재빌드하고, 재빌드 결과를 다시 검증(QA)한 다음에만 릴리스합니다. 재빌드한 아티팩트는 새 아티팩트로 취급합니다.

## 데이터
- 버킷의 모든 내용은 커밋에 대해 CI를 다시 돌려 **재빌드**할 수 있습니다. 진실 원천(source of truth)은 여기에 두지 않습니다.
- **[개정]** 재빌드한 결과가 비트 단위로 같다는 보장은 없습니다.
- 재현성을 높이려면 lockfile, 베이스 이미지 digest, `SOURCE_DATE_EPOCH`를 고정합니다. 이것은 권장 사항이며 전제 조건은 아닙니다.

## 컷오버와 롤백 [개정]
- **이중 쓰기 기간 (14일)**
  - CI는 기존 저장소와 새 버킷 양쪽에 씁니다.
  - 양쪽 쓰기 모두 필수입니다. 한쪽이라도 실패하면 job을 실패로 처리합니다.
  - 매일 양쪽 저장소의 키 목록과 체크섬을 대조해 리포트를 만듭니다.
  - 이 기간 동안 릴리스 job은 **기존 저장소**에서 읽습니다. 새 버킷 읽기 경로는 별도 플래그로 검증합니다.
- **기존 저장소 보존**
  - 기존 저장소의 보존 기간은 이중 쓰기 기간 + 30일 이상으로 확인하고, 이 문서에 기록합니다.
- **롤백**
  - 14일 이내라면 CI 변수 하나를 되돌리면 롤백됩니다. 그 기간의 아티팩트는 기존 저장소에 모두 있습니다.
  - 14일 이후에는 새 버킷에만 있는 아티팩트가 생깁니다. 이 경우 25일 이내 run의 아티팩트를 기존 저장소로 역복사한 뒤 변수를 되돌립니다.
  - 버킷은 역복사가 끝나고, 진행 중인 릴리스가 없음을 확인한 뒤에만 비우고 삭제합니다.

## 주장 (개정)
- **C01:** 어떤 객체든 커밋에 대해 CI를 다시 돌려 재빌드할 수 있습니다.
  - 재빌드는 새 run ID 또는 새 attempt 번호로 새 키에 기록됩니다.
  - CI role은 기존 키를 덮어쓰거나 삭제할 수 없습니다.
  - 그 밖의 주체는 break-glass role을 빼고 삭제와 정책 변경이 Deny됩니다.
  - 재빌드 결과가 비트 단위로 같다는 보장은 없습니다.
- **C02:** 만료로 배포된 아티팩트가 지워질 수는 없습니다.
  - 배포는 릴리스 레지스트리에서만 읽고, lifecycle 규칙은 이 버킷의 `builds/` prefix에만 적용되기 때문입니다.
  - 이 주장은 레지스트리 보존 정책에 의존합니다(이번 변경 범위 밖).
- **C03 (신규):** 릴리스된 아티팩트는 신뢰 빌드가 만든 원본과 바이트 단위로 같습니다. 서명된 빌드 시점 해시와 대조해 검증합니다.
