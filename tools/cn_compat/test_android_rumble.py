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
gate = activity[activity.index("    private void updatePhoneRumble() {"):start]
source = r'''
public class PhoneRumbleTest {
    boolean mResumed;
    static class Settings { static int vibration = 1; static int get(Object ctx, String key, int def) { return vibration; } }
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
    static class Log { static void i(String a, String b) {} static void w(String a, String b, Throwable t) { throw new AssertionError(t); } }
'''
source += methods
source += gate
source += r'''
    public static void main(String[] args) throws Exception {
        // A physical or built-in controller must not disable the device motor.
        PhoneRumbleTest app = new PhoneRumbleTest();
        app.updatePhoneRumble(); assert !sPhoneRumbleEnabled;
        app.mResumed = true; app.updatePhoneRumble(); assert sPhoneRumbleEnabled;
        Settings.vibration = 0; app.updatePhoneRumble(); assert !sPhoneRumbleEnabled;
        Settings.vibration = 1; app.updatePhoneRumble(); assert sPhoneRumbleEnabled;
        app.mResumed = false; app.updatePhoneRumble(); assert !sPhoneRumbleEnabled;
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
        // Model an engine request arriving after pause or setting-off.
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
        System.out.println("PASS: amplitude, throttling, renewal, zero-stop, lifecycle gate, resume, API 29/31 and absent hardware/context");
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

# Compile the real SDL backend's output function and polling bridge with a
# connected-controller double, reproducing the Thor routing failure.
native = (ROOT / "src/input/xinput_device.c").read_text(encoding="utf-8")
start = native.rindex("DWORD xbox_InputSetState(")
end = native.index("\nBOOL xbox_InputIsConnected", start)
output = native[start:end]
start = native.index("#if defined(__ANDROID__)\n    /* Poll retained strengths:")
end = native.index("#endif", start) + len("#endif")
poll = native[start:end]
c_source = r'''
#include <assert.h>
#include <stdint.h>
#include <stddef.h>
#include <stdio.h>
#define __ANDROID__ 1
#define XBOX_MAX_CONTROLLERS 4
#define ERROR_SUCCESS 0
#define ERROR_DEVICE_NOT_CONNECTED 1167
typedef unsigned DWORD;
typedef struct { uint16_t wLeftMotorSpeed, wRightMotorSpeed; } XBOX_VIBRATION;
typedef struct { int attached; } SDL_GameController;
static SDL_GameController *g_pads[4];
static uint16_t g_rumble_lo[4], g_rumble_hi[4];
static double g_rumble_sent[4];
static int g_controller_connected[4];
static unsigned lo, hi, device_calls, controller_calls;
static int SDL_GameControllerGetAttached(SDL_GameController *c) { return c->attached; }
static double input_now(void) { return 10; }
static int SDL_GameControllerRumble(SDL_GameController *c, unsigned l, unsigned h, unsigned ms) {
    assert(c && c->attached); controller_calls++; return 0;
}
void nv_android_rumble(unsigned l, unsigned h) { lo=l; hi=h; device_calls++; }
'''
c_source += output
c_source += "\nstatic void poll_device(DWORD dwPort, int have_pad) {\n" + poll + "\n}\n"
c_source += r'''
int main(void) {
    SDL_GameController pad = {1};
    XBOX_VIBRATION v = {12345, 54321}, stop = {0, 0};
    g_pads[0] = &pad;
    assert(xbox_InputSetState(0, &v) == 0);
    assert(lo == 12345 && hi == 54321 && controller_calls == 1);
    lo = hi = 0; poll_device(0, 1);
    assert(lo == 12345 && hi == 54321);
    unsigned before = device_calls; poll_device(1, 1); assert(device_calls == before);
    assert(xbox_InputSetState(0, &stop) == 0 && lo == 0 && hi == 0);
    pad.attached = 0; g_controller_connected[0] = 1;
    assert(xbox_InputSetState(0, &v) == 0 && lo == 12345 && hi == 54321);
    before = device_calls;
    assert(xbox_InputSetState(4, &v) == ERROR_DEVICE_NOT_CONNECTED);
    assert(xbox_InputSetState(0, NULL) == ERROR_DEVICE_NOT_CONNECTED);
    assert(device_calls == before);
    puts("PASS: actual native output/polling reaches device with built-in controller, detached controller, stop and invalid ports");
}
'''
with tempfile.TemporaryDirectory(prefix="jsrf-rumble-routing-") as folder:
    c_file = Path(folder) / "routing.c"
    exe = Path(folder) / "routing.exe"
    c_file.write_text(c_source, encoding="utf-8")
    subprocess.run(["gcc", "-std=c11", "-O2", str(c_file), "-o", str(exe)], check=True)
    subprocess.run([str(exe)], check=True)
