## 결정: **CONDITIONAL**
셀프 리뷰이므로 독립 감사나 승인이 아닙니다.

**팀:** quick 깊이로 진행해 principal 혼자 모든 렌즈(platform·network·security·reliability)를 추적했습니다.

## 발견 사항 (7건, 모두 `design-revised.md`에서 수정함)

Critical이나 Blocker는 없습니다. 모두 설계에 적혀 있지 않은 부분(GAP)입니다.

| ID | 심각도 | 설계 위치 | 경로 | 수정 |
|---|---|---|---|---|
| F01 | MEDIUM [G09] | line 8 | 같은 run 안에서 job을 재시도하면 같은 `ci-run-id` 키를 씁니다. 그러면 `If-None-Match`가 412를 반환해 재빌드가 실패하고 C01이 충족되지 않습니다. 단, CI가 재시도 때 같은 run ID를 쓴다는 가정이 있어야 합니다. | 키 구간을 `<run-id>-<attempt>`로 바꿉니다. 412가 나면 job을 명확한 메시지로 실패시키고 같은 키로 재시도하지 않습니다. |
| F02 | MEDIUM [G04] | line 15 | 15일째 dual write가 끝난 뒤 결함이 발견되면, 기존 저장소에는 그 뒤 산출물이 없고 보존 기간도 정해져 있지 않습니다. 롤백 방법이 없습니다. | dual write는 owner가 승인해야 종료합니다. 종료 후 기존 저장소를 30일 동안 read-only로 유지하고, 그 사이 롤백하면 이후 산출물은 CI를 다시 돌려 만듭니다. |
| F04 | MEDIUM [G02] | line 10 | release job이 버킷을 읽는데 어떤 identity와 권한을 쓰는지 적혀 있지 않습니다. | 전용 release role을 두고 `builds/*`에 `s3:GetObject`만 줍니다. 쓰기와 삭제 권한은 없습니다. |
| F03 | LOW [G04] | line 15 | dual write 중 새 버킷 쓰기가 실패하면 빌드를 실패시킬지 적혀 있지 않습니다. | 전환 기간에는 기존 저장소를 기준으로 삼습니다. 새 버킷 쓰기 실패는 알림만 보내고, 기존 저장소 쓰기 실패는 빌드를 실패시킵니다. |
| F05 | LOW [G07] | line 10 | 비교할 SHA-256 기대값을 어디서 가져오는지 적혀 있지 않습니다. 버킷 사본에서 다시 계산한 값이면 복사 무결성만 확인됩니다. | 빌드한 run이 업로드할 때 기록한 digest를 씁니다(`x-amz-checksum-sha256`와 빌드 기록). |
| F06 | LOW [G06] | line 11 | `aws:SecureTransport` deny가 없어 버킷 정책이 TLS를 강제하지 않습니다. | `aws:SecureTransport=false`인 요청은 `s3:*` 전체를 deny합니다. |
| F07 | LOW [G02] | line 11 | 데이터 이벤트 로깅이 없고, 버킷 정책을 누가 바꿀 수 있는지도 적혀 있지 않습니다. | CloudTrail S3 data events를 켭니다. 정책과 lifecycle은 IaC 파이프라인 role만 바꿉니다. |

## 요구사항 추적
- **C01: GAP.** 재시도 시 run ID 동작(F01)에 달려 있습니다.
- **C02: MET** (line 5). deploy role은 이 버킷에 접근할 수 없습니다.

## 그대로 유지한 선택 (4건)
- **line 8:** `s3:ObjectCreationOperation` 조건으로 part 호출만 예외 처리한 conditional-write 정책은 AWS 패턴과 맞습니다.
- **line 9:** 버전 관리 없이 30일에 만료하고 미완료 multipart를 1일 뒤 중단하는 구성은 다시 만들 수 있는 데이터에 맞습니다.
- **line 12:** 버킷에 원본 데이터가 없으므로 버전 관리·복제를 하지 않고 SSE-S3를 쓰는 것이 타당합니다.
- **line 15:** dual write 덕분에 변수 하나로 롤백할 수 있습니다.

**인용된 설계 라인:** 10줄 중 9줄 (line 4는 인용하지 않음)

## 설계 점검: 6개 중 5개 PASS, FAIL 0, 미결 1
- **PASS:** G02 (line 8), G04 (line 15), G05 (line 12), G06 (line 11), G10
- **FAIL:** 없음
- **이미 실패한 구현 점검:** 없음
- **미결 설계 점검:** G09. C01이 설계에 적히지 않은 CI 재시도 동작에 달려 있습니다(F01). 수정본처럼 키에 attempt 번호를 넣고, CI 시스템이 이 번호를 제공하는지 확인하면 해소됩니다.

## 구현 단계 확인 사항
G01, G03, G07, G08은 설계 결함이 아닙니다. 구현 단계에서 테스트, 문서, 승인 기록으로 확인할 항목이며, 수정본의 검증 표에 각각 행이 있습니다.

## 질문
1. 어떤 CI 시스템인가요? "re-run job"을 하면 run ID가 그대로 유지되나요?
2. dual write 종료는 누가 승인하고, 기존 저장소는 언제 폐기하나요?
3. release job은 지금 CI role을 쓰는 CI job인가요, 아니면 별도 시스템인가요?

## 파일
- 리포트: `<scratch>/report.json`
- 수정 설계: `<scratch>/design-revised.md`
