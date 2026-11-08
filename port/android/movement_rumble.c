#include "movement_rumble.h"
#include <math.h>
#include <string.h>

unsigned jsrf_movement_rumble_step(JsrfMovementRumble *s,
                                  const JsrfMovementSample *p)
{
    /* Verified on Thor: normal jump 1 -> 2 -> 1; 3 follows a rail.
     * 0/1 are ground, 2 is normal air, 6 is special air. +E60 is the
     * successful boost timer (set only after the game pays the can cost). */
    if (!p->enabled || !p->player || !isfinite(p->now)
        || !isfinite(p->speed) || !isfinite(p->vertical_speed)
        || !isfinite(p->position[0]) || !isfinite(p->position[1])
        || !isfinite(p->position[2])) {
        memset(s, 0, sizeof *s);
        return 0;
    }
    int continuous = s->ready && p->player == s->previous.player
        && p->scene == s->previous.scene
        && p->now > s->previous.now && p->now - s->previous.now <= 0.25;
    if (continuous) {
        float distance2 = 0;
        for (unsigned i = 0; i < 3; ++i) {
            float d = p->position[i] - s->previous.position[i];
            distance2 += d * d;
        }
        if (distance2 > 80.0f * 80.0f) continuous = 0;
    }
    int air = p->action == 2 || p->action == 6;
    int previous_air = s->previous.action == 2 || s->previous.action == 6;
    int ground = p->action <= 1;
    if (!continuous) {
        memset(s, 0, sizeof *s);
    } else if (air) {
        if (!previous_air) {
            s->jump_armed = s->previous.action <= 1 || s->previous.action == 3;
            s->air_since = p->now;
            s->descending = 0;
        }
        if (p->vertical_speed < -0.2f) s->descending = 1;
        s->landing_until = 0;
    } else {
        if (ground && previous_air && s->jump_armed
            && s->descending && p->now - s->air_since >= 0.10)
            s->landing_until = p->now + 0.065;
        s->jump_armed = s->descending = 0;
        if (!ground) s->landing_until = 0;
    }
    if (continuous && !s->previous.boost_timer && p->boost_timer) {
        s->boost_active = 1;
        s->boost_kick_until = p->now + 0.12;
    }
    if (!p->boost_timer || p->action > 7) {
        s->boost_active = 0;
        s->boost_kick_until = 0;
    }
    s->previous = *p;
    s->ready = 1;
    unsigned amplitude = p->action == 3 && fabsf(p->speed) > 0.2f ? 24 : 0;
    if (p->now < s->landing_until) amplitude = 42;
    if (s->boost_active) {
        unsigned boost = p->now < s->boost_kick_until ? 64 : 32;
        if (boost > amplitude) amplitude = boost;
    }
    return amplitude;
}
