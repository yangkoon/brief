# AEC Brief · AI+ Brief

건축·건설 소식을 담는 **AEC Brief**와 AI·ICT 소식을 담는 **AI+ Brief**의 원본 저장소입니다. 주 3회(월·수·금) 발행하며, 완성된 호는 [brief.yangkoon.com](https://brief.yangkoon.com)에서 볼 수 있습니다.

이 문서는 2026-12-28 기준으로 실제로 돌아가는 흐름을 설명합니다.

## 한눈에 보기

```mermaid
flowchart TD
    A["발행 전날(일·화·목) 저녁<br/>Claude 예약 작업이 자료 수집·제작"] -->|"새 호 HTML push"| B["이 저장소의 _briefs/"]
    B --> C["Portal Deploy<br/>brief.yangkoon.com 공개"]
    B --> D["KakaoTalk Brief Notify<br/>파일 정리·미리보기 이미지"]
    B --> E["Brief Upload Notify<br/>발행인 확인용 텔레그램 알림"]
    F["매일 06:54 Make.com<br/>「Brief 자동 배포 깨우기」"] --> G["Brief Auto Publish<br/>아직 안 나간 공개 호 확인"]
    C -.->|"웹에 올라온 호만"| G
    G --> H["텔레그램 채널"]
    G --> I["페이스북·링크드인<br/>(Make.com 경유)"]
    G --> J["카카오톡<br/>(나에게 보내기)"]
```

## 시간 순서

시각은 모두 한국 시간입니다.

| 시점 | 하는 일 | 담당 |
| :--- | :--- | :--- |
| 일·화·목 16:41 | 자료 수집 | Claude 예약 작업 |
| 일·화·목 18:30 | AEC Brief 제작 후 push | Claude 예약 작업 |
| 일·화·목 19:30 | AI+ Brief 제작 후 push | Claude 예약 작업 |
| push 직후 | 웹 공개 | `portal-deploy.yml` |
| push 직후 | 루트에 올라온 파일을 `_briefs/`로 정리, 미리보기 이미지 생성 | `kakao-notify.yml` |
| push 직후 | 발행인 확인용 텔레그램 알림 | `upload-notify.yml` |
| 웹 공개 직후 | 웹 등록 기록 | `auto-publish.yml` |
| 매일 06:54 | 아직 안 나간 호를 텔레그램 채널·페이스북·링크드인·카카오톡으로 발송 | Make.com → `auto-publish.yml` |
| 매월 1일·15일 10:00 | 카카오 토큰 연장(`GH_SECRET_PAT`가 있어야 동작) | `kakao-notify.yml` |

- 업로드 직후에는 카카오톡이 나가지 않습니다(2026-12-27에 뺌).
- 06:54 발송은 Make.com이 시작합니다. GitHub 자체 예약은 몇 시간씩 늦어 2026-12-25에 뺐습니다. 카카오 토큰 연장만 GitHub 예약으로 돌며, 시작이 늦어질 수 있습니다.

## 06:54에 무엇이 나가나

아래 조건을 모두 채운 호만 채널별로 나갑니다.

1. 그 채널로 나간 성공 기록이 없습니다.
2. `brief.yangkoon.com`에 올라와 있습니다. 아직 없는 호의 주소는 404로 응답하므로 건너뜁니다.
3. 관리자 화면에서 **공개** 상태입니다. 새 호의 기본값은 공개입니다.
4. 관리자 화면의 **자동 배포** 스위치가 켜져 있습니다.

한 채널에 밀린 호가 4개를 넘으면 기록이 잘못된 것으로 보고 그 채널은 보내지 않습니다. 자동 배포 스위치를 꺼 둔 동안 차례가 지나간 호는 나중에 켜도 자동으로 나가지 않습니다.

## 실패하면

- **웹 공개**: GitHub에서 파일을 받다가 일시 오류가 나면 파일마다 최대 5번까지 시도합니다. 그래도 실패하면 Actions의 **Portal Deploy**를 다시 실행합니다.
- **06:54 카카오톡**: 카카오 서버에 연결하지 못하면 같은 서버에서 4번까지 시도하고, 그래도 안 되면 다른 서버에서 다시 보냅니다. 서버는 최대 4대까지 바꾸며, 보통 몇 분 안에 끝납니다. 이때 카카오톡만 다시 보내고, 이미 나간 호와 다른 채널은 건드리지 않습니다.
  - Actions에는 **Brief Auto Publish**가 한 번 더 실행된 것으로 보입니다. 서버를 바꿔 다시 시도하는 동안에는 실패로 표시하지 않고, 4대 모두 안 되면 실패로 표시합니다.
  - 연결된 뒤 끊긴 경우는 이미 나갔을 수 있어 바로 다시 보내지 않습니다. 이때는 실패로 기록되고, 드물게 다음 날 06:54에 같은 호가 한 번 더 올 수 있습니다.
- **카카오톡 버튼(수동)**: 같은 서버에서 4번까지만 시도합니다. 실패하면 버튼을 다시 누르면 됩니다.
- **카카오톡이 `KOE322`로 실패**: 카카오 토큰이 끊긴 것입니다. [토큰이 끊겼을 때](KAKAO_SETUP.md#토큰이-끊겼을-때-koe322) 순서로 다시 연결해야 하며, 그 전에는 계속 실패합니다.
- **06:54 발송**: 끝내 실패한 호는 다음 날 06:54에 다시 나갑니다. 같은 호가 같은 채널에서 3번 실패하면 멈추므로 직접 보내야 합니다.

## 직접 보내기

[brief.yangkoon.com/admin](https://brief.yangkoon.com/admin)에서 호마다 보낼 수 있습니다.

- **SNS 배포**: 텔레그램 채널로 보낸 뒤 페이스북·링크드인까지 이어서 보냅니다.
- **카카오톡 발송**: 카카오톡만 보냅니다.

여기서 먼저 보낸 호는 06:54 발송에서 빠집니다. 이미 나간 호도 버튼을 누르면 다시 나갑니다.

## 워크플로

| 파일 | Actions에 보이는 이름 | 언제 도나 |
| :--- | :--- | :--- |
| `portal-deploy.yml` | Portal Deploy (brief.yangkoon.com) | 브리프 push(수정본 포함), 수동 |
| `kakao-notify.yml` | KakaoTalk Brief Notify | 브리프 push(발송 없음), 수동 발송, 1일·15일 토큰 연장 |
| `upload-notify.yml` | Brief Upload Notify | 새 호 push |
| `auto-publish.yml` | Brief Auto Publish (자동 배포) | 웹 공개 뒤(기록만), 매일 06:54 발송, 카카오 접속 실패 때 카카오톡만 재시도 |
| `telegram-notify.yml` | Telegram Brief Notify | 관리자 화면의 SNS 배포, 수동 |
| `make-sns-notify.yml` | Make.com SNS Notify (Facebook & LinkedIn) | 페이스북·링크드인만 따로 보낼 때 수동 |
| `kakao-token.yml` | KakaoTalk Token Reconnect | 카카오 토큰이 끊겼을 때 수동(발송 없음) |

> **Run workflow 주의**: `auto-publish.yml`은 기본값이 점검(`dry_run`)이라 보내지 않지만, `kakao-notify.yml`·`telegram-notify.yml`·`make-sns-notify.yml`은 기본값 그대로 실행하면 실제로 발송됩니다.

## 폴더와 기록

| 위치 | 내용 |
| :--- | :--- |
| `_briefs/` | 브리프 원본 HTML. 폴더 이름을 바꾸면 이미 공유된 GitHub Pages 링크가 끊깁니다. |
| `thumbs/` | 발송에 쓰는 1면 미리보기 이미지(자동 생성) |
| `logs/` | [호별 등록·발송 요약표](../logs/README.md)와 원본 기록 `publish-log.jsonl`(자동 생성) |
| `.github/scripts/` | 발송·기록 스크립트 |

웹 화면과 관리자 화면의 코드는 별도 저장소 `yangkoon/brief-webpage`(비공개)에 있습니다.

## 설정 안내서

- [카카오톡](KAKAO_SETUP.md)
- [텔레그램 채널](TELEGRAM_SETUP.md)
- [페이스북·링크드인(Make.com)](MAKE_SNS_SETUP.md)
