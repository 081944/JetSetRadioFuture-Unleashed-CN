#include "android/movement_rumble.h"
#include <assert.h>
#include <math.h>
#include <stdio.h>
#include <string.h>

static JsrfMovementRumble state;
static JsrfMovementSample sample;
static unsigned step(unsigned action, float speed, float vertical)
{
    sample.now += 1.0 / 60.0;
    sample.action = action;
    sample.speed = speed;
    sample.vertical_speed = vertical;
    return jsrf_movement_rumble_step(&state, &sample);
}
static void reset(void)
{
    memset(&state, 0, sizeof state);
    memset(&sample, 0, sizeof sample);
    sample.player = 0x100000;
    sample.scene = 1;
    sample.now = 100;
    sample.enabled = 1;
}
static void jump(void)
{
    assert(step(2, 2, 0) == 0);
    for (int i = 0; i < 10; ++i) assert(step(6, 2, 2) == 0);
    for (int i = 0; i < 10; ++i) assert(step(6, 2, -2) == 0);
}
int main(void)
{
    reset();
    for (int i = 0; i < 1000; ++i) assert(step(2, 3, 0) == 0);
    for (int i = 0; i < 600; ++i) assert(step(3, 3, 0) == 24);
    assert(step(3, 0, 0) == 0);
    assert(step(3, -3, 0) == 24);
    assert(step(6, 3, 2) == 0);
    for (int i = 0; i < 15; ++i) assert(step(6, 3, -2) == 0);
    assert(step(2, 3, 0) == 42);
    for (int i = 0; i < 3; ++i) assert(step(2, 3, 0) == 42);
    for (int i = 0; i < 100; ++i) assert(step(2, 3, 0) == 0);
    jump(); assert(step(2, 0, 0) == 42);
    puts("PASS: ground stays silent; moving/reverse grind; rail jump; one short landing pulse");

    reset(); step(2, 0, 0); step(6, 0, -2);
    assert(step(2, 0, 0) == 0); /* contact jitter is not a jump */
    jump(); assert(step(3, 2, 0) == 24); /* landing on a rail */
    reset();
    for (int i = 0; i < 20; ++i) step(6, 0, -2);
    assert(step(2, 0, 0) == 0); /* spawn in midair is not an observed jump */
    reset(); step(2, 0, 0);
    for (int i = 0; i < 20; ++i) step(6, 0, 2);
    assert(step(2, 0, 0) == 0); /* no descent observed */
    reset(); step(12, 0, 0);
    for (int i = 0; i < 20; ++i) step(6, 0, -2);
    assert(step(2, 0, 0) == 0); /* recovery from damage is not a normal jump */
    puts("PASS: contact jitter, spawning, rising-only and damage recovery do not trigger landings");

    for (int type = 0; type < 6; ++type) {
        reset(); jump();
        switch (type) {
        case 0: sample.player++; break;
        case 1: sample.scene++; break;
        case 2: sample.now += 1; break;
        case 3: sample.now -= 1; break;
        case 4: sample.position[0] += 1000; break;
        case 5:
            sample.enabled = 0; assert(step(6, 0, -2) == 0);
            sample.enabled = 1; break;
        }
        assert(step(2, 0, 0) == 0);
    }
    reset(); assert(step(3, 2, 0) == 24);
    sample.enabled = 0; assert(step(3, 2, 0) == 0);
    sample.enabled = 1; assert(step(3, NAN, 0) == 0);
    assert(step(3, 2, INFINITY) == 0);
    sample.position[1] = NAN; assert(step(3, 2, 0) == 0);
    puts("PASS: pause, identity/scene changes, frame gaps, teleports and invalid samples reset feedback");
    return 0;
}
