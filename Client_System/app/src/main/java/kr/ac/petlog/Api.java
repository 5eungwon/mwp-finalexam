package kr.ac.petlog;

import org.json.JSONObject;
import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URI;
import java.net.URL;
import java.nio.charset.StandardCharsets;

final class Api {
    final String origin, token;
    Api(String origin, String token) throws Exception {
        URI uri = new URI(origin.trim());
        boolean local = "localhost".equals(uri.getHost()) || "127.0.0.1".equals(uri.getHost()) || "10.0.2.2".equals(uri.getHost());
        if (uri.getHost() == null || uri.getUserInfo() != null || uri.getQuery() != null || uri.getFragment() != null ||
            !(uri.getPath().isEmpty() || uri.getPath().equals("/")) ||
            !("https".equals(uri.getScheme()) || ("http".equals(uri.getScheme()) && local))) {
            throw new Exception("HTTPS 서버 주소를 입력하세요. 로컬 개발은 10.0.2.2:8000을 사용합니다.");
        }
        this.origin = origin.trim().replaceAll("/+$", ""); this.token = token.trim();
        if (this.token.isEmpty() || this.token.contains("\n") || this.token.contains("\r")) throw new Exception("보안키를 입력하세요.");
    }
    byte[] request(String method, String path, JSONObject body) throws Exception {
        if (!path.startsWith("/api/") || path.startsWith("//") || path.contains("..")) throw new Exception("지원하지 않는 API 경로입니다.");
        HttpURLConnection conn = (HttpURLConnection) new URL(origin + path).openConnection();
        conn.setConnectTimeout(10000); conn.setReadTimeout(15000); conn.setInstanceFollowRedirects(false);
        // HttpURLConnection PATCH support differs between Android versions; use the platform method.
        conn.setRequestMethod(method); conn.setRequestProperty("Authorization", "Token " + token);
        conn.setRequestProperty("Accept", path.endsWith("/image/") ? "image/*" : "application/json");
        try {
            if (body != null) {
                byte[] bytes = body.toString().getBytes(StandardCharsets.UTF_8);
                conn.setDoOutput(true); conn.setRequestProperty("Content-Type", "application/json"); conn.setFixedLengthStreamingMode(bytes.length);
                try (java.io.OutputStream stream = conn.getOutputStream()) { stream.write(bytes); }
            }
            int code = conn.getResponseCode();
            if (code == 401 || code == 403) throw new Exception("인증에 실패했습니다. 보안키를 확인하고 다시 연결하세요.");
            if (code == 404) throw new Exception("사진을 찾을 수 없습니다. 목록을 새로고침하세요.");
            if (code < 200 || code >= 300) throw new Exception("서버 요청 실패 (HTTP " + code + ")");
            try (InputStream stream = conn.getInputStream(); ByteArrayOutputStream output = new ByteArrayOutputStream()) {
                byte[] buffer = new byte[8192]; int size;
                while ((size = stream.read(buffer)) != -1) {
                    if (output.size() + size > 16 * 1024 * 1024) throw new Exception("응답 크기가 너무 큽니다.");
                    output.write(buffer, 0, size);
                }
                return output.toByteArray();
            }
        } finally { conn.disconnect(); }
    }
    JSONObject json(String method, String path, JSONObject body) throws Exception {
        return new JSONObject(new String(request(method, path, body), StandardCharsets.UTF_8));
    }
}
