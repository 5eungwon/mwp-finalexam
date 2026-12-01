# AI 활용 기록

- 도구: OpenAI Codex.
- 맡긴 범위: 계획서/보고서 XML 내용 확인, 이전 과제 소스 비교, Edge_System 감지/재전송, Service_System 이벤트/인증 이미지/웹, Client_System Java 앱/계측 테스트, 배포 도구, 보고서 작성.
- Codex 검증: Django 자동 테스트, Edge 단위 테스트, 사용자 제공 실제 영상 YOLOv5 추론, HTTP 자동 업로드, Android 빌드·Lint·계측, 실행 화면 캡처 및 PPTX 구조/시각 검사.
- Codex 수정: 잘못된 PATCH ValidationError 형태, Android API 26 URL 인코딩, 최신 뒤로가기 콜백, 네트워크 보안 설정. 실제 원인/재현은 troubleshooting.md 참조.
- 학생이 직접 한 것으로 확인 가능한 내용: 계획서 제공, 본인 컴퓨터의 영상 위치 안내, 배포처 선택, PythonAnywhere 직접 로그인.
- 학생의 코드 직접 검토·수정·구두 설명 연습: 아직 확인하지 않음. AI가 수행한 테스트나 수정을 학생이 직접 수행했다고 쓰지 않음.

제출 전 학생이 직접 코드를 읽고 설명할 항목: 클래스 점유와 개체 추적의 차이, 3프레임/3초 상태 전환, owner+UUID 제약과 200/201/409 응답, 비공개 이미지 소유권 검사, Android 비동기 처리/토큰 암호화, 날짜의 Asia/Seoul 기준.

실제 증빙 보강: 사용자가 macOS 캡처 명령·ffmpeg·ADB 사용을 지정했다. Codex가 직접 실행 창을 캡처하고, 실제201 응답 유실을 발생시켜 이전02 원본 코드의 중복 저장과 신규 UUID 재전송의 차이를 비교했다. 이전 코드의 JWT 헤더만 현재 Token API에 맞춘 어댑터를 사용하며 그 차이를 기록했다.

최종 형식 검증: PowerPoint 호환 사본 비교로 글머리표 중복·OPC 네임스페이스 표기 문제를 확인해 수정했다. Mac 한글 글꼴을 명시한 LibreOffice36쪽 렌더에서 표 잘림과 캡처 겹침을 수정했다. 원본 PNG·내장 MP4 바이트 및 키 미포함을 검사했다. 최종 PowerPoint 앱의 영상 재생 클릭은 UI 연결 오류로 확인하지 못했다.
