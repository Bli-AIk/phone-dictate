package dev.phonedictate;

import android.os.IBinder;
import android.os.ParcelFileDescriptor;
import android.os.SystemClock;
import android.view.InputDevice;
import android.view.InputEvent;
import android.view.MotionEvent;
import java.io.*;
import java.lang.reflect.Method;
import java.util.concurrent.*;
import java.util.regex.Pattern;

/** ADB shell helper. Only two fixed keyboard gestures, no network listener. */
public final class Talk {
    private final IBinder ops;
    private final IBinder input;
    private final Object manager;
    private final Method inject;
    private final String uid;
    private final ExecutorService reader = Executors.newSingleThreadExecutor();
    private static final Pattern CONNECTED = Pattern.compile(".* 03 [0-9]+ @dev\\.phonedictate\\.bridge$");

    Talk(String owner) throws Exception {
        ops = (IBinder)Class.forName("android.os.ServiceManager")
                .getMethod("getService",String.class).invoke(null,"appops");
        uid = "ownerUid=" + owner + ",";
        input = (IBinder)Class.forName("android.os.ServiceManager")
                .getMethod("getService",String.class).invoke(null,"input");
        Class<?> cls = Class.forName("android.hardware.input.InputManager");
        manager = cls.getMethod("getInstance").invoke(null);
        inject = cls.getMethod("injectInputEvent",InputEvent.class,int.class);
    }

    private boolean listening() throws Exception {
        ParcelFileDescriptor[] pipe = ParcelFileDescriptor.createPipe();
        Future<Boolean> active = reader.submit(() -> {
            boolean running=false;
            try (BufferedReader in = new BufferedReader(new InputStreamReader(
                     new ParcelFileDescriptor.AutoCloseInputStream(pipe[0])))) {
                for (String s; (s=in.readLine())!=null;)
                    if (s.contains("Running start at:")) running=true;
            }
            return running;
        });
        try (ParcelFileDescriptor out = pipe[1]) {
            ops.dump(out.getFileDescriptor(),new String[]{"--op","RECORD_AUDIO","--package","com.bytedance.android.doubaoime"});
        }
        return active.get(2,TimeUnit.SECONDS);
    }

    private boolean connected() throws IOException {
        try (BufferedReader in = new BufferedReader(new FileReader("/proc/net/unix"))) {
            for (String s; (s=in.readLine())!=null;)
                if (CONNECTED.matcher(s).matches()) return true;
        }
        return false;
    }

    private String check() throws Exception {
        ParcelFileDescriptor[] pipe = ParcelFileDescriptor.createPipe();
        Future<String> state = reader.submit(() -> {
            boolean focus=false, keyboard=false;
            try (BufferedReader in = new BufferedReader(new InputStreamReader(
                     new ParcelFileDescriptor.AutoCloseInputStream(pipe[0])))) {
                for (String s; (s=in.readLine())!=null;) {
                    if (!s.contains("displayId=0,") || !s.contains("visible=true,")) continue;
                    if (s.contains(" dev.phonedictate/dev.phonedictate.MainActivity}") &&
                            s.contains("hasFocus=true,") && s.contains("frame=[0,0][1440,2880]")) focus=true;
                    if (s.contains(" InputMethod}") && s.contains(uid) &&
                            s.contains("touchableRegion=[0,1658][1440,2880]")) keyboard=true;
                }
            }
            return !focus ? "focus" : !keyboard ? "keyboard" : "ready";
        });
        try (ParcelFileDescriptor out = pipe[1]) {
            input.dump(out.getFileDescriptor(), new String[0]);
        }
        return state.get(2,TimeUnit.SECONDS);
    }

    private void touch(long down, int action, int x, int y) throws Exception {
        MotionEvent ev=MotionEvent.obtain(down,SystemClock.uptimeMillis(),action,x,y,0);
        try {
            ev.setSource(InputDevice.SOURCE_TOUCHSCREEN);
            if (!Boolean.TRUE.equals(inject.invoke(manager,ev,1))) throw new IOException("touch");
        } finally { ev.recycle(); }
    }

    private void tap(int x,int y) throws Exception {
        long t=SystemClock.uptimeMillis();
        touch(t,MotionEvent.ACTION_DOWN,x,y);
        SystemClock.sleep(32);
        touch(t,MotionEvent.ACTION_UP,x,y);
    }

    private boolean started;

    private String command(String cmd) throws Exception {
        String status=check();
        if (!"ready".equals(status)) return status;
        if (!"cleanup".equals(cmd) && !connected()) return "disconnected";
        boolean active=listening();
        if ("check".equals(cmd)) return active ? "listening" : "ready";
        if ("cleanup".equals(cmd)) {
            if (!started || !active) { started=false; return "idle"; }
        } else if (!"toggle".equals(cmd)) return "invalid";
        if (active) {
            // In listening mode the space bar becomes the finish button.
            tap(710,2600);
        } else {
            started=true;
            tap(1010,1770);
        }
        long deadline = SystemClock.uptimeMillis()+850;
        do {
            if (listening()!=active) {
                started=!active;
                return started ? "started" : "stopped";
            }
            Thread.sleep(15);
        } while (SystemClock.uptimeMillis()<deadline);
        return "unconfirmed";
    }

    public static void main(String[] args) throws Exception {
        Talk tool = new Talk(args[0]);
        BufferedReader in = new BufferedReader(new InputStreamReader(System.in));
        try {
            System.out.println("online");
            for (String cmd; (cmd=in.readLine())!=null;) {
                System.out.println(tool.command(cmd));
            }
        } finally {
            try { if (tool.started) tool.command("cleanup"); }
            finally { tool.reader.shutdownNow(); }
        }
    }
}
