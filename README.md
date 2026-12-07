# 펫로그 · 모바일 웹서비스 기말 프로젝트

2021105579 김승원. YOLOv5가 반려동물의 관심 구역 진입을 감지하고, Django 서버에 사진을 등록하면 Java Android 앱에서 조회·확인합니다.

실제 완료 상태와 제출 전 남은 증빙은 [제출 점검표](docs/submission-checklist.md)를 기준으로 확인하세요. 계획서·보고서 양식의 요구를 [요구사항 점검](docs/requirements-audit.md)에 정리했습니다.

## 공개 제출 파일

2026-12-07 사용자의 전체 공개 승인에 따라 소스·보고서·실제 촬영 영상·실행 캡처·APK를 함께 제공합니다.

- [최종 보고서](<FinalTerm 보고서.pptx>)
- [전체 제출 ZIP](deliverables/펫로그_제출물.zip)
- [119초 실제 실행 데모](deliverables/demo.mp4)
- [직접 촬영한 입력 영상](deliverables/input.mp4)
- [Android 설치 APK](deliverables/PetLog-debug.apk)
- [개발 이력 Git 번들](deliverables/source-history.bundle)

Git 번들은 공개 산출물을 추가하기 전 개발 이력의 스냅샷입니다. 이후 공개·제출 문서 갱신 이력은 이 저장소에서 확인할 수 있습니다. 비밀번호·보안키·DB·실행 중 저장되는 비공개 사진은 포함하지 않습니다. 모델 가중치는 README의 다운로드 명령으로 설치합니다.

```text
ROOT/
├── Edge_System/       # YOLOv5n ONNX, COCO 80클래스, 점유 상태, HTTP outbox
├── Service_System/    # Django, 인증 이벤트·비공개 이미지 API, 웹 사진 관리
├── Client_System/     # Java Android Native App / Gradle
├── FinalTerm 보고서.pptx
├── url.txt
├── docs/              # 원본 캡처·자동 검증 결과·기존 코드 비교
├── scripts/           # 실제 영상 측정·Android 검증·배포·보고서 생성
└── reference_code/    # 기존 과제02 비교용 원본, 실행 제품과 분리
```

## 서버 실행 (Python 3.12)

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
export DJANGO_DEBUG=1
.venv/bin/python Service_System/manage.py migrate

# 최소 12자 비밀번호를 직접 입력. 값은 Git·명령행 인자에 넣지 않습니다.
read -s PETLOG_DEMO_PASSWORD
export PETLOG_DEMO_PASSWORD
mkdir -p .build/private
.venv/bin/python Service_System/manage.py provision_user petlog5579 --token-file .build/private/token
unset PETLOG_DEMO_PASSWORD

.venv/bin/python Service_System/manage.py runserver 127.0.0.1:8000
```

웹 `http://127.0.0.1:8000`에서 개인 파일에 발급된 보안키로 연결합니다. 새 로컬 계정은 기존 사용자의 비밀번호를 바꾸지 않습니다. 로컬 DB·사진·키는 Git에서 제외합니다. HTTP는 로컬 개발에만 사용하고 클라우드에는 HTTPS를 사용합니다.

## Edge 실행

```sh
.venv/bin/python -m Edge_System.download_model
export PETLOG_SERVER_URL=http://127.0.0.1:8000
export PETLOG_API_TOKEN="$(cat .build/private/token)"
.venv/bin/python -m Edge_System.run --source /본인/촬영영상.mp4 --preview
# 웹캠: --source 0. macOS 카메라 권한은 본인이 허용해야 합니다.
unset PETLOG_API_TOKEN
```

`Edge_System/config.example.json`의 classes(cat/dog), 정규화 ROI[x1,y1,x2,y2], zone_id, confidence, consecutive_frames, absence_seconds, student_tag를 조정합니다. COCO 80클래스를 모두 추론하며 기록 대상만 후처리에서 선택합니다. bbox 중심점이 구역 안에 있고 신뢰도 0.5 이상이 연속 3프레임이면 1회 등록합니다. 3초 미감지 후 다음 진입을 허용합니다. 개별 동물 신원은 추적하지 않습니다.

실패 전송은 서버·보안키 해시에 묶인 `Edge_System/outbox/`에 보존합니다. 재시도는 최대 5회, 2/4/8/16/32초 간격입니다. 400·401·403·409 등 영구 오류는 보존 후 중단하고 원인 수정 후 `--flush-only --retry-failed`로 재시도합니다. 다른 계정 키로 바꾸면 이전 대기열을 자동 전송하지 않습니다. 장시간 네트워크 중단 시 디스크 사용량을 관리해야 합니다.

녹화 입력의 captured_at은 재생 시작 시각 + 영상 프레임 시각입니다. 원래 촬영 날짜를 추정하지 않습니다. 실제 웹캠은 현재 시각을 사용합니다.

공식 모델은 YOLOv5n v7.0 ONNX이며 SHA-256 `04f0e55c26f58d17145b36045780fe1250d5bd2187543e11568e5141d05b3262`를 검증합니다. [공식 릴리스](https://github.com/ultralytics/yolov5/releases/tag/v7.0), [라이선스](reference_code/YOLOv5-LICENSE.txt). 가중치는 Git에 넣지 않습니다. OpenCV DNN을 사용해 PyTorch 설치가 필요하지 않습니다.

## Android 실행

Android Studio에서 `Client_System/`을 열고 SDK 36 / JDK 17 이상을 사용합니다. applicationId는 `kr.ac.petlog`입니다.

```sh
cd Client_System
./gradlew :app:assembleDebug :app:lintDebug
```

APK: `Client_System/app/build/outputs/apk/debug/app-debug.apk`. 서버 주소·보안키를 앱에서 입력합니다. 에뮬레이터는 `http://10.0.2.2:8000`, 클라우드는 `https://asdfgh0986.pythonanywhere.com`입니다. debug 앱도 HTTP는 루프백/에뮬레이터 호스트에만 허용합니다. release는 HTTPS만 허용합니다. 보안키는 AndroidKeyStore AES/GCM으로 암호화하고 백업에서 제외합니다.

앱은 인증된 사진 목록·페이지·상세를 제공하며 날짜/종류/확인 상태를 서버로 전달합니다. 확인 완료 저장은 PATCH로 서버에 반영합니다. 통신·이미지 오류는 새로고침/재시도로 복구합니다.

## API

이벤트 API는 `Authorization: Token <보안키>` 헤더를 사용합니다. 웹 갤러리는 보안키로 로그인한 뒤 별도 세션을 사용합니다. 사진은 인증 후 조회합니다.

| 경로 | 동작 |
|---|---|
| POST `/api/auth/token/` | username/password로 키 발급. 기존 키 유지 |
| GET `/api/me/` | 계정과 서버 시각 확인 |
| POST `/api/events/` | multipart: client_event_id(UUID), title, captured_at(시간대 포함), class_name, confidence, zone_id, image |
| GET `/api/events/?date=2026-12-01&class_name=dog&review_status=unread&zone_id=rest&page=1` | 한국 시간 날짜·종류·상태·구역, 최신순 페이지 목록 |
| GET `/api/events/{id}/image/` | 소유권 검사 후 JPEG/PNG. `Accept: image/*` 지원 |
| PATCH `/api/events/{id}/` | `{"review_status":"reviewed"}` 또는 unread만 허용 |
| DELETE `/api/events/{id}/` | 본인 기록·파일 삭제 |
| `/api/posts/` | 수동 사진 게시·페이지 목록·수정·삭제 |
| `/api_root/Post/` | 공통평가01의 배열 응답·필드명을 유지하는 호환 경로 |

신규 이벤트 201, 동일 내용 UUID 재전송 200/기존 ID, 같은 UUID의 다른 내용 409. 사용자별 UUID 유일성으로 다른 사용자 간 데이터가 섞이지 않습니다. 익명 요청 401, 타인 ID 접근 404, 잘못된 필터/메타데이터 400. 업로드는 JPEG/PNG 10MB·2400만 화소 이하입니다. 과거 과제의 공개 미디어 접근은 보호된 이미지 경로로 강화했으므로 옛 클라이언트의 이미지 로더에는 토큰 전달이 필요합니다.

## 검증

```sh
export DJANGO_DEBUG=1
.venv/bin/coverage run Service_System/manage.py test events
.venv/bin/coverage run --append -m unittest discover -s Edge_System/tests
.venv/bin/coverage html
.venv/bin/coverage report

# 본인 영상의 0→1 규칙과 시간 조건 비교
.venv/bin/python -m scripts.compare_video /본인/촬영영상.mp4

# 선택: Android 계측 테스트 (실제 서버와 에뮬레이터 실행 필요)
cd Client_System
./gradlew :app:assembleDebugAndroidTest
cd ..
.venv/bin/python scripts/run_android_integration.py
```

커버리지 범위는 서버 events 앱과 Edge 상태·전송 로직이며 YOLO 모델·CLI·마이그레이션·테스트 자체는 제외합니다. 실제 모델은 별도로 사용자 제공 영상에서 검증합니다. 캡처 PNG는 실행 중인 브라우저/Android framebuffer 원본입니다. 로그 파일을 연 화면이나 합성 UI를 실행 캡처로 사용하지 않습니다.

## 환경변수 (이름만 기재)

| 이름 | 용도 |
|---|---|
| DJANGO_SECRET_KEY | 운영 필수 비밀키 |
| DJANGO_DEBUG | 로컬 1, 운영 0 |
| DJANGO_ALLOWED_HOSTS | 허용 호스트, 쉼표로 구분 |
| DJANGO_CSRF_TRUSTED_ORIGINS | HTTPS 웹 로그인 출처 |
| DJANGO_SECURE_SSL_REDIRECT | 운영 HTTPS 강제 |
| PETLOG_DB_PATH / PETLOG_MEDIA_ROOT | DB / 비공개 사진 경로 |
| PETLOG_SERVER_URL / PETLOG_API_TOKEN | Edge 서버 / 앱 보안키 |
| PETLOG_DEMO_PASSWORD | 로컬 계정 최초 생성에만 사용 |
| ANDROID_HOME / JAVA_HOME | Android 빌드·계측 환경 |

PythonAnywhere 배포 도구는 명시적으로 허용된 `.build/private/pythonanywhere-token`에서 관리 API 키를 읽습니다. 소스·원격 명령·로그에는 키를 넣지 않습니다. [배포 및 복구](docs/PYTHONANYWHERE.md), [기존 코드 차이](docs/code-provenance.md), [AI 활용 기록](docs/ai-usage.md), [실제 오류 해결](docs/troubleshooting.md)를 확인하세요.

## 실제 제출 파일과 재현

`deliverables/펫로그_제출물.zip`에 소스·보고서·119초 데모·APK·제공 입력 영상을 묶습니다. 비공개 접속 정보와 DB는 제외합니다. `deliverables/input.mp4`는 제공된197프레임 입력이며 사용자의 승인으로 공개 Git에도 포함합니다. 모델을 받은 뒤 `--source deliverables/input.mp4`로 같은 검증을 재현할 수 있습니다. 조회용 키는 로컬 `.build/private/조회용접속.txt`에서 확인해 별도로 전달합니다.

기존02 실행 비교는 제품 코드와 별도입니다. 필요할 때만 다음 명령을 실행합니다.

```sh
.venv/bin/python -m pip install PyJWT==2.15.1
.venv/bin/python scripts/prepare_legacy.py
.venv/bin/python .build/legacy-service/manage.py runserver 127.0.0.1:8001 --noreload
# 별도 터미널
.venv/bin/python -m scripts.run_legacy_baseline
```

원본 전환·outbox·Django 코드는 수정하지 않고 ONNX 추론 출력과5579 제목만 연결합니다. 원본 자동등록9건과 같은 출력의 신규조건1건을 실제 확인했습니다. 학생 직접 관찰·구두 설명 준비와 AI 검증을 구분한 최종 상태는 제출 점검표를 확인하세요.
