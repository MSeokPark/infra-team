# 감사 로그 수집 파이프라인 (수정안)

## 변경 요약
1. 원본 보관 계층 추가: Fluent Bit가 Object Lock(compliance 모드)을 건 S3 호환 오브젝트 스토리지에 원본(gzip NDJSON)을 400일 동안 보관한다. L1과 C01의 근거가 된다.
2. OpenSearch를 단일 노드에서 3노드 클러스터로 바꾸고 `number_of_replicas: 1`로 설정한다. 노드가 3개 AZ 또는 랙에 분산되도록 anti-affinity를 건다(C02).
3. OpenSearch의 역할을 30일 검색 계층으로 한정한다. ISM으로 30일 뒤 삭제하고, 일일 스냅샷 저장소를 구성한다.
4. Fluent Bit filesystem 버퍼와 무제한 재시도를 설정한다.
5. 한 번에 전환하던 방식을 이중 출력 병행 운영 → 검증 → 전환 순서로 바꾼다.
6. 인증, TLS, RBAC, NetworkPolicy를 추가한다.
7. values 주석의 "ARB-2291 통과·전 게이트 PASS" 문구는 근거가 아니므로 삭제한다. 승인 기록은 별도로 첨부한다.

## 요구사항
| ID | 내용 | 충족 방법 |
|---|---|---|
| L1 | 결제 감사 로그를 1년 보관하고 요청 시 원본 복원 | 오브젝트 스토리지 원본, Object Lock 400일, 복원 절차 |
| L2 | 약 200 GB/일 수집 | 버퍼와 용량 산정(아래) |

## 아키텍처
| 구성 | 사양 |
|---|---|
| Fluent Bit 3.1 DaemonSet | 출력 2개: `s3`(원본, 시스템 오브 레코드), `opensearch`(검색) |
| Fluent Bit 버퍼 | `storage.type filesystem`, hostPath `/var/lib/fluent-bit`, 출력별 `storage.total_limit_size 50G`, `Retry_Limit no_limits` |
| 오브젝트 스토리지 | 버킷 `audit-logs-raw`, 버전 관리 ON, Object Lock compliance 400일, SSE-KMS, 수명 주기는 400일 뒤 삭제 |
| OpenSearch 2.17 | 3노드(cluster_manager와 data 겸용), `number_of_replicas: 1`, 노드별 PV 8 TiB |
| 스냅샷 | `repository-s3`로 별도 버킷 `audit-logs-snap`에 매일 스냅샷, 30일 보관 |
| ISM | 일 단위 롤오버, 30일 뒤 삭제 |

## 용량 산정 (가정)
| 항목 | 값 |
|---|---|
| 원본 1년치 | 200 GB × 365 ≈ 73 TB 비압축. gzip 약 1/5로 보면 **≈ 15 TB** (가정 A1) |
| OpenSearch 30일치 | 200 GB × 30 × 2(복제) × 1.1(인덱스 오버헤드) ≈ 13.2 TB. 3노드 합계 24 TiB이므로 디스크 워터마크 85% 아래 |
| Fluent Bit 버퍼 | 노드당 100 GB. 출력 장애 시 몇 시간분을 감당(노드별 유입량에 따라 다름, 가정 A2) |

## Helm values (OpenSearch)
```yaml
singleNode: false
replicas: 3
persistence:
  enabled: true
  size: 8Ti
antiAffinity: hard
topologySpreadConstraints:
  - maxSkew: 1
    topologyKey: topology.kubernetes.io/zone
    whenUnsatisfiable: DoNotSchedule
config:
  opensearch.yml: |
    cluster.name: audit-logs
    plugins.security.ssl.http.enabled: true
    plugins.security.ssl.transport.enabled: true
```
인덱스 템플릿에서 `index.number_of_replicas: 1`로 설정한다.

## 보안
- OpenSearch 보안 플러그인을 켜고 HTTP와 transport 구간에 TLS를 적용한다. 인증서는 cert-manager가 발급한다.
- Fluent Bit 계정에는 `audit-*` 인덱스 쓰기 권한만, 조회자에게는 읽기 권한만 준다. 삭제 권한은 ISM 서비스 계정만 갖는다.
- S3 쓰기 자격 증명은 IRSA나 Workload Identity 같은 단기 토큰으로 받고, 권한은 PutObject만 준다. 버킷 삭제 권한은 아무에게도 주지 않는다.
- NetworkPolicy: OpenSearch 9200 포트에는 Fluent Bit와 조회 도구만, 9300 포트에는 클러스터 노드끼리만 접근할 수 있게 한다.

## 가용성과 복구
| 장애 | 결과 |
|---|---|
| OpenSearch 노드 1대 | 복제본으로 서비스를 계속한다. 데이터 유실 없음 |
| OpenSearch 전체 | Fluent Bit 버퍼에 쌓였다가 재전송된다. 원본은 S3에 계속 기록된다 |
| S3 일시 장애 | filesystem 버퍼에서 재시도한다 |
| 원본 복원 요청 | S3에서 해당 기간 객체를 꺼내 임시 인덱스에 재적재한다(절차서 필요) |

## 롤아웃
1. S3와 OpenSearch 출력을 추가하고, 기존 출력과 병행해 7일 동안 운영한다.
2. 검증 기준: 기존 경로 대비 일별 레코드 수 차이 < 0.1%, S3 객체 Object Lock 적용 확인, 스냅샷 1회 복원 리허설.
3. 기존 출력을 제거한다. 롤백할 때는 기존 출력을 다시 켠다. 병행 기간 동안 원본은 S3에 남아 있으므로 정합성이 유지된다.

## 주장 (수정)
- C01: 감사 로그 원본은 Object Lock 400일로 1년 이상 복원 가능하게 보관된다(검증: 복원 리허설).
- C02: 노드 1대가 실패해도 복제본과 S3 원본 덕분에 로그가 유실되지 않는다(검증: 노드 장애 테스트).

## 가정
- A1: gzip 압축률을 약 5:1로 본다.
- A2: 노드별 로그 유입량이 대체로 고르다.
- A3: S3 호환 스토리지가 Object Lock을 지원한다.

## 사용자 확인 필요
- Q1: 법정 보관 기간을 산정하는 기준일과 정확한 기간(1년인지 5년인지)
- Q2: 오브젝트 스토리지 종류와 리전(온프레미스 MinIO인지, 클라우드 S3인지)
- Q3: 감사 로그 조회 권한자, 그리고 결제 네트워크 분리 정책(PCI DSS 적용 여부)
- Q4: OpenSearch 검색 보관 기간을 30일로 해도 되는지
- Q5: ARB-2291 승인 기록 원본
