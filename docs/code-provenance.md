# 기존 과제와 신규 작성 범위

기존 소스는 로컬 `mwp-middle01/mwp-middleexam01`, `mwp-middle02/mwp-middleexam02`에서 읽기 전용으로 비교했다. 기존 저장소/배포를 변경하지 않았다.

| 구분 | 과거 구현 | 이번 구현과 차이 |
|---|---|---|
| 모델 | 02의 YOLOv5n ONNX, COCO 80클래스 | 기본 요구조건이며 신규 기능으로 세지 않음 |
| ROI | 02의 사각 영역, 발밑 중심점 검사 | 기본 관심 구역을 유지. 이번에는 bbox 중심점 검사. ROI 자체를 신규 기능으로 주장하지 않음 |
| Change Detection | 02의 클래스 0→1, 즉시 미점유 복귀 | F1은 3프레임 연속 + 3초 미감지 조건으로 짧은 가림 후 반복 이벤트를 억제 |
| 실패 전송 | 02의 디스크 대기/재전송. 응답 유실 시 중복 가능 | F2는 서버 owner+UUID 유일성, 재전송 200 응답, 다른 payload 409. 횟수 제한/재시도 간격 추가 |
| 검색·확인 | 02의 검색/미확인/확인 처리 | 확인 UI는 기본 기능. F3는 구조화한 동물 종류와 날짜를 결합하는 검색만 신규 범위로 산정 |
| 인증/사진 | 01·02 인증, 업로드, 목록 | Django/DRF 패턴을 참고하고 이벤트 전용 API와 비공개 인증 이미지 경로를 새로 작성 |
| Android | 02 Java, ExecutorService/Handler, 설정·목록 | 동일 패턴을 참고. 펫로그 Activity/Api/TokenVault는 새로 작성. AndroidKeyStore에 토큰 암호화 |
| 빌드 | 02 Gradle 8.14.3 wrapper / AGP 8.11 | wrapper 4개 파일 재사용. 앱 ID/소스/설정 새로 작성 |

비교용 원본 `reference_code/assessment02`는 실행 제품과 분리해 보존했다. YOLOv5 공식 모델·원본은 upstream 라이선스를 따른다. 관련 공식 출처: https://github.com/ultralytics/yolov5/tree/v7.0

새 기능 인정 여부는 최종 채점자의 판단이다. 문서의 새 기능 개수와 실제 새로 작성한 범위를 동일하게 유지한다.
