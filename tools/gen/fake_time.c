/* A clock shim for the fixture maker: with FAKE_TIME set to Unix seconds, openssl signs and time-stamps "at" that
 * moment, so signing times and token times are fixed and chosen. Build: cc -shared -fPIC -o fake_time.so fake_time.c */
#define _GNU_SOURCE
#include <stdlib.h>
#include <sys/time.h>
#include <time.h>

static long fake(void) { const char *s = getenv("FAKE_TIME"); return s ? atol(s) : -1; }

time_t time(time_t *t) {
    long f = fake();
    if (f < 0) { struct timespec ts; clock_gettime(CLOCK_REALTIME, &ts); if (t) *t = ts.tv_sec; return ts.tv_sec; }
    if (t) *t = f;
    return f;
}

int gettimeofday(struct timeval *tv, void *tz) {
    long f = fake();
    (void)tz;
    if (f < 0) { struct timespec ts; clock_gettime(CLOCK_REALTIME, &ts); tv->tv_sec = ts.tv_sec; tv->tv_usec = ts.tv_nsec / 1000; return 0; }
    tv->tv_sec = f; tv->tv_usec = 0;
    return 0;
}
