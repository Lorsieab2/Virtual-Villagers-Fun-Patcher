/* The games' bytes and Unicode letters, both ways: a letter's one Windows-1252 byte, or 0 for a letter it does
   not have (a control and the five bytes it leaves undefined among them).  The same table as native/vvfp_unicode_text's VG_CP1252 and
   src/vv_game_text.py. */
#ifndef VVFP_CP1252_LETTER_H
#define VVFP_CP1252_LETTER_H

static const unsigned short VV_CP1252_HIGH[32] = {  /* 0x80-0x9F */
    0x20AC, 0x0000, 0x201A, 0x0192, 0x201E, 0x2026, 0x2020, 0x2021,
    0x02C6, 0x2030, 0x0160, 0x2039, 0x0152, 0x0000, 0x017D, 0x0000,
    0x0000, 0x2018, 0x2019, 0x201C, 0x201D, 0x2022, 0x2013, 0x2014,
    0x02DC, 0x2122, 0x0161, 0x203A, 0x0153, 0x0000, 0x017E, 0x0178
};

static unsigned char vv_cp1252_letter(unsigned int cp) {
    unsigned int k;
    if ((cp >= 0x20 && cp < 0x7F) || (cp >= 0xA0 && cp <= 0xFF)) {
        return (unsigned char)cp;
    }
    for (k = 0; cp != 0 && k < 32; ++k) {
        if (VV_CP1252_HIGH[k] == cp) {
            return (unsigned char)(0x80 + k);
        }
    }
    return 0;
}

/* The letter of one of the games' bytes; 0 for the five undefined ones. */
static unsigned int vv_cp1252_code(unsigned char byte) {
    return byte >= 0x80 && byte < 0xA0 ? VV_CP1252_HIGH[byte - 0x80] : byte;
}

#endif
