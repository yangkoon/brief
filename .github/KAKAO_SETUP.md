# 브리프 카카오톡 '나에게 보내기' 자동 발송 설정 가이드

`main` 브랜치에 새로운 브리프 파일(`AEC_Brief_XX.html`, `AI+_Brief_XX.html`)을 올리면 **다음 06:54**에 카카오톡 **나와의 채팅방**으로 표지 지표·1면 톱 헤드라인·바로가기 버튼이 자동 발송됩니다. 전체 흐름은 [저장소 안내](README.md)에 있습니다.

---

## 1단계: Kakao Developers 앱 생성 및 설정 (최초 1회, 약 3분)

1. [Kakao Developers 콘솔](https://developers.kakao.com/console/app)에 접속해 **[앱 생성]** 클릭 (이름 예: `Yangkoon Brief`)
2. 생성된 앱 선택 후 좌측 **`[앱] > [플랫폼 키]`** (구 UI: `앱 설정 > 앱 키`) 이동:
   - **`REST API 키`** 항목의 32자리 영문+숫자 키(예: `a1b2c3d4e5f6...`)를 복사합니다.
     *(주의: 상단의 6~7자리 숫자 `앱 ID`나 `네이티브 앱 키`, `JavaScript 키`, `어드민 키`가 아닙니다.)*
   - **`REST API 키` 상세 설정**(또는 `[카카오 로그인] > [리다이렉트 URI]`)에서 **리다이렉트 URI**에 아래 주소를 등록합니다:
     ```text
     https://localhost:5000/oauth
     ```
3. **웹 도메인 등록** (`[앱] > [제품 링크 관리] > [웹 도메인]`):
   - 아래 두 주소를 모두 등록합니다 (등록된 도메인으로만 카톡 버튼 링크가 열립니다):
     ```text
     https://brief.yangkoon.com
     https://yangkoon.github.io
     ```
4. **카카오 로그인 활성화** (`[카카오 로그인] > [설정]` 또는 `[카카오 로그인] > [사용 설정]`):
   - **활성화 설정**: `ON`
5. **동의항목 설정** (`[카카오 로그인] > [동의항목]`):
   - **`카카오톡 메시지 전송 (talk_message)`** → **[설정]** 클릭 → **`이용 중 동의`** 선택 후 저장

---

## 2단계: 최초 1회 Refresh Token 발급

### 방법 A: 내장 스크립트 사용 (권장)
```bash
# 1) 로그인 동의 URL 출력 (꺽쇠 < > 없이 32자리 REST API 키만 입력)
python3 .github/scripts/send_kakao_brief.py --print-auth-url --client-id 여기에_32자리_REST_API_키_입력
```
출력된 URL을 브라우저로 열어 카카오 로그인 및 **카카오톡 메시지 전송** 체크 후 동의합니다.
이동된 브라우저 주소창(`https://localhost:5000/oauth?code=XXXXXX`, 페이지 연결 실패 화면이 떠도 정상)에서 `code=` 뒤 문자열을 복사한 뒤:

```bash
# 2) Refresh Token 발급
python3 .github/scripts/send_kakao_brief.py --client-id 여기에_32자리_REST_API_키_입력 --exchange-code 복사한_CODE_입력
```

### 방법 B: 스크립트 없이 curl 한 줄로 발급
1. 브라우저에서 아래 주소 접속 (**주의: `<` `>` 꺽쇠까지 모두 지우고** 32자리 REST API 키만 넣어야 합니다):
   ```text
   https://kauth.kakao.com/oauth/authorize?client_id=여기에32자리REST_API키만입력&redirect_uri=https://localhost:5000/oauth&response_type=code&scope=talk_message
   ```
   - 올바른 예: `...authorize?client_id=3f8a9c12b4d5e6f7a8b9c0d1e2f3a4b5&redirect_uri=...`
   - 잘못된 예(`KOE101` 발생): `...authorize?client_id=<3f8a9c12...>&redirect_uri=...` 또는 숫자 `앱 ID` 입력
2. 주소창의 `code=` 뒷부분만 복사 후 터미널에서 실행:
   ```bash
   curl -s -X POST "https://kauth.kakao.com/oauth/token" \
     -d "grant_type=authorization_code" \
     -d "client_id=여기에32자리REST_API키만입력" \
     -d "redirect_uri=https://localhost:5000/oauth" \
     -d "code=복사한CODE만입력"
   ```
   응답 JSON의 `"refresh_token"` 값을 복사합니다.
   *(만약 `KOE010 Bad client credentials` 오류가 뜨면 `[앱] > [플랫폼 키] > [REST API 키]`에서 클라이언트 시크릿이 켜져 있는 것이므로 `-d "client_secret=시크릿코드"`를 한 줄 추가하세요.)*

---

## 3단계: GitHub Secrets 등록

GitHub 저장소의 **`Settings` → `Secrets and variables` → `Actions` → `New repository secret`** 에서 등록합니다:

| Secret 이름 | 필수 여부 | 값 설명 |
| :--- | :---: | :--- |
| `KAKAO_REST_API_KEY` | **필수** | 1단계에서 복사한 카카오 앱 **REST API 키** |
| `KAKAO_REFRESH_TOKEN` | **필수** | 2단계에서 발급받은 **`refresh_token`** |
| `KAKAO_CLIENT_SECRET` | 선택 | 카카오 콘솔 `[카카오 로그인] > [보안]`에서 Client Secret을 **사용함**으로 켠 경우에만 등록 |
| `GH_SECRET_PAT` | **필수** | 카카오가 새로 주는 Refresh Token을 저장하는 데 쓰는 GitHub Fine-grained personal access token. 저장소는 `yangkoon/brief`만, 권한은 `Secrets: Read and write`만 줍니다 |


> **`GH_SECRET_PAT`가 꼭 필요한 이유**: Refresh Token(60일)의 남은 기간이 1개월 아래로 내려가면, 카카오는 다음 발송 때 새 토큰을 주고 이전 토큰을 못 쓰게 만듭니다. 새 토큰을 저장하지 못하면 그다음 발송부터 모두 실패합니다(2026-12-27에 실제로 일어남). `GH_SECRET_PAT` 자체에도 만료일이 있으니 날짜를 적어 두세요.

---

## 토큰이 끊겼을 때 (KOE322)

발송이 `KOE322`로 실패하면 아래 순서로 다시 연결합니다. 휴대폰 브라우저에서도 할 수 있습니다.

1. `GH_SECRET_PAT`가 없거나 만료됐으면 [GitHub 토큰 만들기](https://github.com/settings/personal-access-tokens/new)에서 새로 만들어 위 3단계대로 등록합니다.
2. [Kakao Developers 콘솔](https://developers.kakao.com/console/app)에서 앱의 **REST API 키**를 복사해, 2단계 방법 B의 1번 주소에 넣어 엽니다.
3. 동의하면 `https://localhost:5000/oauth?code=...` 주소로 넘어가며 연결할 수 없다는 화면이 나옵니다. 정상입니다. **주소 전체**를 복사합니다.
4. 저장소의 **Actions → KakaoTalk Token Reconnect → Run workflow**에 붙여 넣고 바로 실행합니다. code는 잠시 뒤 만료되고 한 번만 쓸 수 있습니다.
5. 초록색으로 끝나면 `brief.yangkoon.com/admin`의 **카카오톡** 버튼으로 못 보낸 호를 보냅니다.

---

## 4단계: 즉시 테스트 및 동작 규칙

### 수동 테스트 발송
1. GitHub 저장소 상단 **`Actions`** 탭 → 좌측 **`KakaoTalk Brief Notify`** 선택
2. 우측 **`Run workflow`** 클릭 (`target_file`: `latest` 또는 `AI+_Brief_02.html`)
3. 내 카카오톡 **나와의 채팅방**에 카드 메시지가 도착하는지 확인!

### 자동 발송 규칙
- **신규 호 발행**: `main` 브랜치의 `_briefs/` 폴더에 올린 새 호는 **다음 06:54**에 `auto-publish.yml`이 텔레그램·페이스북·링크드인과 함께 카카오톡으로 발송 (업로드 직후 카카오톡 알림은 2026-12-27에 없앰)
- **접속 실패**: 카카오 서버에 연결하지 못하면 `auto-publish.yml`이 새 실행을 시작해 다른 서버에서 카카오톡만 다시 보냄(최대 4대). 4대 모두 실패하면 실패로 기록하고 다음 06:54에 다시 시도. 새 토큰을 받았으면 저장한 뒤에 다시 시도하며, 저장하지 못하면 멈춤
- **중복 방지**: 이미 카카오톡으로 나간 호는 자동으로 다시 보내지 않으며, 단순 수정(`Modify`)도 발송 대상이 아님
- **수정본 재발송**: `brief.yangkoon.com/admin`의 **카카오톡** 버튼이나 위의 수동 실행으로 보냄. 커밋 메시지의 `[발송]`·`[kakao]`는 미리보기 이미지만 다시 만듦
