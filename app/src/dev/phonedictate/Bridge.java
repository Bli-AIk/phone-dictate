package dev.phonedictate;

import android.net.LocalServerSocket;
import android.net.LocalSocket;
import android.os.Handler;
import android.os.Looper;
import org.json.JSONObject;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/** Abstract Unix socket, accessible only to adb shell. No TCP listener. */
final class Bridge implements Closeable {
    interface Listener {
        void connection(boolean ready);
        void result(int id, boolean ok, String message);
    }
    private final Handler main = new Handler(Looper.getMainLooper());
    private final ExecutorService writer = Executors.newSingleThreadExecutor();
    private final Listener listener;
    private volatile LocalServerSocket server;
    private volatile LocalSocket peer;
    private volatile boolean closed;

    Bridge(Listener listener) {
        this.listener = listener;
        new Thread(this::listen, "adb-listener").start();
    }

    private void listen() {
        try {
            server = new LocalServerSocket("dev.phonedictate.bridge");
            while (!closed) {
                try (LocalSocket socket = server.accept()) {
                    int uid = socket.getPeerCredentials().getUid();
                    if (uid != 2000 && uid != 0) continue;
                    BufferedReader reader = new BufferedReader(new InputStreamReader(
                            socket.getInputStream(), StandardCharsets.UTF_8));
                    socket.setSoTimeout(5000);
                    if (!"PHONE-DICTATE/1".equals(reader.readLine())) continue;
                    socket.setSoTimeout(0);
                    socket.getOutputStream().write("READY\n".getBytes(StandardCharsets.UTF_8));
                    peer = socket;
                    main.post(() -> listener.connection(true));
                    for (String line; (line = reader.readLine()) != null;) {
                        JSONObject response = new JSONObject(line);
                        int id = response.getInt("id");
                        boolean ok = response.getBoolean("ok");
                        String message = response.optString("message", ok ? "已复制到电脑剪贴板" : "复制失败");
                        main.post(() -> listener.result(id, ok, message));
                    }
                } catch (Exception ignored) {
                    if (closed) break;
                } finally {
                    if (peer != null) {
                        peer = null;
                        main.post(() -> listener.connection(false));
                    }
                }
            }
        } catch (IOException e) {
            main.post(() -> listener.connection(false));
        } finally {
            close();
        }
    }

    void send(int id, String text, String mode) {
        LocalSocket target = peer;
        writer.execute(() -> {
            try {
                if (target == null || target != peer) throw new IOException();
                String line = new JSONObject().put("id", id).put("text", text).put("mode", mode).toString();
                target.getOutputStream().write((line + "\n").getBytes(StandardCharsets.UTF_8));
            } catch (Exception e) {
                main.post(() -> listener.result(id, false, "连接失败，文字已保留"));
            }
        });
    }

    public void close() {
        closed = true;
        writer.shutdownNow();
        try { if (peer != null) peer.close(); } catch (IOException ignored) {}
        try { if (server != null) server.close(); } catch (IOException ignored) {}
    }
}
