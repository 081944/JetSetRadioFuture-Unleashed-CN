# Android

The Android app: the engine as `libmain.so` (`port/`, built with the NDK for
arm64, Android 10 and later), SDL2 for the window, the input and the sound,
and OpenGL ES 3 for the picture (`NV2A_GLES` in `src/nv2a_gl`: the same
renderer as the Windows and Linux builds, in its OpenGL ES dialect; it asks
for ES 3.0 and writes its shaders for whatever 3.x the driver gives).

| | |
|---|---|
| `java/.../SetupActivity.java` | the first screen: finds the game in the app's folder, or unpacks a disc image there (`port/ios/xiso.c`, given the picked file as `fd:N`) |
| `java/.../JsrfActivity.java` | the game: SDL's activity, which calls the engine's `SDL_main`; the on-screen controls while no controller is connected, and the settings (⚙) |
| `java/.../TouchPadView.java` | the on-screen controls, laid out as on the iPhone (`port/ios/jsrf_ios.m`, NvTouchPad) |
| `java/.../Settings.java` | the settings file the engine shares (`scale`, `widescreen`, `touch`) |
| `../../port/android/jsrf_android.c` | the engine's side: the environment (set as the library loads), the log, the folders, the JNI for the unpacker, the controls and the settings |
| `AndroidManifest.xml`, `res/` | the app |
| `build_apk.sh` | builds it all with the SDK's own tools (no Gradle) |

Building needs the Android SDK with an NDK, build-tools and a platform, a JDK
17 or later, CMake, SDL 2.32's source (its Java side is part of the app; 2.30.0 does
not build with a recent NDK) and
the generated code (`port/recomp/gen`, see the top-level README):

```sh
JAVA_HOME=/path/to/jdk launcher/android/build_apk.sh ~/Library/Android/sdk \
    /path/to/SDL2-2.32.10 port/recomp/gen 0.4.0 out
```

Without `JSRF_KEYSTORE` (and `JSRF_KEYSTORE_PASS`, a file holding its
password) the APK is signed with a throwaway key made in the work folder.
Android only installs an update over an app signed with the same key, so a
release is always signed with the same one, which is kept out of the
repository.

The game goes in the app's folder, `Android/data/com.jumatt.jsrfunleashed/files/game`
(the extracted folder, or unpacked there from a disc image by the first
screen); its saves are kept there, under `UDATA`, and `Logs/last-run.log`
beside it. The settings are in `files/settings`.

The ⚙ options menu and its dialogs use Chinese text, including map names from
the existing CN place labels. “显示帧数（FPS）” shows smoothed FPS and frame
interval; “显示 CPU/GPU 耗时” independently shows the game/render thread's CPU
time and GPU render time per frame, in milliseconds. Both switches take effect
immediately and persist across restarts, inheriting the old performance-overlay
preference on first use. Release and profiling builds retain separate preferences.
GPU queries are asynchronous (Vulkan timestamps, or
`GL_EXT_disjoint_timer_query` with OpenGL ES). Missing or unsupported readings
show `--`; a pending GPU reading shows `…`. Turning both switches off disables
performance sampling.

“震动” defaults to on and persists in `files/settings` as `vibration=1`.
Player one's two motor strengths drive the phone/device vibrator using the
stronger motor, with touch controls or a connected controller. Android handhelds
such as AYN Thor expose built-in buttons as a controller but their motor through
the device vibrator. SDL also forwards rumble to a controller's own motors.
Phone vibration stops when the app pauses, is destroyed, or vibration is disabled.
Long effects renew during input polling; zero strength cancels immediately.
The CN movement extension adds gentle device feedback: moving on a rail
uses amplitude 24/255, and an observed descending jump returning to ground
uses 42/255 for about 65 ms. A successful paid boost starts with a
120 ms kick at 64/255 and continues at 32/255 until its game timer ends. It follows player action states rather than
button presses. The stronger of original game rumble and movement feedback
wins. Spawning, teleports, scene/player changes, menus and long frame gaps
reset movement history. It follows the existing “震动” switch.
Device effects last at most 250 ms and renew while requested, so a stalled
input loop cannot leave the motor running for seconds.
Phones without amplitude control use Android's default amplitude; devices
without a vibrator continue without vibration.

`python tools/cn_compat/test_android_rumble.py` exercises the actual Java
rumble methods with Android test doubles, including renewal, cancellation,
late engine requests, resume and Android 10/12 service selection. This does
not replace checking motor behavior on a phone. The API behavior follows
Android's [Vibrator reference](https://developer.android.com/reference/android/os/Vibrator).
`python tools/cn_compat/test_movement_rumble.py` covers movement event sequences,
landing debounce and reset conditions against the actual C implementation.

Android-specific choices, all in `port/` and `launcher/android/`:

- `-fsigned-char`: plain `char` is signed on x86 and on Apple's arm64, where
  the engine was written and tested, and unsigned in the Arm ABI Android uses.
- `-Wl,-Bsymbolic`: the game's functions call one another directly, not
  through the PLT, as they would in an executable.
- `JSRF_REGS_BLOCK` (on for Android in `port/CMakeLists.txt`): the guest's
  registers in one thread-local variable (`src/kernel/recomp_regs.h`). In a
  shared library each thread-local variable costs a call to find it.
- The game's thread runs beside the GPU thread instead of waiting for it at
  every kick (`xbox_nv2a_async` in `src/kernel/xbox_memory_layout.c`;
  `RECOMP_NV2A_ASYNC=1` turns it on elsewhere).
- The runtime reads some of its settings in constructors, before `main`: on
  Android they are set by a constructor of priority 101 in
  `jsrf_android.c`, which runs before the others in `libmain.so`.
- Back is trapped (`SDL_ANDROID_TRAP_BACK_BUTTON`) and is the Xbox Back
  button; the manifest keeps the old back handling
  (`enableOnBackInvokedCallback="false"`), so that Android 16 still sends it.
