package dev.phonedictate;

import android.content.*;
import android.database.Cursor;
import android.icu.text.BreakIterator;
import android.net.Uri;
import android.os.Environment;
import android.provider.MediaStore;
import android.widget.Toast;
import android.os.Handler;
import android.os.Looper;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.time.OffsetDateTime;
import java.util.*;
import java.util.concurrent.*;
import org.json.JSONObject;

/** Android 10+. Only this phone writes or reads these public documents. */
final class LocalHistory {
    static final String DIR = Environment.DIRECTORY_DOWNLOADS + "/PhoneDictate/";
    static final String HISTORY = "history.txt", WORDS = "words.txt";
    private static final ExecutorService io = Executors.newSingleThreadExecutor();
    private static final Handler main = new Handler(Looper.getMainLooper());
    private static final Map<String,Integer> counts = new HashMap<>();
    private static Uri loaded;

    private static Uri file(ContentResolver cr, String name, boolean create) throws IOException {
        Uri base = MediaStore.Downloads.EXTERNAL_CONTENT_URI;
        String id = MediaStore.Downloads._ID;
        String path = MediaStore.Downloads.RELATIVE_PATH;
        String title = MediaStore.Downloads.DISPLAY_NAME;
        try (Cursor c = cr.query(base, new String[]{id}, path+"=? AND "+title+"=?",
                new String[]{DIR, name}, null)) {
            if (c == null) throw new IOException("无法查询下载目录");
            if (c.moveToFirst()) return ContentUris.withAppendedId(base, c.getLong(0));
        }
        if (!create) return null;
        ContentValues v = new ContentValues();
        v.put(path, DIR);
        v.put(title, name);
        v.put(MediaStore.Downloads.MIME_TYPE, "text/plain");
        Uri result = cr.insert(base, v);
        if (result == null) throw new IOException("无法创建文件");
        return result;
    }

    private static void write(ContentResolver cr, Uri uri, String mode, String text) throws IOException {
        try (OutputStream out = cr.openOutputStream(uri, mode)) {
            if (out == null) throw new IOException("无法写入");
            out.write(text.getBytes(StandardCharsets.UTF_8));
        }
    }

    private static void count(String text) {
        BreakIterator it = BreakIterator.getWordInstance(Locale.SIMPLIFIED_CHINESE);
        it.setText(text);
        int start = it.first();
        for (int end=it.next(); end!=BreakIterator.DONE; start=end,end=it.next()) {
            String word = text.substring(start,end).toLowerCase(Locale.ROOT);
            if (word.codePoints().anyMatch(Character::isLetter)) counts.merge(word,1,Integer::sum);
        }
    }

    static void record(Context app, String text, String mode) {
        String at = OffsetDateTime.now().toString();
        io.execute(() -> {
            try {
                ContentResolver cr = app.getContentResolver();
                Uri history = file(cr,HISTORY,true);
                String row = new JSONObject().put("time",at).put("mode",mode).put("text",text).toString();
                write(cr,history,"wa",row+"\n");
                if (!history.equals(loaded)) {
                    counts.clear();
                    try (BufferedReader in = new BufferedReader(new InputStreamReader(
                            cr.openInputStream(history),StandardCharsets.UTF_8))) {
                        for (String line; (line=in.readLine())!=null;) {
                            try { count(new JSONObject(line).getString("text")); }
                            catch (org.json.JSONException ignored) { /* Skip truncated lines. */ }
                        }
                    }
                    loaded = history;
                } else count(text);
                List<String> words = new ArrayList<>(counts.keySet());
                words.sort(Comparator.<String>comparingInt(counts::get).reversed()
                        .thenComparing(Comparator.naturalOrder()));
                StringBuilder result = new StringBuilder("次数\t词语\n");
                for (String word: words) result.append(counts.get(word)).append('\t').append(word).append('\n');
                write(cr,file(cr,WORDS,true),"wt",result.toString());
            } catch (Exception ex) {
                loaded = null;
                main.post(() -> Toast.makeText(app,"手机记录未完整保存，请检查下载目录和可用空间",
                        Toast.LENGTH_LONG).show());
            }
        });
    }

    static void share(android.app.Activity activity, String name) {
        io.execute(() -> {
            try {
                Uri uri = file(activity.getContentResolver(),name,false);
                if (uri == null) throw new IOException();
                main.post(() -> {
                    if (activity.isDestroyed() || activity.isFinishing()) return;
                    Intent send = new Intent(Intent.ACTION_SEND).setType("text/plain")
                            .putExtra(Intent.EXTRA_STREAM,uri).addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
                    send.setClipData(ClipData.newRawUri(name,uri));
                    activity.startActivity(Intent.createChooser(send,"分享 "+name));
                });
            } catch (Exception ex) {
                main.post(() -> Toast.makeText(activity,"尚无记录可分享",Toast.LENGTH_SHORT).show());
            }
        });
    }
}
