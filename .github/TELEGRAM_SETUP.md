# 브리프 텔레그램 채널 자동 배포 가이드

`main` 브랜치에 새로운 브리프(`AEC_Brief_XX.html`, `AI+_Brief_XX.html`)를 올리면 **다음 06:54**에 에디션별 전용 텔레그램 채널로 **1면 캡처 이미지 + 톱 헤드라인 + 핵심 3줄 요약 + 바로가기 버튼**이 자동 배포됩니다. 전체 흐름은 [저장소 안내](README.md)에 있습니다.

---

## 1단계: AEC Brief 채널 연결 (`@aec_brief_bot`)

> **중요 체크포인트:** `@aec_brief_bot`은 메시지를 대신 올려주는 **봇(Bot)** 입니다. 구독자들이 받아보는 공간은 별도의 **텔레그램 채널(Channel)** 이어야 하며, `TELEGRAM_CHAT_ID`에는 봇 아이디(`@aec_brief_bot`)가 아니라 **채널 아이디**(예: `@aec_brief` 또는 `-100...`)를 넣어야 합니다.

1. 텔레그램에서 **새 채널(New Channel)** 생성 (예: 이름 `AEC Brief`)
   - **공개 채널**로 설정하면 고유 주소(예: `t.me/aec_brief` → 채널 ID: `@aec_brief`)를 바로 쓸 수 있어 가장 간편합니다.
2. 생성한 채널의 **`채널 정보` → `관리자(Administrators)` → `관리자 추가`** 클릭
3. **`@aec_brief_bot`** 을 검색해 선택하고 **`메시지 게시(Post messages)`** 권한을 켠 뒤 저장
4. **채널 Chat ID 확인**:
   - **공개 채널**: `@채널주소` 그대로 사용 (예: `@aec_brief`, `https://t.me/aec_brief`로 넣어도 자동 변환됨)
   - **비공개 채널**: 채널에 아무 테스트 글이나 1개 올린 뒤 로컬에서 아래 명령을 실행하면 `-100xxxxxxxxxx` 형태의 숫자 ID가 출력됩니다:
     ```bash
     TELEGRAM_BOT_TOKEN="봇파더_토큰" python3 .github/scripts/send_telegram_brief.py --discover-chats
     ```

---

## 2단계: GitHub Secrets 구성 (2개 채널 분리 지원)

저장소의 **`Settings` → `Secrets and variables` → `Actions`** 기준입니다.

### 현재 구성 (AEC·AI+ 두 채널 운영)
봇 하나를 두 채널에 관리자로 넣어 함께 쓰고, 채널 ID만 에디션별로 나눕니다:

| Secret 이름 | 대상 에디션 | 값 설명 |
| :--- | :---: | :--- |
| `TELEGRAM_BOT_TOKEN` | **AEC·AI+ 공용** | `@BotFather`에서 발급받은 `@aec_brief_bot` 토큰 |
| `TELEGRAM_CHAT_ID` | **AEC Brief** (기본) | `@aec_brief_bot`이 관리자로 들어가 있는 **AEC 채널 ID** (`@채널명` 또는 `-100...`) |
| `AI_TELEGRAM_CHAT_ID` | **AI+ Brief** | 같은 봇이 관리자로 들어가 있는 **AI+ 채널 ID** (`@채널명` 또는 `-100...`) |

*(안전장치: `AI_TELEGRAM_CHAT_ID`가 비어 있으면 AI+ Brief는 AEC 채널로 섞여 나가지 않고 건너뜁니다.)*

### 봇이나 시크릿 이름을 나누고 싶을 때 (선택)
워크플로 코드 수정 없이 아래 시크릿만 추가하면 됩니다:

| Secret 이름 | 필수 여부 | 값 설명 |
| :--- | :---: | :--- |
| `AI_TELEGRAM_BOT_TOKEN` | 선택 | AI+ 채널에 별도 봇을 쓸 때 등록. 비워두면 `TELEGRAM_BOT_TOKEN`의 봇을 함께 사용 |
| `AEC_TELEGRAM_BOT_TOKEN` / `AEC_TELEGRAM_CHAT_ID` | 선택 | AEC 전용 시크릿 이름을 명시적으로 분리하고 싶을 때 사용 (설정 시 `TELEGRAM_*`보다 우선 적용) |

---

## 3단계: 수동 발송 및 운영 규칙

### GitHub에서 즉시 수동 발송
1. 저장소 상단 **`Actions`** 탭 → 좌측 **`Telegram Brief Notify`** 선택
2. 우측 **`Run workflow`** 클릭 (`target_file` 기본값: `latest-aec` → 가장 최근 AEC Brief)
   - **주의**: 실제 구독자 채널로 발송되고, 이어서 페이스북·링크드인까지 나갑니다. 텔레그램만 보내려면 `skip_sns`를 체크합니다.
3. 해당 에디션의 텔레그램 채널에 **1면 이미지 + 요약문 + [전문 읽기] [아카이브] 버튼**이 올라오는지 확인합니다.

### 로컬 미리보기 테스트 (API 호출 없음)
```bash
python3 .github/scripts/send_telegram_brief.py --dry-run AEC_Brief_02.html
```

### 자동 발송 규칙
- **신규 호 발행**: `main` 브랜치의 `_briefs/` 폴더에 올린 새 호는 업로드 직후가 아니라 **다음 06:54**에 `auto-publish.yml`이 페이스북·링크드인·카카오톡과 함께 발송합니다. 웹에 올라와 있고 공개 상태인 호만 나갑니다.
- **중복 방지**: 이미 채널로 나간 호는 자동으로 다시 보내지 않으며, 수정(`Modify`)해 푸시해도 발송되지 않습니다.
- **나간 메시지 고치기**: **Telegram Brief Notify**를 실행할 때 `edit_message_id`를 넣으면 새로 보내지 않고 기존 메시지를 수정합니다.
- **수정본 재발송**: `brief.yangkoon.com/admin`의 **SNS 배포** 버튼(페이스북·링크드인까지 함께 나감)이나 위의 수동 발송으로 보냅니다. 커밋 메시지로 재발송하는 기능은 없습니다.

업로드 직후 오는 발행인 확인용 텔레그램 알림은 이 채널 발송과 별개이며 `upload-notify.yml`이 보냅니다.
