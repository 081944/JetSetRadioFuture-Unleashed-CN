"""Run movement feedback event-sequence tests against the actual C module."""
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
with tempfile.TemporaryDirectory(prefix="jsrf-movement-rumble-") as folder:
    exe = Path(folder) / "movement_rumble.exe"
    subprocess.run([
        "gcc", "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror",
        "-I", str(ROOT / "port"),
        str(ROOT / "tools/cn_compat/test_movement_rumble.c"),
        str(ROOT / "port/android/movement_rumble.c"), "-lm", "-o", str(exe),
    ], check=True)
    subprocess.run([str(exe), str(ROOT / "tools/cn_compat/fixtures/movement-thor-20261108.csv")], check=True)

# Exercise the actual guest-RAM adapter too: player selection and pause/menu
# gating must work before the pure event filter receives its sample.
manual = (ROOT / "port/recomp_manual.c").read_text(encoding="utf-8")
start = manual.index("static void movement_rumble_step(")
end = manual.index("\n#endif", start)
adapter = manual[start:end]
source = r'''
#include "android/movement_rumble.h"
#include <assert.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <stdio.h>
static uint8_t *ram;
#define MEM32(p) (*(uint32_t *)(ram + (p)))
static double now = 1;
static int available = 1, blocked;
static unsigned amplitude;
static double jsrf_now(void) { return now; }
static int character_world_available(void) { return available; }
static int jsrf_character_blocks_input(void) { return blocked; }
void nv_android_movement_rumble(unsigned a) { amplitude = a; }
'''
source += adapter
source += r'''
enum { GROUND = 1, AIR = 2 };
enum { ROOT = 0x300000, FLOW = 0x200000, PLAYER = 0x100000 };
static void frame(unsigned action, float vertical) {
    MEM32(PLAYER + 0xE50) = action;
    memcpy(ram + PLAYER + 0xCDC, &vertical, 4);
    now += 1.0 / 60.0;
    movement_rumble_step(ram, PLAYER);
}
int main(void) {
    ram = calloc(1, 64u << 20); assert(ram);
    MEM32(0x22FCE0) = ROOT;
    MEM32(ROOT + 0x98 + 0x2C * 4) = PLAYER;
    MEM32(ROOT + 0x98 + 9 * 4) = FLOW;
    MEM32(FLOW + 0x5C) = 15;
    float speed = 3; memcpy(ram + PLAYER + 0xCD4, &speed, 4);
    frame(3, 0); assert(amplitude == 24);
    amplitude = 123; movement_rumble_step(ram, PLAYER + 0x2000);
    assert(amplitude == 123); /* NPC updates cannot overwrite the player */
    for (unsigned menu = 13; menu <= 15; ++menu) {
        MEM32(ROOT + 0x98 + menu * 4) = 0x400000;
        frame(3, 0); assert(amplitude == 0);
        MEM32(ROOT + 0x98 + menu * 4) = 0;
        frame(3, 0); assert(amplitude == 24);
    }
    available = 0; frame(3, 0); assert(amplitude == 0); available = 1;
    blocked = 1; frame(3, 0); assert(amplitude == 0); blocked = 0;
    MEM32(FLOW + 0x5C) = 14; frame(3, 0); assert(amplitude == 0);
    MEM32(FLOW + 0x5C) = 15;
    frame(GROUND, 0);
    for (int i = 0; i < 10; ++i) frame(AIR, 2);
    for (int i = 0; i < 10; ++i) frame(AIR, -2);
    frame(GROUND, 0); assert(amplitude == 42);
    for (int i = 0; i < 5; ++i) frame(GROUND, 0);
    assert(amplitude == 0);
    MEM32(PLAYER + 0xE60) = 180;
    frame(GROUND, 0); assert(amplitude == 64);
    MEM32(PLAYER + 0xE60) = 0;
    frame(GROUND, 0); assert(amplitude == 0);
    free(ram);
    puts("PASS: actual guest adapter selects local player, rejects NPC/menu/loading/interlock, reads grind and landing fields");
}
'''
with tempfile.TemporaryDirectory(prefix="jsrf-movement-guest-") as folder:
    c_file = Path(folder) / "guest.c"
    exe = Path(folder) / "guest.exe"
    c_file.write_text(source, encoding="utf-8")
    subprocess.run([
        "gcc", "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror",
        "-I", str(ROOT / "port"), str(c_file),
        str(ROOT / "port/android/movement_rumble.c"), "-lm", "-o", str(exe),
    ], check=True)
    subprocess.run([str(exe)], check=True)
