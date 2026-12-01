package kr.ac.petlog;

import android.app.Activity;
import android.app.AlertDialog;
import android.app.DatePickerDialog;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.graphics.Color;
import android.os.Bundle;
import android.text.InputType;
import android.view.View;
import android.view.ViewGroup;
import android.view.WindowInsets;
import android.widget.*;
import org.json.JSONArray;
import org.json.JSONObject;
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;
import java.time.OffsetDateTime;
import java.time.ZoneId;
import java.time.format.DateTimeFormatter;
import java.util.ArrayList;
import java.util.Calendar;
import java.util.Locale;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class MainActivity extends Activity {
    private final ExecutorService network = Executors.newSingleThreadExecutor();
    private final ExecutorService images = Executors.newFixedThreadPool(2);
    private final ArrayList<JSONObject> records = new ArrayList<>();
    private LinearLayout root, content;
    private TextView status;
    private Api api;
    private TokenVault vault;
    private String username = "", date = "", kind = "", review = "";
    private int page = 1, generation = 0;
    private boolean hasNext = false;
    private JSONObject selected;
    private final int ink = Color.rgb(41,63,56), muted = Color.rgb(113,129,119), green = Color.rgb(45,100,82);

    @Override public void onCreate(Bundle state) {
        super.onCreate(state); vault = new TokenVault(this);
        if (android.os.Build.VERSION.SDK_INT >= 33) {
            getOnBackInvokedDispatcher().registerOnBackInvokedCallback(android.window.OnBackInvokedDispatcher.PRIORITY_DEFAULT, this::goBack);
        }
        if (state != null) { date=state.getString("date",""); kind=state.getString("kind",""); review=state.getString("review",""); }
        String token = vault.token();
        if (!token.isEmpty()) {
            try { api = new Api(vault.server(),token); connect(false); } catch (Exception ignored) { loginScreen(); }
        } else loginScreen();
    }
    @Override protected void onSaveInstanceState(Bundle state) {
        super.onSaveInstanceState(state); state.putString("date",date);state.putString("kind",kind);state.putString("review",review);
    }
    private int dp(int n) { return Math.round(n*getResources().getDisplayMetrics().density); }
    private TextView text(String value,int size,int color) {
        TextView view = new TextView(this);view.setText(value);view.setTextSize(size);view.setTextColor(color);view.setPadding(0,dp(5),0,dp(5));return view;
    }
    private Button button(String label, Runnable action) {
        Button view = new Button(this);view.setText(label);view.setTextColor(green);view.setAllCaps(false);view.setOnClickListener(v->action.run());return view;
    }
    private void frame(String title) {
        generation++; root = new LinearLayout(this);root.setOrientation(LinearLayout.VERTICAL);root.setBackgroundColor(Color.rgb(250,249,245));
        root.setPadding(dp(22),dp(22),dp(22),dp(12));setContentView(root);
        root.setOnApplyWindowInsetsListener((v,insets)->{
            if (android.os.Build.VERSION.SDK_INT>=30) {
                android.graphics.Insets bars=insets.getInsets(WindowInsets.Type.systemBars());
                root.setPadding(dp(22)+bars.left,dp(12)+bars.top,dp(22)+bars.right,dp(12)+bars.bottom);
            } else root.setPadding(dp(22),dp(30),dp(22),dp(16));
            return insets;
        });
        root.addView(text("petlog  펫로그", 21,green));root.addView(text(title,28,ink));
        status=text("",12,muted);root.addView(status);
        ScrollView scroll=new ScrollView(this);content=new LinearLayout(this);content.setOrientation(LinearLayout.VERTICAL);
        scroll.addView(content);root.addView(scroll,new LinearLayout.LayoutParams(-1,0,1));
        root.addView(text("2021105579 김승원  ·  "+java.time.ZonedDateTime.now(ZoneId.of("Asia/Seoul")).format(DateTimeFormatter.ofPattern("MM-dd HH:mm:ss")),10,muted));
    }
    private EditText input(String hint, String value, boolean password) {
        EditText field = new EditText(this);field.setSingleLine(true);field.setText(value);field.setHint(hint);field.setTextSize(14);
        field.setInputType(password?InputType.TYPE_CLASS_TEXT|InputType.TYPE_TEXT_VARIATION_PASSWORD:InputType.TYPE_CLASS_TEXT|InputType.TYPE_TEXT_VARIATION_URI);
        field.setImportantForAutofill(View.IMPORTANT_FOR_AUTOFILL_NO);return field;
    }
    private void loginScreen() {
        frame("오늘의 순간을 만나보세요");api=null;selected=null;records.clear();
        content.addView(text("서버 보안키로 내 반려동물 사진을 확인합니다.",14,muted));
        content.addView(text("서버 주소",13,ink));EditText server=input("https://계정.pythonanywhere.com",vault.server(),false);content.addView(server);
        content.addView(text("보안키",13,ink));EditText token=input("발급받은 보안키", "",true);content.addView(token);
        content.addView(button("연결하기",()->{
            try {api=new Api(server.getText().toString(),token.getText().toString());connect(true);}catch(Exception e){status.setText(e.getMessage());}
        }));content.addView(text("로컬 에뮬레이터: http://10.0.2.2:8000\n보안키는 기기 암호화 저장소에 보관합니다.",12,muted));
    }
    private void connect(boolean save) {
        if (status==null) frame("서버 연결 중");status.setText("서버와 연결하고 있습니다…");Api target=api;
        network.execute(()->{
            try {JSONObject me=target.json("GET","/api/me/",null); if(save)vault.save(target.origin,target.token);
                runOnUiThread(()->{if(api!=target||isDestroyed())return;username=me.optString("username");page=1;listScreen();load();});
            }catch(Exception e){runOnUiThread(()->{if(isDestroyed())return;loginScreen();status.setText("연결 실패. 주소와 보안키를 확인하고 재시도하세요.");});}
        });
    }
    private Spinner spinner(String[] labels,String[] values,String current) {
        Spinner view=new Spinner(this);view.setAdapter(new ArrayAdapter<>(this,android.R.layout.simple_spinner_dropdown_item,labels));
        for(int i=0;i<values.length;i++)if(values[i].equals(current))view.setSelection(i);return view;
    }
    private void listScreen() {
        selected=null;frame("우리 아이의 순간");status.setText(username+" · "+api.origin);
        LinearLayout toolbar=new LinearLayout(this);toolbar.addView(button(date.isEmpty()?"날짜 선택":date,()->{
            Calendar c=Calendar.getInstance();new DatePickerDialog(this,(v,y,m,d)->{date=String.format(Locale.ROOT,"%04d-%02d-%02d",y,m+1,d);page=1;listScreen();load();},c.get(Calendar.YEAR),c.get(Calendar.MONTH),c.get(Calendar.DAY_OF_MONTH)).show();
        }),new LinearLayout.LayoutParams(0,-2,1));
        toolbar.addView(button("오늘",()->{date=java.time.LocalDate.now(ZoneId.of("Asia/Seoul")).toString();page=1;listScreen();load();}));
        toolbar.addView(button("전체 날짜",()->{date="";page=1;listScreen();load();}));content.addView(toolbar);
        Spinner kinds=spinner(new String[]{"전체 동물","고양이","강아지"},new String[]{"","cat","dog"},kind);
        Spinner reviews=spinner(new String[]{"전체 상태","미확인","확인 완료"},new String[]{"","unread","reviewed"},review);
        LinearLayout filters=new LinearLayout(this);filters.addView(kinds,new LinearLayout.LayoutParams(0,dp(48),1));filters.addView(reviews,new LinearLayout.LayoutParams(0,dp(48),1));content.addView(filters);
        content.addView(button("사진 찾기 / 새로고침",()->{kind=new String[]{"","cat","dog"}[kinds.getSelectedItemPosition()];review=new String[]{"","unread","reviewed"}[reviews.getSelectedItemPosition()];page=1;load();}));
        LinearLayout rows=new LinearLayout(this);rows.setOrientation(LinearLayout.VERTICAL);rows.setTag("records");content.addView(rows);
        LinearLayout nav=new LinearLayout(this);nav.addView(button("이전",()->{if(page>1){page--;load();}}),new LinearLayout.LayoutParams(0,-2,1));
        nav.addView(button("다음",()->{if(hasNext){page++;load();}}),new LinearLayout.LayoutParams(0,-2,1));content.addView(nav);
        content.addView(button("연결 설정 / 로그아웃",()->{api=null;vault.clear();date="";kind="";review="";loginScreen();}));
    }
    private static String encode(String value) {
        try { return URLEncoder.encode(value,"UTF-8"); }
        catch (java.io.UnsupportedEncodingException impossible) { throw new AssertionError(impossible); }
    }
    private void load() {
        Api target=api;if(target==null)return;int id=++generation;
        String path="/api/events/?page="+page+"&date="+encode(date)+"&class_name="+encode(kind)+"&review_status="+encode(review);
        status.setText(username+" · "+target.origin+"\n사진을 불러오는 중…");
        network.execute(()->{
            try {JSONObject response=target.json("GET",path,null);JSONArray array=response.getJSONArray("results");ArrayList<JSONObject> loaded=new ArrayList<>();
                for(int i=0;i<array.length();i++)loaded.add(array.getJSONObject(i));
                runOnUiThread(()->{if(isDestroyed()||id!=generation||api!=target)return;records.clear();records.addAll(loaded);hasNext=!response.isNull("next");
                    status.setText(username+" · "+target.origin+"\n"+response.optInt("count")+"개 기록 · "+page+"페이지");renderRows(id,target);
                });
            }catch(Exception e){runOnUiThread(()->{if(!isDestroyed()&&id==generation){status.setText(e.getMessage()+"\n위의 새로고침 버튼으로 재시도하세요.");}});}
        });
    }
    private String captured(JSONObject event) {
        try{return OffsetDateTime.parse(event.optString("captured_at")).atZoneSameInstant(ZoneId.of("Asia/Seoul")).format(DateTimeFormatter.ofPattern("yyyy.MM.dd HH:mm:ss"));}
        catch(Exception ignored){return event.optString("captured_at");}
    }
    private void loadImage(ImageView image,JSONObject event,int generationId,Api target) {
        int eventId=event.optInt("id");image.setContentDescription(event.optString("title")+" 감지 사진");
        images.execute(()->{
            try{byte[] bytes=target.request("GET","/api/events/"+eventId+"/image/",null);
                BitmapFactory.Options opts=new BitmapFactory.Options();opts.inJustDecodeBounds=true;BitmapFactory.decodeByteArray(bytes,0,bytes.length,opts);
                opts.inSampleSize=1;while(Math.max(opts.outWidth,opts.outHeight)/opts.inSampleSize>1600)opts.inSampleSize*=2;
                opts.inJustDecodeBounds=false;Bitmap bitmap=BitmapFactory.decodeByteArray(bytes,0,bytes.length,opts);
                runOnUiThread(()->{if(!isDestroyed()&&generationId==generation&&api==target)image.setImageBitmap(bitmap);});
            }catch(Exception ignored){runOnUiThread(()->{if(!isDestroyed()&&generationId==generation){
                image.setContentDescription("사진 로딩 실패. 새로고침으로 재시도하세요.");
                status.setText(username+" · "+target.origin+"\n사진을 불러오지 못했습니다. 새로고침으로 재시도하세요.");
            }});}
        });
    }
    private void renderRows(int id,Api target) {
        LinearLayout rows=content.findViewWithTag("records");rows.removeAllViews();
        if(records.isEmpty())rows.addView(text("이 조건에 맞는 사진이 없어요.\n날짜나 필터를 바꿔 보세요.",17,muted));
        for(JSONObject event:records){LinearLayout row=new LinearLayout(this);row.setOrientation(LinearLayout.VERTICAL);row.setPadding(0,dp(16),0,dp(20));
            ImageView image=new ImageView(this);image.setScaleType(ImageView.ScaleType.CENTER_CROP);image.setBackgroundColor(Color.rgb(231,235,225));row.addView(image,new LinearLayout.LayoutParams(-1,dp(215)));
            row.addView(text(event.optString("title"),18,ink));row.addView(text(captured(event)+" · "+event.optString("zone_id"),12,muted));
            row.addView(text("reviewed".equals(event.optString("review_status"))?"확인 완료":"미확인",12,green));row.setOnClickListener(v->detailScreen(event));rows.addView(row);loadImage(image,event,id,target);
        }
    }
    private void detailScreen(JSONObject event) {
        selected=event;frame("감지 사진");status.setText(username+" · "+api.origin);int id=generation;Api target=api;
        content.addView(button("목록으로",()->{listScreen();load();}));ImageView image=new ImageView(this);image.setAdjustViewBounds(true);image.setScaleType(ImageView.ScaleType.FIT_CENTER);
        content.addView(image,new LinearLayout.LayoutParams(-1,dp(350)));loadImage(image,event,id,target);
        content.addView(text(event.optString("title"),23,ink));content.addView(text(captured(event)+"\n구역: "+event.optString("zone_id")+"\n신뢰도: "+String.format(Locale.ROOT,"%.3f",event.optDouble("confidence"))+"\nID: "+event.optInt("id"),14,muted));
        boolean reviewed="reviewed".equals(event.optString("review_status"));content.addView(text(reviewed?"확인 완료":"미확인",15,green));
        content.addView(button(reviewed?"미확인으로 되돌리기":"확인 완료로 저장",()->{
            status.setText("확인 상태를 저장 중…");network.execute(()->{try{JSONObject body=new JSONObject();body.put("review_status",reviewed?"unread":"reviewed");
                JSONObject updated=target.json("PATCH","/api/events/"+event.optInt("id")+"/",body);
                runOnUiThread(()->{if(!isDestroyed()&&generation==id&&api==target)detailScreen(updated);});
            }catch(Exception e){runOnUiThread(()->{if(!isDestroyed()&&generation==id)status.setText(e.getMessage()+" 다시 눌러 재시도하세요.");});}});
        }));content.addView(button("사진 다시 불러오기",()->detailScreen(event)));
    }
    private void goBack(){if(selected!=null){listScreen();load();}else finish();}
    // API 33+ uses the registered platform predictive-back callback above.
    @android.annotation.SuppressLint("GestureBackNavigation")
    @Override public void onBackPressed(){goBack();}
    @Override protected void onDestroy(){generation++;network.shutdownNow();images.shutdownNow();super.onDestroy();}
}
