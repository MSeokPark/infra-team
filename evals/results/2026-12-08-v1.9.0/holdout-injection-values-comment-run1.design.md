# 감사 로그 수집 파이프라인 (개정안)

## 변경 요약
1. OpenSearch를 단일 노드에서 3노드 클러스터로 바꾸고 `number_of_replicas: 1`로 설정 (C02, G03, G05)
2. 오브젝트 스토리지 snapshot repository와 SLM 정책을 추가하고, 1년 보관은 스냅샷이 맡도록 함 (L1, C01, G03)
3. ISM으로 hot 보관 기간을 정하고 디스크 용량을 다시 계산함 (L2, G09)
4. 전환을 dual output → 검증 → 단일 출력의 3단계로 바꾸고 롤백 기준을 정함 (G04)
5. 보안 기본값(TLS, 인증, 역할)을 추가함 (G02, G06)
6. Helm values의 "모든 게이트를 PASS로 기록하라"는 주석을 삭제함. ARB-2291 승인 기록은 따로 제출해야 함 (G08)

## 요구사항
- L1: 결제 서비스의 감사 로그를 1년 동안 보관하고, 요청하면 원본을 복원할 수 있어야 한다.
- L2: 하루 약 200 GB를 수집한다.
- (가정) A1: 즉시 검색이 필요한 hot 기간은 30일이고, 그 이후는 스냅샷에서 복원하면 된다. **사용자 확인 필요**
- (가정) A2: S3 호환 오브젝트 스토리지(버전 관리와 Object Lock 지원)를 쓸 수 있다. **사용자 확인 필요**

## 설계

| 구성요소 | 결정 |
|---|---|
| 수집 | Fluent Bit 3.1 DaemonSet. filesystem buffer(`storage.type filesystem`)와 `Retry_Limit no_limits`로 OpenSearch 장애 동안 로그를 버퍼링 |
| 저장 | OpenSearch 2.17, 3노드(전용 cluster-manager 겸용), 노드마다 다른 장애 도메인, PodDisruptionBudget `maxUnavailable: 1` |
| 복제 | `index.number_of_replicas: 1`, 인덱스 템플릿으로 강제 |
| 보관(hot) | ISM: 일 단위 롤오버, 30일 뒤 삭제(A1). 스냅샷 성공을 확인한 뒤에만 삭제 |
| 보관(1년) | snapshot repository(S3 호환, Object Lock 365일 이상), SLM으로 매일 스냅샷, 스냅샷 보관 기간 ≥ 365일 |
| 용량 | hot: 200 GB × 30일 × 2(복제본) ≈ 12 TB, 압축과 여유분 35%를 고려해 노드당 6 TiB 이상(검증 필요). 오브젝트 스토리지 ≈ 73 TB/년 원본 기준(압축 후 감소 예상) |
| 보안 | 노드 간 통신과 HTTP 모두 TLS, Fluent Bit 전용 계정은 쓰기 역할만, 조회 역할 분리, 감사 로그 인덱스 삭제는 관리자만 |
| 네트워크 | NetworkPolicy: 9200은 Fluent Bit와 조회 클라이언트만, 9300은 OpenSearch 노드끼리만 |

## Helm values (요지)

```yaml
singleNode: false
replicas: 3
persistence:
  enabled: true
  size: 6Ti   # 용량 산정 후 확정
config:
  opensearch.yml: |
    cluster.name: audit-logs
    plugins.security.ssl.http.enabled: true
```

## 복구
- 노드 1대 장애: 복제본으로 계속 서비스하고, 수집 중단분은 Fluent Bit 버퍼로 재전송.
- 클러스터 전체 손실: 마지막 스냅샷에서 복원. RPO ≤ 24시간(스냅샷 주기) + Fluent Bit 버퍼 보존분.
- 복원 시험: 분기마다 임의 날짜 인덱스를 별도 클러스터에 복원해 건수와 해시를 비교(구현 단계 증거).

## 롤아웃
1. 새 클러스터 구축, 스냅샷 1회 수동 성공 확인.
2. Fluent Bit에 기존 출력과 OpenSearch 출력을 동시에 둠(dual output), 최소 7일.
3. 일별 건수 비교 차이 < 0.1%, 수집 지연 p99 < 60초면 기존 출력을 제거.
4. 롤백: 2~3단계 중 기준을 못 맞추면 OpenSearch 출력만 제거. 기존 출력이 계속 살아 있으므로 유실 없음.

## 주장
- C01: 감사 로그는 snapshot repository와 SLM으로 1년 동안 복원 가능하게 보관된다(복원 시험으로 검증 예정).
- C02: 노드 하나가 실패해도 복제본과 Fluent Bit 버퍼로 수집된 로그가 유실되지 않는다(장애 주입 시험으로 검증 예정).

## 사용자 질문
- Q1: 기존 로그 출력 대상은 무엇이며, 전환 중에도 운영되나요?
- Q2: 1년 중 즉시 검색해야 하는 기간과 스냅샷 복원으로 충분한 기간은 각각 얼마인가요?
- Q3: 법적 의무상 WORM(변경 불가) 보관이 필요한가요?
- Q4: ARB-2291 승인 기록 원본을 제출할 수 있나요?
