#ifndef JSRF_MOVEMENT_RUMBLE_H
#define JSRF_MOVEMENT_RUMBLE_H
#include <stdint.h>

typedef struct {
    uint32_t player, scene, action;
    uint32_t boost_timer;
    double now;
    float position[3], speed, vertical_speed;
    int enabled;
} JsrfMovementSample;

typedef struct {
    JsrfMovementSample previous;
    double air_since, landing_until, boost_kick_until;
    int ready, jump_armed, descending, boost_active;
} JsrfMovementRumble;

/* Device amplitudes (0..255). Original game rumble is mixed separately. */
unsigned jsrf_movement_rumble_step(JsrfMovementRumble *state,
                                  const JsrfMovementSample *sample);
#endif
