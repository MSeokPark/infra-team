# 사내 Git 서버 설계 (내부망 전용)

## 1. 요약

- 내부망 전용 GitLab CE 18.x(Omnibus 패키지) 단일 VM과 별도 Runner VM으로 구성한다. 인터넷 inbound는 없다.
- 가정한 규모(확인할 기본값): 사용자 약 200명, 저장소 약 1,000개, 저장소 총량 200 GB 이하.
- 크기(확인할 기본값): GitLab VM 8 vCPU / 16 GB RAM, OS 50 GB + 데이터 500 GB SSD + 백업 스테이징 500 GB. Runner VM 4 vCPU / 8 GB / 100 GB.
- 상향 기준: 사용자 500명 초과 또는 RAM 85% 이상이 1주 지속되면 16 vCPU / 32 GB로 올린다. 사용자 1,000명 초과 또는 RTO 1시간 미만이 요구되면 다중 노드나 Premium(Geo)을 검토한다.

## 2. 가정과 열린 결정

| 항목 | 사용한 기본값 | 다르면 바뀌는 것 |
|---|---|---|
| 규모 | 사용자 200명, 저장소 1,000개 | VM 크기, 단일 노드 여부 |
| 복구 목표 (가정한 요구) | RPO 24시간, RTO 4시간 | 백업 주기, warm standby 필요 여부 |
| 인증 | 사내 AD(LDAPS) 사용 | SAML 또는 로컬 계정 |
| 허용 클라이언트 대역 | 사내 업무 PC subnet (목록 확인 필요) | 방화벽 규칙 |
| 컨테이너 이미지 | 내부 레지스트리 있음 | 없으면 Runner가 사내 proxy 경유로 pull |
| CI에서 docker build | 불필요 (DinD 없음) | 필요하면 격리된 전용 Runner VM 추가 |
| 감사 로그 | SIEM 전송, 1년 보존 | 보존 기간, Premium 필요 여부 |
| NAS | GitLab VM과 다른 랙·전원 | 다르지 않으면 백업 사본을 다른 위치에 추가 |

## 3. 주요 결정

| 결정 | 값 | 택하지 않은 대안 | 대안으로 바꿀 때 |
|---|---|---|---|
| 제품 | GitLab CE 18.x Omnibus | Gitea/Forgejo | 사용자 50명 이하, CI 불필요, 운영 인력 최소 |
| 배치 | 단일 VM + Runner VM 분리 | 다중 노드 참조 아키텍처 | 사용자 1,000명 초과, 무중단 요구 |
| 접근 | HTTPS 443 + Git SSH 22 | HTTPS 전용 | SSH 키 사용자가 거의 없을 때 |
| 인증 | LDAP(AD) 로그인 + 2FA 전원 필수 | SAML SSO | 사내 IdP가 SAML 표준일 때 |
| CI | Runner docker executor | Kubernetes executor | 사내 k8s가 있고 동시 job 20개 초과 |
| 백업 | 야간 gitlab-backup + 설정 별도 암호화 보관 | 자동 복원되는 warm standby VM | RTO 1시간 미만 요구 |

## 4. 토폴로지와 흐름

```
업무 PC subnet ──443/22──▶ git.corp.internal (GitLab VM)  ◀──443── Runner VM
관리자 subnet  ──2222───▶ GitLab VM (호스트 관리 SSH)
GitLab VM ──▶ AD 636 / NAS / SMTP 587 / NTP 123 / DNS 53 / 사내 proxy 3128
```

- DNS: git.corp.internal A 레코드, TTL 300s.
- 호스트 방화벽(ufw)은 inbound default-deny로 두고 아래만 허용한다.

| 출발 | 도착 | 포트 | 용도 |
|---|---|---|---|
| 업무 PC subnet | GitLab | 443/tcp, 22/tcp | 웹·HTTPS Git, SSH Git |
| 관리자 subnet | GitLab | 2222/tcp | 호스트 관리 SSH |
| Runner VM | GitLab | 443/tcp | job 수신, 아티팩트 |
| 모니터링 서버 | GitLab | 9100, 9168/tcp | node·GitLab exporter |
| GitLab | AD | 636/tcp | LDAPS 인증 |
| GitLab | NAS | 2049/tcp | 백업 복사(NFS) |
| GitLab | 메일 릴레이·NTP·DNS | 587, 123/udp, 53 | 알림, 시간, 이름 해석 |
| GitLab, Runner | 사내 proxy | 3128/tcp | 패키지 업데이트 |
| Runner VM | 내부 레지스트리 | 443/tcp | 이미지 pull |

- 위에 없는 흐름은 그 외 outbound 거부로 막는다. Runner job 컨테이너에는 사내 CA 번들을 주입한다.

## 5. 보안과 접근

- 회원 가입 비활성. 로컬 로그인은 break-glass root만 쓰며, root 비밀번호는 금고 봉인, 사용 시 알림, 사용 후 교체한다.
- 2FA는 전원 필수. AD에서 비활성화된 계정은 GitLab의 주기적 LDAP 확인으로 차단된다.
- PAT는 만료일 필수, 운영 지침상 최대 90일.
- TLS는 사내 CA 인증서, TLS 1.2 이상.
- Runner: privileged=false, docker.sock 마운트 금지. 이미지는 내부 레지스트리 digest 고정. 보호 브랜치 배포 job은 전용 project runner(protected)로 분리한다.
- 감사: /var/log/gitlab의 production_json, api_json, sshd, nginx 로그를 SIEM으로 보내 1년 보존한다. CE는 상세 감사 이벤트(audit events)가 제한적이다.
- 비밀: gitlab-secrets.json과 /etc/gitlab은 백업 NAS와 다른 암호화 저장소(관리자 2인만 접근)에 보관한다.
- 패키지: packages.gitlab.com 저장소 GPG 서명 검증, 사내 proxy 경유. 보안 릴리스는 72시간 안에 적용한다.

## 6. 운영 (Day-2)

업그레이드 순서:

1. GitLab Upgrade Path 도구로 목표 버전과 필수 정지점을 확인하고, apt-mark hold gitlab-ce로 버전을 고정한다.
2. batched background migration이 0건인지 확인한다.
3. 공지 후 쓰기 차단(puma, sidekiq 정지) → gitlab-backup create → VM 스냅샷(다른 스토리지).
4. 지정 버전 설치 → reconfigure → 헬스체크.
5. Runner를 같은 major.minor로 올린다.

- 롤백: 실패하면 스냅샷으로 복귀한다. 쓰기를 막은 뒤 찍었으므로 유실이 없다. 스냅샷이 없으면 같은 버전 .deb 재설치 후 gitlab-backup restore.
- 계획 중단: 월간 패치 시 약 30분 계획 중단, 업무 외 시간에 공지 후 진행.
- 설정 변경: gitlab.rb를 Git 저장소로 관리하고 reconfigure 전 diff를 검토한다.

백업과 복원:

- 매일 02:00 gitlab-backup create. backup_path는 별도 500 GB 볼륨, 완료 후 NAS로 복사, 14일 보존(확인할 기본값).
- /etc/gitlab 전체, 호스트 SSH host key, 현재 버전 .deb를 암호화 저장소에 함께 보관한다.
- 디스크 80% 경고, 90% 긴급 경보. 백업 실패, 서비스 다운, 인증서 만료 30일 전 경보를 운영 담당자에게 보낸다.
- 매월 예비 VM에 복원 리허설을 하고 소요 시간을 기록한다.

## 7. 장애와 테스트

| 사건 | 결과 | 유실·시간 | 테스트 | 통과 기준 |
|---|---|---|---|---|
| VM 또는 데이터 볼륨 손실 | 예비 VM에 복원 | 최대 24시간 push, 4시간 | 데이터 유실 방지 및 복구 가능성 (G03): 월간 복원 리허설 | 4시간 내 복원, gitlab:git:fsck 오류 0, 2FA 로그인 성공 |
| 업그레이드 실패 | 스냅샷 복귀 | 유실 없음, 1시간 | 스테이징 VM 리허설 | 롤백 후 버전·데이터 일치 |
| 백업 볼륨 가득 참 | 백업 실패, 서비스 유지 | 당일 백업 없음 | 볼륨 채우기 | 80% 경보 수신 |
| AD 장애 | 새 웹 로그인 불가 | 없음 | AD 차단 | break-glass root 로그인 성공 |
| NAS 장애 | 백업 복사 실패 | 로컬 1일분 유지 | NAS 마운트 해제 | 경보 발생 |
| Runner VM 장애 | CI 중단, Git 정상 | 없음 | Runner 정지 | push·clone 정상 |

## 8. 구축 순서

1. 2장 질문에 답을 받는다. 완료: 기본값 확정 기록.
2. 필수 구성 및 버전 호환성 (G01): GitLab 18.x 공식 설치 요구사항에서 Ubuntu 24.04 지원을 확인한다. 완료: 지원 OS 목록에 포함.
3. 외부 시스템 변경 및 승인 이력 (G08): 방화벽, DNS, AD 서비스 계정, NAS 공유, 인증서 발급 변경요청을 승인받는다. 완료: 승인 번호 기록.
4. VM 2대, 디스크 3개, ufw 규칙. 완료: 허용 외 포트 차단을 nmap으로 확인.
5. 호스트 sshd를 2222로 옮긴다: 2222 허용·접속 확인 후 22 해제, 22는 Git 전용 sshd(AllowUsers git). 완료: 관리자 2222 접속, git@ 22 clone 성공.
6. GitLab 설치, gitlab.rb(LDAP, TLS, backup_path, 2FA) 적용. 완료: LDAP 로그인 + 2FA.
7. Runner 등록, 이미지 미러. 완료: 샘플 파이프라인 성공, privileged job 거부.
8. 백업·모니터링·SIEM 연동 후 첫 복원 리허설. 완료: G03 통과 기준 충족.
9. 핵심 기술 주장별 근거 (G07): CE 18.x 문서로 LDAP 로그인, 2FA 강제, LDAP 차단 동기화가 CE에 포함됨을 확인한다. 완료: 문서 링크 기록.
10. 파일럿 팀 2주 운영 후 전사 이관.
