/* A stand-in "VVFP Devotion Faith.dll" for arrival_harness.c: the two exports VVFP Cause of Death takes the
   Devotion Faith from at a save (cod_faith.inc), with what the harness hands it (StubDevotionFaithSet) in place of
   the practices the real companion counts (native/vvfp_devotion_faith).  Never shipped. */
#include <windows.h>

#define STUB_MAX 16

static struct {
    const void *record;
    int before;
    int after;
    int times;
} entries[STUB_MAX];
static int count;
static int forgotten;

void __stdcall StubDevotionFaithSet(const void *record, int before, int after, int times) {
    if (count < STUB_MAX) {
        entries[count].record = record;
        entries[count].before = before;
        entries[count].after = after;
        entries[count].times = times;
        ++count;
    }
}

int __stdcall StubDevotionFaithForgotten(void) {
    return forgotten;
}

int __stdcall VvfpDevotionFaithTake(const void *record, int *before, int *after) {
    int i, times;
    for (i = 0; i < count; ++i) {
        if (entries[i].record == record) {
            *before = entries[i].before;
            *after = entries[i].after;
            times = entries[i].times;
            entries[i] = entries[--count];
            return times;
        }
    }
    return 0;
}

void __stdcall VvfpDevotionFaithForget(void) {
    count = 0;
    ++forgotten;
}

BOOL WINAPI DllMain(HINSTANCE instance, DWORD reason, LPVOID reserved) {
    (void)instance;
    (void)reason;
    (void)reserved;
    return TRUE;
}
