# 실제 개발 중 문제 해결 기록

## Android에서 사진이 빈 화면으로 표시됨 (실제 연동에서 발견)

- 증상: 목록 텍스트·확인 상태 저장은 성공하지만 사진이 비어 보임. `docs/evidence/android-image-before-fix.png`는 당시 실제 에뮬레이터 캡처.
- 원인: Android가 `Accept: image/*`를 전송하는데 DRF 기본 JSON 렌더러 협상이 FileResponse 실행 전에 HTTP 406을 반환. 실제 Django 요청 로그로 발견.
- 수정: `events/negotiation.py`의 PrivateImageNegotiation을 이미지 action에만 적용. 사진은 FileResponse의 image/jpeg 또는 image/png로 응답하고 인증 오류는 JSON으로 반환.
- 검증 강화: Django 이미지 테스트에 image/* 헤더를 추가하고, Android 계측 테스트는 ImageView drawable을 확인한 뒤 실제 기기 화면을 캡처.

## 잘못된 PATCH 요청이 500 오류를 발생

- 재현: `test_patch_restricts_fields`에서 `{"title":"tampered"}` 전송.
- 실제 최초 실행: Django 20개 테스트 중 1개 오류. `ValueError: dictionary update sequence element #0 has length 26; 2 is required`.
- 원인: `ReviewSerializer.to_internal_value()`에서 문자열로 ValidationError를 발생시켰다. ModelSerializer의 errors는 필드 사전을 기대하므로 list 형태 오류를 ReturnDict로 변환하다 예외가 발생했다.
- 수정: `Service_System/events/serializers.py`, `ReviewSerializer.to_internal_value`에서 `{'non_field_errors': ['review_status만 수정할 수 있습니다.']}` 반환.
- 확인: 동일 테스트를 포함한 20개 전체 통과. 잘못된 수정 3가지가 모두 HTTP 400.
- 학생이 직접 발견/수정했다는 뜻은 아니다. Codex가 구현·실행·수정한 과정이며 AI 활용 기록에 포함한다.

## Android 26 호환성과 최신 뒤로가기

- 최초 assembleDebug 성공 후 lintDebug 5 errors.
- `URLEncoder.encode(String, Charset)`는 API 33 필요. UTF-8 문자열 오버로드로 변경.
- network_security_config의 includeSubdomains 명시.
- Android 33+ 플랫폼 OnBackInvokedCallback 등록, 구버전에는 onBackPressed 유지.
- 수정 후 assembleDebug/lintDebug 성공. 한국어 UI의 문자열 리소스 관련 경고는 최종 Lint 보고서에 남긴다.

## 목록 캡처가 최신 사진 로딩 전에 실행됨

- 실제 렌더 검수에서 최신 이벤트 카드 사진은 빈 배경이고 뒤의 다른 카드 사진만 먼저 도착한 캡처를 발견했다.
- 원인: 계측 테스트의 hasPhoto가 어느 ImageView 하나만 표시돼도 성공해, 최신 카드의 네트워크 완료를 보장하지 않았다.
- 수정: 화면의 첫 ImageView drawable을 확인하고 UI 렌더링 후 원본 framebuffer를 캡처한다. 목록·상세·필터의 최신 사진까지 이 기준으로 다시 검증한다.
- 화면을 합성하거나 빈 부분에 사진을 덧붙이지 않고 실제 실행 캡처·Android 영상 구간을 다시 생성한다.


## 최종 PowerPoint 복구 경고와 발표 영상 시작

LibreOffice 렌더가 통과해도 PowerPoint에서 복구 경고가 남았다. 불필요한 문단 끝 속성과 빈 run을 정리하고 XML 공백 보존을 명시해 경고 없이 열기를 확인했다. 영상은 일반 보기에서는 재생되지만 발표 모드 기본 트리거가 빠져 있어, PowerPoint에서 마우스 클릭 시 재생으로 설정하고 적용 완료 후 저장했다. 발표 모드 Space 입력에서 실제 Edge 녹화 프레임이 진행함을 확인했다. 최종 제출본은 이 PowerPoint 저장본이며 원본 문단·사용 캡처·119.125초 MP4 바이트도 보존했다.
