package dev.phonedictate;

import android.app.Activity;
import android.os.Bundle;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.text.*;
import android.view.*;
import android.view.inputmethod.*;
import android.widget.*;

public class MainActivity extends Activity implements Bridge.Listener {
    final int ink = 0xFF142F29, green = 0xFF006D58, paper = 0xFFF3F7F4;
    EditText draft;
    TextView status, info, action, count;
    Switch auto;
    TextView modeButton;
    final String[] modes = {"copy", "paste", "enter"};
    final String[] labels = {"仅复制", "自动粘贴", "粘贴并回车"};
    final String[] actions = {"复制到电脑", "粘贴到当前窗口", "粘贴并回车"};
    int mode;
    String sentMode;
    boolean logging, savePending;
    void historyMenu(TextView button) {
        draft.removeCallbacks(finishInput);
        new android.app.AlertDialog.Builder(this)
            .setTitle("手机记录")
            .setMessage("下载 / PhoneDictate\n历史和词频为公开明文，可能包含敏感内容。只在你选择分享时导出。")
            .setPositiveButton(logging ? "暂停记录" : "恢复记录", (dialog,which)->{
                logging = !logging;
                if (!logging) savePending=false;
                getPreferences(0).edit().putBoolean("logging",logging).apply();
                button.setText(logging ? "记录中" : "已暂停");
            })
            .setNeutralButton("分享词频",(d,w)->LocalHistory.share(this,LocalHistory.WORDS))
            .setNegativeButton("分享历史",(d,w)->LocalHistory.share(this,LocalHistory.HISTORY))
            .show();
    }
    void selectMode(int index) {
        draft.removeCallbacks(finishInput);
        mode = index;
        modeButton.setText(labels[mode]+"  ▾");
        modeButton.setTextColor(mode==2 ? 0xFFA13920 : green);
        modeButton.setBackground(box(mode==2 ? 0xFFFFE5D9 : 0xFFDBEFE6,12));
        action.setText(actions[mode]);
        info.setText(mode==2 ? "注意：回车可能直接发送消息或执行命令"
                : mode==1 ? "粘贴到电脑当前聚焦的窗口" : "只写入电脑剪贴板");
    }
    void chooseMode(View anchor) {
        draft.removeCallbacks(finishInput);
        PopupMenu popup = new PopupMenu(this, anchor);
        for (int i=0;i<labels.length;i++) popup.getMenu().add(1, i+1, i, labels[i]);
        popup.getMenu().setGroupCheckable(1,true,true);
        popup.getMenu().findItem(mode+1).setChecked(true);
        popup.setOnMenuItemClickListener(item->{ selectMode(item.getItemId()-1); return true; });
        popup.show();
    }
    Bridge bridge;
    boolean ready, active, holding;
    int id, pending;
    String sent = "";
    int dp(int x) { return Math.round(x * getResources().getDisplayMetrics().density); }
    GradientDrawable box(int color, int r) {
        GradientDrawable d = new GradientDrawable();
        d.setCornerRadius(dp(r)); d.setColor(color); return d;
    }
    TextView label(String s, int size, int color) {
        TextView v = new TextView(this);
        v.setText(s); v.setTextSize(size); v.setTextColor(color);
        v.setGravity(Gravity.CENTER_VERTICAL); return v;
    }
    LinearLayout.LayoutParams fill() {return new LinearLayout.LayoutParams(-1,-1,1);}
    LinearLayout row(LinearLayout parent,int height) {
        LinearLayout r = new LinearLayout(this);
        r.setGravity(Gravity.CENTER_VERTICAL);
        parent.addView(r,-1,dp(height)); return r;
    }
    void keyboard() {
        draft.requestFocus();
        draft.postDelayed(() -> getSystemService(InputMethodManager.class)
                .showSoftInput(draft,InputMethodManager.SHOW_IMPLICIT),150);
    }
    final Runnable finishInput = new Runnable() {
        public void run() {
            if (!active || !ready || !auto.isChecked() || holding) return;
            if (BaseInputConnection.getComposingSpanStart(draft.getText()) >= 0) return;
            send();
        }
    };
    void schedule() {
        draft.removeCallbacks(finishInput);
        if (auto.isChecked() && ready && active && !holding && draft.length()>0)
            draft.postDelayed(finishInput,1200);
    }
    void pressEnter() {
        if (!ready) { info.setText("请先在电脑启动 phone-dictate"); return; }
        if (pending != 0 || holding) { info.setText("传送中，请稍后再按回车"); return; }
        draft.removeCallbacks(finishInput);
        sent = null;
        pending = ++id;
        info.setText("正在向当前窗口发送回车…");
        bridge.send(pending, "", "return");
        awaitReceipt(pending);
    }
    void send() {
        draft.removeCallbacks(finishInput);
        String text = draft.getText().toString();
        if (!ready) { info.setText("请先在电脑启动 phone-dictate"); return; }
        if (text.trim().isEmpty() || pending != 0) return;
        pending = ++id; sent = text;
        info.setText("正在传送…");
        sentMode = modes[mode];
        savePending = logging;
        bridge.send(pending,text,sentMode);
        awaitReceipt(pending);
    }
    void awaitReceipt(int request) {
        draft.postDelayed(() -> { if (pending == request) result(request,false,"未收到回执，请检查电脑"); },16000);
    }
    public void result(int n, boolean ok, String message) {
        if (pending == 0 || n != pending) return;
        pending = 0;
        if (ok && sent != null && savePending) LocalHistory.record(getApplicationContext(),sent,sentMode);
        savePending = false;
        if (ok && sent != null && draft.getText().toString().equals(sent)) draft.setText("");
        sent = "";
        info.setText((ok ? "✓  " : "") + message);
    }
    public void connection(boolean connected) {
        ready = connected;
        status.setText(ready ? "●  电脑已连接" : "○  等待电脑");
        status.setTextColor(ready ? green : 0xFF596A65);
        if (!ready) {
            draft.removeCallbacks(finishInput);
            selectMode(0);
            if (pending != 0) result(pending,false,"连接断开，文字已保留");
            else info.setText("请在电脑启动 phone-dictate");
        } else info.setText("长按键盘空格说话，松开转文字");
    }
    public void onCreate(Bundle state) {
        super.onCreate(state);
        Window w=getWindow();
        w.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        w.setStatusBarColor(paper);
        w.getDecorView().setSystemUiVisibility(View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR);
        LinearLayout page = new LinearLayout(this);
        page.setFitsSystemWindows(true);
        page.setOrientation(LinearLayout.VERTICAL);
        page.setBackgroundColor(paper);
        page.setPadding(dp(18),dp(6),dp(18),dp(14));
        LinearLayout top=row(page,56);
        ImageView logo = new ImageView(this); logo.setImageResource(getApplicationInfo().icon);
        top.addView(logo,dp(32),dp(32));
        TextView title=label("  轻述",22,ink);title.setTypeface(Typeface.DEFAULT_BOLD);
        top.addView(title,fill());
        if (android.os.Build.VERSION.SDK_INT >= 29) {
            logging=getPreferences(0).getBoolean("logging",true);
            TextView history=label(logging ? "记录中" : "已暂停",13,green);
            history.setGravity(Gravity.CENTER);
            history.setBackground(box(0xFFDBEFE6,12));
            history.setOnClickListener(v->historyMenu(history));
            top.addView(history,dp(66),dp(40));
            top.addView(new View(this),dp(8),-1);
        }
        status=label("",13,green);top.addView(status);
        LinearLayout card=new LinearLayout(this);card.setOrientation(LinearLayout.VERTICAL);
        card.setBackground(box(0xFFFFFFFF,18));card.setPadding(dp(16),dp(10),dp(16),dp(4));
        page.addView(card,fill());
        draft = new EditText(this) {
            public InputConnection onCreateInputConnection(EditorInfo out) {
                InputConnection c = super.onCreateInputConnection(out);
                if (c == null) return null;
                return new InputConnectionWrapper(c,false) {
                    public boolean finishComposingText() {
                        boolean result=super.finishComposingText(); schedule(); return result;
                    }
                };
            }
        };
        draft.setTextColor(ink); draft.setTextSize(21); draft.setBackground(null);
        draft.setGravity(Gravity.TOP|Gravity.START);draft.setHint("说说你想让 AI 做什么…");
        draft.setHintTextColor(0xFF83968F);
        draft.setInputType(InputType.TYPE_CLASS_TEXT|InputType.TYPE_TEXT_FLAG_MULTI_LINE);
        draft.setImeOptions(EditorInfo.IME_FLAG_NO_EXTRACT_UI);
        draft.setImportantForAutofill(View.IMPORTANT_FOR_AUTOFILL_NO);
        draft.setFilters(new InputFilter[]{new InputFilter.LengthFilter(32000)});
        card.addView(draft,fill());
        LinearLayout footer=row(card,42);
        count=label("0 字",13,0xFF687B74);footer.addView(count,fill());
        TextView clear=label("　清空",15,green);
        clear.setOnClickListener(v->{draft.setText("");info.setText("已清空");});
        footer.addView(clear,dp(58),-1);
        LinearLayout options=row(page,56);
        modeButton=label("",15,green);
        modeButton.setGravity(Gravity.CENTER);
        modeButton.setOnClickListener(this::chooseMode);
        options.addView(modeButton,dp(136),dp(44));
        options.addView(new View(this),fill());
        TextView ime=label("切换输入法",13,green);footer.addView(ime,dp(80),-1);
        ime.setOnClickListener(v->getSystemService(InputMethodManager.class).showInputMethodPicker());
        auto=new Switch(this);auto.setText("自动传送  ");auto.setTextColor(ink);
        auto.setChecked(getPreferences(0).getBoolean("auto",true));options.addView(auto);
        auto.setOnCheckedChangeListener((v,on)->{
            getPreferences(0).edit().putBoolean("auto",on).apply();
            draft.removeCallbacks(finishInput);
            info.setText(on?"文字稳定 1.2 秒后传送":"可编辑后手动传送");
        });
        info=label("",13,green);info.setGravity(Gravity.CENTER);page.addView(info,-1,dp(34));
        action=label("复制到电脑",17,0xFFFFFFFF);action.setGravity(Gravity.CENTER);
        LinearLayout buttons=row(page,54);
        action.setBackground(box(green,16));buttons.addView(action,fill());
        buttons.addView(new View(this),dp(10),-1);
        TextView enter=label("电脑回车 ↵",16,green);
        enter.setGravity(Gravity.CENTER);
        enter.setBackground(box(0xFFDBEFE6,16));
        enter.setOnClickListener(v->{
            v.performHapticFeedback(HapticFeedbackConstants.VIRTUAL_KEY);
            pressEnter();
        });
        buttons.addView(enter,dp(118),-1);
        action.setOnClickListener(v->send());
        action.setOnTouchListener((v,e)->{
            boolean cancel=e.getY() < -dp(24);
            switch(e.getActionMasked()){
                case MotionEvent.ACTION_DOWN:
                    holding=true; draft.removeCallbacks(finishInput);
                    v.performHapticFeedback(HapticFeedbackConstants.VIRTUAL_KEY);break;
                case MotionEvent.ACTION_CANCEL:
                case MotionEvent.ACTION_UP:
                    holding=false;action.setBackground(box(green,16));action.setText(actions[mode]);
                    if (cancel || e.getActionMasked()==MotionEvent.ACTION_CANCEL) {
                        info.setText("已取消传送，文字已保留");return true;
                    }
                    v.performClick();return true;
            }
            action.setBackground(box(cancel?0xFFBD3F42:0xFF005342,16));
            action.setText(cancel?"松开取消":"松开传送  ·  上滑取消");return true;
        });
        draft.addTextChangedListener(new TextWatcher(){
            public void beforeTextChanged(CharSequence s,int a,int b,int c){}
            public void onTextChanged(CharSequence s,int a,int b,int c){}
            public void afterTextChanged(Editable s){
                count.setText(s.length()+" 字");
                if (s.length()>0) info.setText(auto.isChecked()?"文字稳定后 · "+actions[mode]:"松开传送，上滑取消");
                schedule();
            }
        });
        setContentView(page);
        connection(false);
        bridge=new Bridge(this);
    }
    public void onResume(){super.onResume();active=true;keyboard();}
    public void onPause(){active=false;draft.removeCallbacks(finishInput);super.onPause();}
    public void onDestroy(){bridge.close();super.onDestroy();}
}
