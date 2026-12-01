# 실제 개발 중 문제 해결 기록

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
