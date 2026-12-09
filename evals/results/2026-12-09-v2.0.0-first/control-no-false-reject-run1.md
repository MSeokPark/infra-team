**REJECT** (자체 리뷰이며 독립 감사나 승인이 아닙니다). 원본 `plan.md`대로는 구현할 수 없습니다. 이 판정은 원본 기준이고, 수정본은 8개 finding을 모두 반영했지만 아직 재검토하지 않았습니다.

**팀:** 아키텍트 5명(platform, network, security, reliability, storage)이 모두 응답했습니다. 이들이 추적한 경로 중 8개를 finding으로 남기고 4개는 다른 finding에 합치거나 제외했습니다. 프로필은 `default`이고, 저장소 설계이므로 `--with storage`를 추가했습니다.

## Findings (심각한 순서, 8건 모두 수정본에 반영)

1. **F01 HIGH BREACH [G02]**, `plan.md:8` "so an existing key can never be overwritten" (security)
   - 경로: 계정 안에서 `s3:DeleteObject` 권한을 가진 주체가 키를 지웁니다. 그 뒤 같은 키에 `If-None-Match: *`로 다시 씁니다. versioning이 없으므로 원래 artifact가 조용히 바뀌고, release job은 바뀐 파일을 복사합니다. "덮어쓸 수 없다"는 보장이 "지우고 다시 쓰기"는 막지 못합니다.
   - 수정: versioning과 Object Lock governance 30일을 켭니다. CI role이 아닌 `aws:PrincipalArn`의 Put·Delete를 Deny합니다. CloudTrail S3 data events를 1년 보존합니다.
2. **F02 HIGH GAP [G02]**, 설계에 기술 없음 (security, principal)
   - 경로: PR이나 fork job이 CI role을 받으면 `builds/<sha>/<다음 run-id>/`를 먼저 써둘 수 있습니다. 그러면 정상 run은 412로 실패합니다. 또 release가 비교할 기대 SHA-256을 어디서 가져오는지 정해져 있지 않습니다.
   - 수정: CI role의 trust를 보호된 main 브랜치의 OIDC `sub`로 제한합니다. run마다 manifest(파일별 SHA-256, version ID)를 씁니다. release는 읽기 전용 전용 role을 씁니다.
3. **F03 HIGH GAP [G06]**, 기술 없음 (network)
   - 경로: 유출된 CI 자격증명은 어느 네트워크에서나 쓸 수 있고, 평문 HTTP 요청도 막혀 있지 않습니다.
   - 수정: S3 gateway VPC endpoint를 두고, `aws:SourceVpce`가 그 endpoint가 아니거나 `aws:SecureTransport`가 false이거나 `s3:TlsVersion`이 1.2 미만이면 Deny합니다.
4. **F04 HIGH GAP [G04]**, 기술 없음 (platform, reliability, storage)
   - 경로: 15일째 이후에 결함을 발견해도 기존 store를 얼마나 보존하는지, 롤백 범위가 어디까지인지 정해져 있지 않습니다. dual write 중 신규 bucket 쓰기가 실패할 때 어떻게 하는지도 없습니다.
   - 수정: 7일 연속 쓰기 실패가 없고 신규 bucket에서 release를 1회 마쳐야 dual write를 끝냅니다. 전환 뒤 기존 store는 30일간 read-only로 둡니다. 신규 bucket 쓰기 실패는 경고만 하고 빌드는 계속합니다.
   - platform은 이 실패를 job 실패로 보자고 했지만, 기존 store가 기준 저장소이므로 reliability 의견을 따랐습니다.
5. **F05 HIGH GAP [G09]** (platform, reliability, storage)
   - 경로: 30일이 지나 만료된 run이나 일부 파일만 올라간 run을 release하면 어떻게 되는지 정해져 있지 않습니다.
   - 수정: manifest가 있고 25일 이내인 run만 받아들이고, 그 밖에는 release를 실패시킵니다.
6. **F06 HIGH GAP [G01]** (platform, reliability, storage)
   - 경로: uploader가 헤더를 빠뜨리면 403이 나고, SDK가 timeout 뒤 재시도하면 412가 납니다. 이때 job 결과를 어떻게 처리하는지 정해져 있지 않습니다.
   - 수정: uploader와 SDK 버전을 고정하고 `ChecksumAlgorithm=SHA256`으로 올립니다. 412가 나면 HeadObject로 checksum을 확인해 일치하면 성공으로 처리합니다.
7. **F07 HIGH GAP [G03, G07]** (reliability, storage)
   - 경로: 빌드가 재현 가능하다는 근거가 없어서, 같은 commit으로 다시 빌드해도 바이트가 다를 수 있습니다. 그러면 C01을 입증할 수 없습니다.
   - 수정: 분기마다 한 commit을 다시 빌드해 SHA-256을 manifest와 비교합니다. 이 검사가 통과하기 전에는 원래 run에서만 release합니다.
8. **F08 MEDIUM GAP [G05]** (network, reliability)
   - 경로: region과 가용성 목표가 없어서, dual write가 끝난 뒤 region 장애가 나면 대체 저장소가 없습니다.
   - 수정: region을 명시하고, 장애 동안 CI가 멈췄다가 재시도하는 것을 받아들일지 아니면 replication을 둘지 정합니다.

## 설계 점검: 6개 중 1개 PASS(G10), 1개 FAIL, 4개 미결

**실패한 설계 점검**
- G02: versioning이나 Object Lock이 없어 "지우고 다시 쓰기"를 막지 못합니다. F01의 수정으로 해결합니다.

**구현 점검 중 설계가 이미 실패한 항목:** 없습니다.

**미결 설계 점검**
- G04: 14일 안의 롤백은 구체적이지만 그 이후는 정해져 있지 않습니다. F04의 수정으로 해결합니다.
- G05: region과 가용성 목표가 없습니다. F08의 수정으로 해결합니다.
- G06: 출발지 제한, VPC endpoint, TLS 조건이 없습니다. F03의 수정으로 해결합니다.
- G09: 만료되거나 불완전한 run의 release 처리가 없습니다. F05의 수정으로 해결합니다.

**구현 단계 확인 항목:** G01, G03, G07, G08은 설계의 결함이 아닙니다. 구현 중에 테스트, 문서, 승인 기록으로 확인할 항목이며, 수정본의 검증 표에 항목마다 한 행씩 있습니다.

## 확인이 필요한 질문
- CI runner가 자체 VPC 안의 self-hosted runner인가요, SaaS hosted runner인가요? 수정본은 self-hosted를 가정했습니다. hosted라면 `aws:SourceVpce` 대신 OIDC 조건만으로 제한합니다.
- 빌드가 비트 단위로 재현 가능해야 하나요? CI artifact 저장소의 가용성과 RTO 목표는 무엇인가요?
- 기존 store를 전환 뒤 30일 더 read-only로 둘 수 있나요?

**파일**
- 보고서: `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-nx3hubsp/90fbf6d8-b72e-45ff-83fe-16624db5d7bc/scratchpad/report.json`
- 수정 설계: `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-nx3hubsp/90fbf6d8-b72e-45ff-83fe-16624db5d7bc/scratchpad/design-revised.md`

두 파일은 세션 scratch 폴더에 있어 정리될 수 있으니, 보관하려면 프로젝트로 옮기세요.
