# 실제 검증 결과

- Django 이벤트 API:22개 테스트 통과. Edge 상태·전송:16개 통과.
- PythonAnywhere HTTPS:12개 확인 통과. 이벤트 #6, UUID a17ddde1-8caf-498f-8b79-9a08262ff938.
- Android 실제 기기 계측:1개 전체 시나리오 통과. 첫 번째 사진 표시·상세·확인·오늘/동물 필터·빈 결과·인증 오류 확인.
- Android assembleDebug / assembleDebugAndroidTest / lintDebug 성공. Lint 오류0개, 경고7개.

커버리지: 문장+분기 합산 91.46%. 문장 394/423, 분기 77/92. 실제 coverage.py 원본은 coverage.json.

| 파일 | 합산 커버리지 |
|---|---|
| Edge_System/__init__.py | 100.0% |
| Edge_System/detection.py | 96.1% |
| Edge_System/outbox.py | 90.1% |
| Service_System/events/__init__.py | 100.0% |
| Service_System/events/admin.py | 100.0% |
| Service_System/events/apps.py | 100.0% |
| Service_System/events/models.py | 100.0% |
| Service_System/events/negotiation.py | 100.0% |
| Service_System/events/serializers.py | 87.2% |
| Service_System/events/signals.py | 91.7% |
| Service_System/events/views.py | 90.1% |

범위: events 앱과 Edge 상태·outbox 로직. YOLO 가중치·CLI·마이그레이션·테스트 코드는 제외. 실제 추론은 제공197프레임 영상으로 별도검증.
기존02 원본 실행은 자동등록9건, 같은 출력의 새 시간조건1건. 실제201 응답 유실 뒤 기존2건 / 신규1건.
실제119.125초 MP4는 전부 디코드 검증했고 PPTX 내부 바이트 일치를 확인. 최종 Microsoft PowerPoint 저장본에서 복구 경고 없는 열기, 일반 보기 시간 진행, 발표 모드 Space 시작과 실제 Edge 화면 프레임 진행을 확인했다. 조건대비표14행이 모두 보이고 채점 칸은 비어 있다. 문단 내용·사용한 원본 캡처·내장 MP4는 대조 검사했다.

2026-12-07 학생 직접 재현: 실제 터미널 캡처 및 생성 JSON 일치.197프레임 / 기존02 실제 게시9건(ID10~18) / 새 조건1건. 학생 제공 원본은 docs/evidence/student-legacy-run.png이며 SHA와 확인 범위는 student-observation.json에 기록했다.
