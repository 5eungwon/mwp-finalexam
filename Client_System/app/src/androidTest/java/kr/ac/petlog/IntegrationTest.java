package kr.ac.petlog;

import android.graphics.Bitmap;
import android.test.ActivityInstrumentationTestCase2;
import android.view.View;
import android.view.ViewGroup;
import android.widget.Button;
import android.widget.EditText;
import android.widget.TextView;
import android.widget.ImageView;
import android.widget.Spinner;
import org.json.JSONObject;
import java.io.File;
import java.io.FileOutputStream;
import java.nio.file.Files;

/** Real device UI integration against the running server, never a mock screen. */
@SuppressWarnings("deprecation")
public class IntegrationTest extends ActivityInstrumentationTestCase2<MainActivity> {
    private boolean demo;
    public IntegrationTest(){super(MainActivity.class);}
    private View find(View view, String text) {
        if(view instanceof TextView && ((TextView)view).getText().toString().contains(text))return view;
        if(view instanceof ViewGroup){ViewGroup group=(ViewGroup)view;for(int i=0;i<group.getChildCount();i++){View found=find(group.getChildAt(i),text);if(found!=null)return found;}}
        return null;
    }
    private EditText[] inputs(View view) {
        java.util.ArrayList<EditText> result=new java.util.ArrayList<>();collect(view,result);return result.toArray(new EditText[0]);
    }
    private void collect(View view,java.util.ArrayList<EditText> out){if(view instanceof EditText)out.add((EditText)view);if(view instanceof ViewGroup){ViewGroup g=(ViewGroup)view;for(int i=0;i<g.getChildCount();i++)collect(g.getChildAt(i),out);}}
    private View waitText(MainActivity activity,String text) throws Exception {
        for(int i=0;i<150;i++){
            getInstrumentation().waitForIdleSync();View[] result=new View[1];getInstrumentation().runOnMainSync(()->result[0]=find(activity.getWindow().getDecorView(),text));
            if(result[0]!=null)return result[0];Thread.sleep(200);
        }
        throw new AssertionError("UI did not show: "+text);
    }
    private void click(View view){getInstrumentation().runOnMainSync(()->view.performClick());getInstrumentation().waitForIdleSync();}
    private void capture(MainActivity activity,String name) throws Exception {
        boolean[] ready=new boolean[1];
        for(int i=0;i<100;i++){
            getInstrumentation().waitForIdleSync();getInstrumentation().runOnMainSync(()->ready[0]=hasPhoto(activity.getWindow().getDecorView()));
            if(ready[0])break;Thread.sleep(200);
        }
        assertTrue("Authenticated photo must actually decode and display",ready[0]);
        getInstrumentation().waitForIdleSync();Thread.sleep(200);
        captureRaw(activity,name);
    }
    private void captureRaw(MainActivity activity,String name) throws Exception {
        getInstrumentation().waitForIdleSync();Bitmap bitmap=getInstrumentation().getUiAutomation().takeScreenshot();
        assertNotNull(bitmap);try(FileOutputStream stream=new FileOutputStream(new File(activity.getFilesDir(),name))){bitmap.compress(Bitmap.CompressFormat.PNG,100,stream);}bitmap.recycle();
        if(demo)Thread.sleep(6000);
    }
    private Spinner firstSpinner(View view){if(view instanceof Spinner)return (Spinner)view;
        if(view instanceof ViewGroup){ViewGroup g=(ViewGroup)view;for(int i=0;i<g.getChildCount();i++){Spinner s=firstSpinner(g.getChildAt(i));if(s!=null)return s;}}return null;}
    private ImageView firstPhoto(View view){if(view instanceof ImageView)return (ImageView)view;
        if(view instanceof ViewGroup){ViewGroup g=(ViewGroup)view;for(int i=0;i<g.getChildCount();i++){ImageView photo=firstPhoto(g.getChildAt(i));if(photo!=null)return photo;}}return null;}
    private boolean hasPhoto(View view){ImageView photo=firstPhoto(view);return photo!=null && photo.getDrawable()!=null;}
    public void testRealEventListDetailReview() throws Exception {
        new TokenVault(getInstrumentation().getTargetContext()).clear();
        MainActivity activity=getActivity();
        JSONObject config=new JSONObject(new String(Files.readAllBytes(new File(activity.getFilesDir(),"integration-private.json").toPath()),java.nio.charset.StandardCharsets.UTF_8));
        demo=config.optBoolean("demo",false);
        View logout=find(activity.getWindow().getDecorView(),"연결 설정 / 로그아웃");
        if(logout!=null)click(logout);
        waitText(activity,"연결하기");
        getInstrumentation().runOnMainSync(()->{
            EditText[] fields=inputs(activity.getWindow().getDecorView());assertEquals(2,fields.length);
            fields[0].setText(config.optString("server"));fields[1].setText(config.optString("token"));
        });
        click(waitText(activity,"연결하기"));
        waitText(activity,"5579 dog / rest");
        click(waitText(activity,"오늘"));waitText(activity,"5579 dog / rest");
        assertNotNull(waitText(activity,"petlog5579"));capture(activity,"android-list.png");
        View title=waitText(activity,"5579 dog / rest");click((View)title.getParent());
        waitText(activity,"신뢰도:");
        View reset=find(activity.getWindow().getDecorView(),"미확인으로 되돌리기");
        if(reset!=null){click(reset);waitText(activity,"확인 완료로 저장");}
        capture(activity,"android-detail.png");
        View mark=waitText(activity,"확인 완료로 저장");click(mark);waitText(activity,"미확인으로 되돌리기");capture(activity,"android-reviewed.png");
        click(waitText(activity,"목록으로"));waitText(activity,"5579 dog / rest");assertNotNull(waitText(activity,"확인 완료"));
        capture(activity,"android-list-reviewed.png");
        getInstrumentation().runOnMainSync(()->firstSpinner(activity.getWindow().getDecorView()).setSelection(2));
        click(waitText(activity,"사진 찾기 / 새로고침"));waitText(activity,"개 기록");capture(activity,"android-filter-dog.png");
        getInstrumentation().runOnMainSync(()->firstSpinner(activity.getWindow().getDecorView()).setSelection(1));
        click(waitText(activity,"사진 찾기 / 새로고침"));waitText(activity,"이 조건에 맞는 사진이 없어요");captureRaw(activity,"android-filter-empty.png");
        click(waitText(activity,"연결 설정 / 로그아웃"));waitText(activity,"연결하기");
        getInstrumentation().runOnMainSync(()->{EditText[] fields=inputs(activity.getWindow().getDecorView());fields[0].setText(config.optString("server"));fields[1].setText("invalid-test-key");});
        click(waitText(activity,"연결하기"));waitText(activity,"연결 실패");captureRaw(activity,"android-auth-error.png");
        getInstrumentation().runOnMainSync(()->{EditText[] fields=inputs(activity.getWindow().getDecorView());fields[0].setText(config.optString("server"));fields[1].setText(config.optString("token"));});
        click(waitText(activity,"연결하기"));waitText(activity,"5579 dog / rest");
    }
}
