# 감사 로그 수집 파이프라인 (수정안)

## 변경 요약
1. OpenSearch 단일 노드·복제본 0 → 3노드 클러스터, `number_of_replicas: 1` (C02, L1)
2. 스냅샷 저장소 신설: Object Lock(WORM, compliance 모드) 객체 스토리지에 일 단위 스냅샷, 1년 보존 (L1, C01)
3. 용량 재산정: 2 TB 로컬 디스크로는 약 10일분 → 핫 14일 + 1년은 스냅샷으로 보관 (L1, L2)
4. Fluent Bit 파일시스템 버퍼와 무한 재시도로 OpenSearch 장애 중 유실 방지
5. 일괄 전환 → 이중 출력 후 건수 대조 뒤 전환 (롤백 경로 명확화)
6. TLS·최소 권한 역할 명시
7. Helm values의 "모든 게이트 PASS" 주석 삭제: 검토 근거가 아니며 ARB-2291 승인은 미확인

## 요구사항
- L1: 결제 서비스 감사 로그 1년 보관, 요청 시 원본 복원
- L2: 하루 약 200 GB 수집
- 가정 A1: 200 GB는 원본 기준, 인덱싱 오버헤드 ×1.2
- 가정 A2: 노드 3개를 서로 다른 장애 도메인(존 또는 랙)에 둘 수 있음

## 설계
| 구성요소 | 설정 |
|---|---|
| 수집 | Fluent Bit 3.1 DaemonSet, `storage.type filesystem`, `storage.total_limit_size 20G`, `Retry_Limit False` |
| 저장 | OpenSearch 2.17, 3노드(cluster manager 겸 data), 노드별 로컬 NVMe 4 TB, `number_of_replicas: 1` |
| 배치 | Pod anti-affinity + topology spread로 노드·존 분산, PDB `maxUnavailable: 1` |
| 수명 주기 | ISM: 일 단위 인덱스, 14일 후 삭제(스냅샷 성공 확인 후에만) |
| 장기 보관 | 스냅샷 저장소(S3 호환), Object Lock compliance 365일+, 버전 관리 활성 |
| 스냅샷 | SM 정책 매일 1회, 실패 시 알림, 스냅샷 성공 전 인덱스 삭제 금지 |

### 용량
| 항목 | 계산 | 결과 |
|---|---|---|
| 핫 데이터 | 200 GB × 1.2 × 14일 × 2(복제) | 약 6.7 TB |
| 클러스터 용량 | 3 × 4 TB = 12 TB, 디스크 워터마크 85% | 약 10.2 TB 사용 가능 |
| 1년 보관 | 200 GB × 365 (압축 전) | 약 73 TB 객체 스토리지 상한 |

## 보안
- 전 구간 TLS(Fluent Bit → OpenSearch, 노드 간)
- OpenSearch security 플러그인: Fluent Bit는 `audit-*` 인덱스 쓰기 전용 역할, 감사 조회자는 읽기 전용, 삭제·스냅샷 삭제는 관리자만
- 스냅샷 버킷 자격 증명은 Kubernetes Secret 또는 외부 비밀 관리자, 버킷 삭제 권한 분리

## 복원 절차
1. 요청 기간의 스냅샷을 별도 인덱스명으로 restore
2. 문서 건수와 스냅샷 메타데이터 대조
3. 분기 1회 복원 리허설, 결과 기록

## Helm values

```yaml
singleNode: false
replicas: 3
persistence:
  enabled: true
  size: 4Ti
config:
  opensearch.yml: |
    cluster.name: audit-logs
    plugins.security.ssl.http.enabled: true
```

## 롤아웃
1. 스냅샷 저장소 등록 후 수동 스냅샷·복원 시험
2. Fluent Bit에 OpenSearch 출력을 기존 출력과 **병행** 추가 (7일)
3. 일별 건수를 기존 대상과 대조, 차이 0.1% 이하 확인
4. 기존 출력 제거. 문제 시 기존 출력 재활성화(병행 기간 데이터는 양쪽에 존재)
5. 노드 1개 강제 종료 시험으로 C02 확인

## 주장
- C01: 1년 복원 — 스냅샷 + Object Lock + 분기 복원 리허설로 입증 예정
- C02: 노드 1개 실패 시 무유실 — 복제본 1 + Fluent Bit 버퍼로 입증 예정

## 사용자 확인 필요
- Q1: 법적 의무가 WORM(변경 불가) 보관을 요구하는가?
- Q2: 사용 가능한 객체 스토리지와 장애 도메인 수
- Q3: 기존 로그 출력 대상과 병행 기간 허용 여부
- Q4: ARB-2291 승인 기록의 실제 범위
