/* VVFP Fraternal Twins -- "Fraternal Twins and Triplets" (all five games; the owner, 2026-12-30: "can you build an
   optional Fraternal Twins/Triplets patch that makes them possible? 50% chance for twins/triplet births to be
   fraternal instead of identical").

   THE STOCK GAMES.  A delivery makes its first baby with the villager creator and every other one with a copy routine
   that takes the first baby's sex, head, body, likes and dislikes (VV1 0x43C840, VV2 0x44CEC0, VV3 0x4566E0, VV4
   0x45D9B0, VV5 0x4687F0): twins and triplets are always identical but for their names.

   WHAT THIS DOES.  One spot in that routine, after everything is copied and before the baby is named.  Only when the
   delivery called it (the return addresses on the stack): the second baby is fraternal on rand(100) < 50.  The third
   is copied from the second: when that one is identical to the first, so is the third; when it is fraternal, the third
   is, on rand(100), a third one of its own (below 50), the second's copy as the game made it (below 75) or the
   first's double (the rest).  So twins are 50% identical and 50% fraternal; triplets 50% all identical, 25% two
   identical and one different, 25% all different (the owner, 2026-12-31: "can it be possible for two babies in a
   triplet bundle to be identical?").  A baby of its own gets, by the same rolls as a first baby,
     sex        rand(100) < 50 a boy, else a girl (the game's own even chance);
     head       The Lost Children to New Believers: rand(100) < 5, or no parent known, any head; else (father's +
                mother's) / 2 + rand(3) - 1, kept within 0..29.  A New Home: any head of the baby's sex, or by its
                parents when "VVFP VV1 Genetics.dll" is there (VvfpGeneticsHead);
     body       any body, by the bound the game's own creator uses (read from it as it runs: Fix Vanilla Bugs makes
                it 30 in The Tree of Life and New Believers);
     likes, dislikes   The Secret City to New Believers: the game's two routines; the earlier two: the creator's
                rolls, with its bound read from it as it runs.  Custom Stuff's words may then take their place, as for
                any new villager ("VVFP Custom Likes.dll" VvfpCustomLikesPicked).
   The name comes after, so it fits the sex, and so do the logs.  Everything else stays the game's copy: the parents,
   the family, the age and the skills.  All the rolls are the game's own rand.

   NOT TOUCHED.  Every other copy is exact: The Silver Mirror (VV2 0x4217F9), the Crystal of Reflections and the amber
   vial (VV3 0x45F2D0), an island event's own copy (Story / Cheat Upgrades calls the routine itself).  The Golden Child
   and any baby of its family (199, A New Home) keep the Golden Child's look.  How often twins and triplets come, and
   how many babies there are, is not changed.  A skin tone is Skin Tones' own (its Twins and triplets sliders).

   Every way a village gets a twin goes through the delivery: the pregnancy tick as you play, the load-time catch-up
   and Time Warp, Abandoned Infants' and an island event's pregnancies.  (The Heathen camp's own litters, "VVFP Heathen
   Aging.dll" deliver(), are made one by one by the creator: never identical.)

   INSTALLING.  VvfpStartup(game, shipped), from "VVFP More Companions.dll" (the fourth word, bit 3).  The site, the
   creator's bounds and the game's rand must hold what is expected, or nothing is written (install_sites.h). */
#include <windows.h>
#include <string.h>
#include "../shared/install_sites.h"

#define FRATERNAL_IN_100 50
#define THIRD_OWN_IN_100 50              /* the third baby of a fraternal birth: its own ... */
#define THIRD_AS_SECOND_IN_100 25        /* ... the second's copy; the rest the first's */
#define PLACES_MAX 62
#define GOLDEN_FAMILY 0xC7

static const char GENETICS_DLL[] = "VVFP VV1 Genetics.dll";
static const char CUSTOM_LIKES_DLL[] = "VVFP Custom Likes.dll";

typedef struct {
    unsigned int site, length;           /* whole instructions, moved into the stub's page */
    unsigned char stock[8];
    unsigned int rand;
    unsigned int inner_at, inner;        /* the copy routine's return address at the site, when it is a shared one's */
    unsigned int outer_at, twin, triplet; /* the delivery's own two return addresses */
    unsigned int sex, boy, head, body;   /* the record's fields; a girl is boy + 1 */
    unsigned int parents;                /* father's head, father's body, mother's head, mother's body (0: none) */
    unsigned int likes, dislikes, places;
    unsigned int like_bound, dislike_bound;  /* VV1/VV2: the creator's `push n` of each word roll */
    unsigned int roll_likes, roll_dislikes;  /* VV3-VV5: thiscall(likes), thiscall(dislikes; likes) */
    unsigned int body_bound;             /* the creator's `push n` of the body roll (VV1: a boy's; 0x0B on, a girl's) */
} ft_game;

static const ft_game GAMES[6] = {
    { 0 },
    { 0x43CA17u, 8, { 0x8B, 0x54, 0x24, 0x10, 0x8D, 0x4C, 0x24, 0x14 }, 0x402F10u, 0, 0, 0x30, 0x42F026u, 0x42F072u,
      0x350, 1, 0x360, 0x364, 0, 0x398, 0x3A8, 4, 0x43C483u, 0x43C527u, 0, 0, 0x43C61Fu },
    { 0x44D0ACu, 6, { 0x89, 0x8E, 0xB8, 0x05, 0x00, 0x00 }, 0x4031A0u, 0, 0, 0x34, 0x43BEE4u, 0x43BF30u,
      0x538, 1, 0x548, 0x54C, 0x5B0, 0x5F0, 0x6E8, 62, 0x44CA12u, 0x44CAB0u, 0, 0, 0x44CC35u },
    { 0x4567C3u, 6, { 0x8D, 0x8E, 0x6C, 0x0E, 0x00, 0x00 }, 0x4032D0u, 0x14, 0x45F2ABu, 0x24, 0x460438u, 0x4604ADu,
      0xDC8, 0, 0xDF0, 0xDF4, 0xE2C, 0xFB4, 0xFC0, 3, 0, 0, 0x455400u, 0x4548C0u, 0x456520u },
    { 0x45DA92u, 6, { 0x8D, 0x8E, 0x34, 0x1C, 0x00, 0x00 }, 0x4036D0u, 0x10, 0x466361u, 0x1C, 0x4688F3u, 0x468996u,
      0x1B90, 0, 0x1BB8, 0x1BBC, 0x1BF4, 0x1E60, 0x1E6C, 3, 0, 0, 0x45D840u, 0x45D300u, 0x45F2AEu },
    { 0x4688E5u, 6, { 0x8D, 0x8E, 0x34, 0x1C, 0x00, 0x00 }, 0x403660u, 0x14, 0x46FDCEu, 0x28, 0x4731C4u, 0x47325Fu,
      0x1B90, 0, 0x1BB8, 0x1BBC, 0x1BF4, 0x1F5C, 0x1F68, 3, 0, 0, 0x465080u, 0x464B00u, 0x4685B3u },
};

typedef int (__cdecl *rand_fn)(int bound);
typedef void (__fastcall *likes_fn)(int *likes, void *edx);
typedef void (__fastcall *dislikes_fn)(int *dislikes, void *edx, int *likes);
typedef int (__stdcall *genetics_fn)(const unsigned char *mother, int index, int sex, int rolled);
typedef void (__stdcall *picked_fn)(unsigned char *record);

static const ft_game *g_game;
static int g_number, g_installed, g_fraternal;
static struct { int sex, head, body, likes[PLACES_MAX], dislikes[PLACES_MAX]; } g_first;   /* this birth's first baby */

static int roll(int bound) {
    return ((rand_fn)(UINT_PTR)g_game->rand)(bound);
}

static int pushed(unsigned int va) {
    return *(const unsigned char *)(UINT_PTR)(va + 1u);
}

static int *field(unsigned char *record, unsigned int at) {
    return (int *)(void *)(record + at);
}

static FARPROC companion(const char *dll, const char *name) {
    HMODULE module = GetModuleHandleA(dll);
    return module != NULL ? GetProcAddress(module, name) : NULL;
}

/* One list as the first two games' creators roll it: two chances of 30 in 100, the second only after the first; each
   word any of the game's, never one already in it (nor, for the dislikes, in the likes `not_in`). */
static void roll_words(int *list, int bound, const int *not_in) {
    int count = 0, k, i, word, taken;
    for (i = 0; i < (int)g_game->places; ++i) {
        list[i] = -1;
    }
    if (roll(100) < 30) {
        count = roll(100) < 30 ? 2 : 1;
    }
    for (k = 0; k < count; ++k) {
        do {
            word = roll(bound);
            taken = 0;
            for (i = 0; i < k; ++i) {
                taken |= list[i] == word;
            }
            for (i = 0; not_in != NULL && i < (int)g_game->places; ++i) {
                taken |= not_in[i] == word;
            }
        } while (taken);
        list[k] = word;
    }
}

static int roll_head(const unsigned int *stack, unsigned char *baby, int boy) {
    int head;
    if (g_number == 1) {
        genetics_fn genetics = (genetics_fn)(void *)companion(GENETICS_DLL, "VvfpGeneticsHead");
        head = roll(boy ? 19 : 20);
        if (genetics != NULL && stack[0] % 0x3D8u == 0) {
            /* saved by the copy routine: [0] the delivery's EDI, the mother's byte offset in the records; [1] its
               ESI, whose second word is the records */
            const unsigned char *records = *(const unsigned char *const *)(UINT_PTR)(stack[1] + 4u);
            head = genetics(records + stack[0], (int)(stack[0] / 0x3D8u), boy ? 1 : 2, head);
        }
        return head;
    }
    {
        const int *parents = field(baby, g_game->parents);
        if (roll(100) < 5 || (parents[0] == 0 && parents[1] == 0 && parents[2] == 0 && parents[3] == 0)) {
            return roll(30);
        }
        head = (parents[0] + parents[2]) / 2 + roll(3) - 1;
    }
    return head < 0 ? 0 : head > 29 ? 29 : head;
}

/* The first baby's sex, looks and words, off its copy (the second baby, before anything is changed), and onto the
   third. */
static void keep_first(unsigned char *baby) {
    g_first.sex = *field(baby, g_game->sex);
    g_first.head = *field(baby, g_game->head);
    g_first.body = *field(baby, g_game->body);
    memcpy(g_first.likes, field(baby, g_game->likes), g_game->places * sizeof(int));
    memcpy(g_first.dislikes, field(baby, g_game->dislikes), g_game->places * sizeof(int));
}

static void as_first(unsigned char *baby) {
    *field(baby, g_game->sex) = g_first.sex;
    *field(baby, g_game->head) = g_first.head;
    *field(baby, g_game->body) = g_first.body;
    memcpy(field(baby, g_game->likes), g_first.likes, g_game->places * sizeof(int));
    memcpy(field(baby, g_game->dislikes), g_first.dislikes, g_game->places * sizeof(int));
}

/* `stack`: the copy routine's stack at the site; `baby`: the record it is filling in. */
static void __cdecl another_baby(const unsigned int *stack, unsigned char *baby) {
    unsigned int from = stack[g_game->outer_at / 4u];
    picked_fn picked;
    int boy;
    if ((from != g_game->twin && from != g_game->triplet)
        || (g_game->inner != 0 && stack[g_game->inner_at / 4u] != g_game->inner)) {
        return;                          /* not a birth: an exact copy */
    }
    if (from == g_game->twin) {
        g_fraternal = roll(100) < FRATERNAL_IN_100;
        keep_first(baby);
    }
    if (!g_fraternal || (g_number == 1 && *field(baby, 0x36C) == GOLDEN_FAMILY)) {
        return;
    }
    if (from == g_game->triplet) {
        int third = roll(100);
        if (third >= THIRD_OWN_IN_100) {
            if (third >= THIRD_OWN_IN_100 + THIRD_AS_SECOND_IN_100) {
                as_first(baby);
            }
            return;                      /* (else the second baby's copy, as the game made it) */
        }
    }
    boy = roll(100) < 50;
    *field(baby, g_game->sex) = (int)g_game->boy + !boy;
    *field(baby, g_game->head) = roll_head(stack, baby, boy);
    *field(baby, g_game->body) = roll(pushed(g_game->body_bound + (g_number == 1 && !boy ? 0x0Bu : 0u)));
    if (g_game->roll_likes != 0) {
        ((likes_fn)(UINT_PTR)g_game->roll_likes)(field(baby, g_game->likes), NULL);
        ((dislikes_fn)(UINT_PTR)g_game->roll_dislikes)(field(baby, g_game->dislikes), NULL,
                                                       field(baby, g_game->likes));
    } else {
        roll_words(field(baby, g_game->likes), pushed(g_game->like_bound), NULL);
        roll_words(field(baby, g_game->dislikes), pushed(g_game->dislike_bound), field(baby, g_game->likes));
    }
    picked = (picked_fn)(void *)companion(CUSTOM_LIKES_DLL, "VvfpCustomLikesPicked");
    if (picked != NULL) {
        picked(baby);
    }
}

/* ---- installing ------------------------------------------------------------------------------- */

/* A creator's `push n` this reads: still a push, of a bound no larger than the game's lists. */
static int bound_holds(unsigned int va, int low, int high) {
    static const unsigned char push = 0x6A;
    return vvfp_site_holds(va, &push, 1) && pushed(va) >= low && pushed(va) <= high;
}

static unsigned char *put32(unsigned char *p, unsigned int value) {
    memcpy(p, &value, 4);
    return p + 4;
}

void __stdcall VvfpStartup(int game, unsigned int shipped) {
    static const unsigned char SAVE[] = { 0x9C, 0x60, 0x8D, 0x44, 0x24, 0x24, 0x56, 0x50 };
                                         /* pushfd; pushad; lea eax,[esp+0x24]; push esi; push eax */
    const ft_game *g;
    static unsigned char *page;            /* kept when an install is refused: asked again, the same page */
    static int sealed, refused;
    unsigned char *p;
    vvfp_site_write w;
    (void)shipped;
    if (g_installed || refused || game < 1 || game > 5) {
        return;
    }
    g = &GAMES[game];
    if (game == 1 ? !bound_holds(g->body_bound, 19, 19) || !bound_holds(g->body_bound + 0x0Bu, 20, 20)
                  : !bound_holds(g->body_bound, 29, 30)) {
        return;
    }
    if (g->like_bound != 0 && (!bound_holds(g->like_bound, 40, 62) || !bound_holds(g->dislike_bound, 40, 62))) {
        return;
    }
    if (page == NULL && (page = vvfp_code_page_alloc(4096)) == NULL) {
        return;
    }
    if (!sealed) {
        p = page;
        memcpy(p, g->stock, g->length);
        p += g->length;
        memcpy(p, SAVE, sizeof SAVE);
        p += sizeof SAVE;
        *p++ = 0xE8;
        p = put32(p, (unsigned int)((UINT_PTR)another_baby - ((UINT_PTR)p + 4u)));
        *p++ = 0x83; *p++ = 0xC4; *p++ = 0x08;               /* add esp, 8 */
        *p++ = 0x61; *p++ = 0x9D;                             /* popad; popfd */
        *p++ = 0xE9;
        p = put32(p, g->site + g->length - ((unsigned int)(UINT_PTR)p + 4u));
        if (!vvfp_code_page_seal(page, 4096)) {
            page = NULL;                 /* (it freed it) */
            refused = 1;                 /* the game stays as it is for this run */
            return;
        }
        sealed = 1;
    }
    g_game = g;
    g_number = game;
    vvfp_site_branch(&w, g->site, (int)g->length, g->stock, 0xE9, page);
    if (vvfp_install_sites(&w, 1)) {
        g_installed = 1;
    }
}

/* Whether the detour is in (tests). */
int __stdcall VvfpFraternalTwinsInstalled(void) {
    return g_installed;
}

BOOL WINAPI DllMain(HINSTANCE instance, DWORD reason, LPVOID reserved) {
    (void)reserved;
    if (reason == DLL_PROCESS_ATTACH) {
        DisableThreadLibraryCalls(instance);
    }
    return TRUE;
}
