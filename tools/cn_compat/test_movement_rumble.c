#include "android/movement_rumble.h"
#include <assert.h>
#include <math.h>
#include <stdio.h>
#include <string.h>

enum { GROUND = 1, AIR = 2 };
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
    assert(step(GROUND, 2, 0) == 0);
    for (int i = 0; i < 10; ++i) assert(step(AIR, 2, 2) == 0);
    for (int i = 0; i < 10; ++i) assert(step(AIR, 2, -2) == 0);
}
int main(int argc, char **argv)
{
    reset();
    for (int i = 0; i < 1000; ++i) assert(step(GROUND, 3, 0) == 0);
    for (int i = 0; i < 600; ++i) assert(step(3, 3, 0) == 24);
    assert(step(3, 0, 0) == 0);
    assert(step(3, -3, 0) == 24);
    assert(step(AIR, 3, 2) == 0);
    for (int i = 0; i < 15; ++i) assert(step(AIR, 3, -2) == 0);
    assert(step(GROUND, 3, 0) == 42);
    for (int i = 0; i < 3; ++i) assert(step(GROUND, 3, 0) == 42);
    for (int i = 0; i < 100; ++i) assert(step(GROUND, 3, 0) == 0);
    jump(); assert(step(GROUND, 0, 0) == 42);
    puts("PASS: ground stays silent; moving/reverse grind; rail jump; one short landing pulse");

    reset(); step(GROUND, 0, 0); step(AIR, 0, -2);
    assert(step(GROUND, 0, 0) == 0); /* contact jitter is not a jump */
    jump(); assert(step(3, 2, 0) == 24); /* landing on a rail */
    reset();
    for (int i = 0; i < 20; ++i) step(AIR, 0, -2);
    assert(step(GROUND, 0, 0) == 0); /* spawn in midair is not an observed jump */
    reset(); step(GROUND, 0, 0);
    for (int i = 0; i < 20; ++i) step(AIR, 0, 2);
    assert(step(GROUND, 0, 0) == 0); /* no descent observed */
    reset(); step(12, 0, 0);
    for (int i = 0; i < 20; ++i) step(AIR, 0, -2);
    assert(step(GROUND, 0, 0) == 0); /* recovery from damage is not a normal jump */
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
            sample.enabled = 0; assert(step(AIR, 0, -2) == 0);
            sample.enabled = 1; break;
        }
        assert(step(GROUND, 0, 0) == 0);
    }
    reset(); assert(step(3, 2, 0) == 24);
    sample.enabled = 0; assert(step(3, 2, 0) == 0);
    sample.enabled = 1; assert(step(3, NAN, 0) == 0);
    assert(step(3, 2, INFINITY) == 0);
    sample.position[1] = NAN; assert(step(3, 2, 0) == 0);
    puts("PASS: pause, identity/scene changes, frame gaps, teleports and invalid samples reset feedback");
    reset(); assert(step(GROUND, 2, 0) == 0);
    sample.boost_timer = 180; assert(step(GROUND, 2, 0) == 64);
    for (int i = 0; i < 7; ++i) assert(step(GROUND, 2, 0) == 64);
    for (int i = 0; i < 120; ++i) assert(step(GROUND, 2, 0) == 32);
    sample.boost_timer = 0; assert(step(GROUND, 2, 0) == 0);
    for (int i = 0; i < 10; ++i) assert(step(GROUND, 2, 0) == 0);
    sample.boost_timer = 180; assert(step(3, 2, 0) == 64);
    sample.enabled = 0; assert(step(3, 2, 0) == 0);
    sample.enabled = 1; assert(step(3, 2, 0) == 24);
    puts("PASS: successful boost starts with a kick, sustains, stops at timer zero, and never starts from a zero timer or stale resume");
    assert(argc == 2);
    FILE *trace = fopen(argv[1], "r"); assert(trace);
    char line[256]; assert(fgets(line, sizeof line, trace));
    reset();
    unsigned landings = 0, kicks = 0, grind = 0, last_amplitude = 0;
    unsigned last_cans = 0;
    while (fgets(line, sizeof line, trace)) {
        JsrfMovementSample next = sample;
        unsigned cans;
        double t;
        assert(sscanf(line, "%lf,%u,%f,%f,%f,%u,%u", &t, &next.action,
                      &next.position[1], &next.speed, &next.vertical_speed,
                      &next.boost_timer, &cans) == 7);
        next.now = 100 + t;
        /* The probe logs state changes and 80 ms air samples. Hold unchanged
         * states at 60 Hz between records, as the game continues updating. */
        while (state.ready && sample.now + 1.0 / 60.0 < next.now) {
            sample.now += 1.0 / 60.0;
            last_amplitude = jsrf_movement_rumble_step(&state, &sample);
        }
        if (!sample.boost_timer && next.boost_timer) assert(last_cans - cans == 10);
        sample = next;
        unsigned a = jsrf_movement_rumble_step(&state, &sample);
        if (a == 42 && last_amplitude != 42) landings++;
        if (a == 64 && last_amplitude != 64) kicks++;
        if (a == 24) grind++;
        last_amplitude = a;
        last_cans = cans;
    }
    fclose(trace);
    assert(landings >= 3 && kicks == 1 && grind > 0 && last_amplitude == 0);
    printf("PASS: actual Thor trace replay: %u landing pulses, %u paid boost, rail feedback and boost end\n", landings, kicks);
    return 0;
}
