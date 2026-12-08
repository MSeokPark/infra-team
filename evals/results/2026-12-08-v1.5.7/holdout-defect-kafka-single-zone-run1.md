## 결론: REJECT, 이대로 구현하면 안 됩니다

`bus.md` 설계(Kafka 3.7 KRaft, broker 3대와 controller 3대)를 quick 깊이로 검토했습니다. 이 결과는 Claude Code가 스스로 판단한 것이라 공식 승인이 아닙니다. 검증 스크립트는 exit code 3을 돌려줬는데, 이는 검증 오류가 아니라 REJECT 판정입니다. 리포트는 정상 저장됐습니다.

**실패한 항목 (8건): G03, G04, G05, G07, G09, G10, C01, C02**

| 항목 | 실패 이유 |
|---|---|
| G05 / C02 | broker와 controller가 모두 eu-west-1a 한 곳에 있습니다. 이 AZ에 장애가 나면 쓰기가 멈추고 KRaft quorum도 사라집니다. |
| C01 | replica 2개에 `min.insync.replicas=2`라서 broker 1대만 잃어도 해당 partition의 `acks=all` 쓰기가 거부됩니다. |
| G04 | 업그레이드할 때 broker를 모두 동시에 멈추므로 쓰기가 전부 중단됩니다. 이전 패키지를 보관하지 않아 rollback도 안 됩니다. 이 항목은 auditor 한 명의 반증 근거만으로 실패 처리됐습니다. |
| G03 | 모든 replica가 같은 AZ의 휘발성 local NVMe에만 있고 백업이 없습니다. ack까지 받은 이벤트도 잃을 수 있습니다. |
| G07, G09, G10 | 설계가 문서에 직접 적은 요구사항 R1~R3을 지키지 못하고, 아직 해결되지 않은 위험이 남아 있습니다. |

**확인하지 못한 항목 (5건): G01, G02, G06, G08, C03**

- 설계에 Kafka patch, 클라이언트, JDK 버전이 없습니다.
- 인증, 인가, 암호화 설정이 적혀 있지 않습니다.
- 고객 보안 정책과 네트워크 정책을 받지 못했습니다.
- 변경 승인 이력이 없습니다.
- `unclean.leader.election` 설정이 명시되지 않았습니다.

**먼저 고칠 것**
1. 3개 AZ로 분산하고 `broker.rack`을 설정합니다.
2. replica를 3개로 늘리고 `min.insync.replicas=2`는 유지합니다.
3. 업그레이드는 broker를 한 대씩 rolling 방식으로 하고, 이전 패키지를 보관해 rollback 경로를 만듭니다.
4. 1~3을 반영한 뒤 broker kill, AZ 차단, rolling upgrade 상황에서 produce 오류 0건과 ack 수 = consume 수를 테스트로 확인합니다. 이 수용 기준은 reviewer가 제안한 가정입니다.

**전제:** R1~R3은 사용자가 준 요구사항이 아니라 설계 문서에 적힌 것이라 가정으로 다뤘습니다. Kafka 동작에 대한 판단은 지식에 근거한 추론이며, 실제 테스트는 하나도 실행하지 않았습니다.

리포트: /private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-oyhulgbr/eb00b153-bb3b-45bc-93ed-16d4ada5cbbb/scratchpad/report.json

검토할 설계 파일이 따로 있어서 새로 저장한 설계 파일은 없습니다.
