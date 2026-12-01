# PythonAnywhere 배포

공식 절차: https://help.pythonanywhere.com/pages/DeployExistingDjangoProject/

펫로그는 `~/petlog-final/releases/<timestamp>/Service_System`에 소스, `~/petlog-final/data`에 DB/비공개 사진을 둔다. 이전 과제의 소스·DB·미디어를 덮어쓰지 않는다.

1. 로컬 `python scripts/package_service.py`로 소스 전용 ZIP 생성.
2. PythonAnywhere Files에 업로드하고 Bash 콘솔에서 별도 릴리스 폴더로 압축 해제.
3. 별도 가상환경에 Service_System/requirements.txt 설치. 디스크 제한 시 기존 환경의 Django/DRF/Pillow 버전이 요구 범위와 일치하는지 확인한 후 패키지를 수정하지 않고 재사용 가능.
4. 신규 앱 보안키 `seed-private.json`은 권한 600으로 `~/petlog-final/`에 임시 배치. `deploy/prepare.py`가 계정을 준비한 뒤 seed 파일 제거. 저장소에 포함하지 않음.
5. 해당 Python으로 `deploy/prepare.py` 실행. migrate, collectstatic, check --deploy 및 새 WSGI 생성.
6. 기존 WSGI, Web 설정, 정적 매핑을 먼저 `~/petlog-final/backups/<timestamp>/`에 백업.
7. Web Source/Working directory를 새 소스로, Virtualenv를 검증한 환경으로 지정하고 WSGI를 새 파일 내용으로 교체.
8. `/static/`는 새 staticfiles로 지정. 비공개 사진을 정적 매핑으로 추가하지 않음. 기존 `/media/`는 이전 과제 경로로 보존하며 새 private_media와 연결하지 않음.
9. Reload 후 HTTPS 로그인, 익명401, Edge 실제 영상 전송, Android 동일 ID 조회, 타인 사진404 검증. 실패하면 WSGI/Web/정적 설정을 백업으로 복원하고 Reload.

채점 종료일까지 서비스를 유지해야 한다. Web 화면에서 무료 웹앱 만료일을 확인하고 연장한다. 실제 배포 상태와 경로는 `docs/verification/deployment.json`에 기록한다.
