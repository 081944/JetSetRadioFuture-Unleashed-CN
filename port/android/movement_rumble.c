#include "movement_rumble.h"
#include <math.h>
#include <string.h>

unsigned jsrf_movement_rumble_step(JsrfMovementRumble *s,
                                  const JsrfMovementSample *p)
{
    /* +E50's dispatch table: 2 = ground (99CA0), 3 = rail (97CB0),
     * 6 = airborne (98CF0). +CD4 is forward speed, +CDC vertical speed. */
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
    if (!continuous) {
        memset(s, 0, sizeof *s);
    } else if (p->action == 6) {
        if (s->previous.action != 6) {
            s->jump_armed = s->previous.action == 2 || s->previous.action == 3;
            s->air_since = p->now;
            s->descending = 0;
        }
        if (p->vertical_speed < -0.2f) s->descending = 1;
        s->landing_until = 0;
    } else {
        if (p->action == 2 && s->previous.action == 6 && s->jump_armed
            && s->descending && p->now - s->air_since >= 0.10)
            s->landing_until = p->now + 0.065;
        s->jump_armed = s->descending = 0;
        if (p->action != 2) s->landing_until = 0;
    }
    s->previous = *p;
    s->ready = 1;
    if (p->action == 3 && fabsf(p->speed) > 0.2f) return 24;
    return p->now < s->landing_until ? 42 : 0;
}
