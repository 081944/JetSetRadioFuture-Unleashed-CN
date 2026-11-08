"""Exercise the actual Java rumble methods with deterministic Android doubles."""
from pathlib import Path
import os
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
activity = (ROOT / "launcher/android/java/com/jumatt/jsrfunleashed/JsrfActivity.java").read_text(encoding="utf-8")
start = activity.index("    private static boolean sPhoneRumbleEnabled;")
end = activity.index("    /* The map selector:", start)
methods = activity[start:end].replace("android.os.SystemClock", "Clock").replace("org.libsdl.app.SDL", "SDL")
source = r'''
public class PhoneRumbleTest {
    static class Clock { static long now = 20000; static long elapsedRealtime() { return now; } }
    static class Build { static class VERSION { static int SDK_INT = 29; } }
    static class VibrationEffect {
        static final int DEFAULT_AMPLITUDE = -1;
        long duration; int amplitude;
        static VibrationEffect createOneShot(long d, int a) {
            if (a != -1 && (a < 1 || a > 255)) throw new IllegalArgumentException();
            VibrationEffect e = new VibrationEffect(); e.duration = d; e.amplitude = a; return e;
        }
    }
    static class Vibrator {
        boolean present = true, amplitudeControl = true, running;
        int calls, cancels; VibrationEffect last;
        boolean hasVibrator() { return present; }
        boolean hasAmplitudeControl() { return amplitudeControl; }
        void cancel() { cancels++; running = false; }
        void vibrate(VibrationEffect e) { calls++; last = e; running = true; }
    }
    static final Vibrator vibrator = new Vibrator();
    static class VibratorManager { Vibrator getDefaultVibrator() { return vibrator; } }
    static class Context {
        static final String VIBRATOR_MANAGER_SERVICE = "manager", VIBRATOR_SERVICE = "vibrator";
        Object getSystemService(String service) {
            return service.equals(VIBRATOR_SERVICE) ? vibrator : new VibratorManager();
        }
    }
    static class SDL { static Context ctx = new Context(); static Context getContext() { return ctx; } }
    static class Log { static void w(String a, String b, Throwable t) { throw new AssertionError(t); } }
'''
source += methods
source += r'''
    public static void main(String[] args) throws Exception {
        rumble(255); assert vibrator.calls == 0;
        setPhoneRumbleEnabled(true);
        rumble(128); assert vibrator.calls == 1 && vibrator.last.amplitude == 128;
        assert vibrator.last.duration == 10000;
        Clock.now += 50; rumble(240); assert vibrator.calls == 1;
        Clock.now += 50; rumble(240); assert vibrator.calls == 2;
        Clock.now += 7900; rumble(240); assert vibrator.calls == 2;
        Clock.now += 100; rumble(240); assert vibrator.calls == 3;
        rumble(0); assert !vibrator.running && vibrator.cancels == 1;
        rumble(0); assert vibrator.cancels == 1;
        rumble(200); assert vibrator.calls == 4;
        setPhoneRumbleEnabled(false); assert !vibrator.running;
        // Model an engine request arriving after pause, setting-off or hotplug.
        Thread late = new Thread(() -> rumble(255)); late.start(); late.join();
        assert !vibrator.running && vibrator.calls == 4;
        setPhoneRumbleEnabled(true); rumble(200); assert vibrator.calls == 5;
        setPhoneRumbleEnabled(false);
        Build.VERSION.SDK_INT = 31; vibrator.amplitudeControl = false;
        setPhoneRumbleEnabled(true); rumble(1000);
        assert vibrator.last.amplitude == VibrationEffect.DEFAULT_AMPLITUDE;
        setPhoneRumbleEnabled(false);
        vibrator.amplitudeControl = true;
        setPhoneRumbleEnabled(true); rumble(1000); assert vibrator.last.amplitude == 255;
        rumble(-1); assert !vibrator.running;
        vibrator.present = false; rumble(128); assert !vibrator.running;
        vibrator.present = true; SDL.ctx = null; rumble(128); assert !vibrator.running;
        SDL.ctx = new Context(); rumble(128); assert vibrator.running;
        setPhoneRumbleEnabled(false);
        System.out.println("PASS: amplitude, throttling, renewal, zero-stop, lifecycle/hotplug gate, resume, API 29/31 and absent hardware/context");
    }
}
'''
jdk = Path(os.environ.get("JAVA_HOME", "C:/Program Files/Android/Android Studio/jbr")) / "bin"
javac = shutil.which("javac") or str(jdk / "javac.exe")
java = shutil.which("java") or str(jdk / "java.exe")
with tempfile.TemporaryDirectory(prefix="jsrf-phone-rumble-") as folder:
    path = Path(folder) / "PhoneRumbleTest.java"
    path.write_text(source, encoding="utf-8")
    subprocess.run([javac, "-encoding", "UTF-8", "-d", folder, str(path)], check=True)
    subprocess.run([java, "-ea", "-cp", folder, "PhoneRumbleTest"], check=True)
