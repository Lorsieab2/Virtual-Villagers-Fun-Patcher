/* scroll_popup.h -- the popups "VVFP Scrolling Popups.dll" gives scrollbars, one row per popup class per game.

   THE ENGINE (all five games share it; every address below was read from the stock executables with capstone and
   is pinned by tests/test_scrolling_popups.py):
     * software rendering on one drawing context `ctx` (the game's global holder [ctx_global] -> holder, [holder]
       = ctx); ctx+0x08 / +0x0C the screen's width and height, ctx+0x60..+0x6C the clip rectangle (left, top, right,
       bottom, exclusive) every glyph and picture blit honours (the clip test VV4 0x407EE0);
     * pictures: the game's image table (`image_lookup`, stdcall(id) ret 4 -> the entry, whose +4 is the picture's
       file name) and its frame-strip constructor (`frame_image`, thiscall(strip; file, columns, rows) ret 0xC,
       0x34 bytes, the class every button and panel picture is); a strip's +4 holds the loaded file whose first field
       is its SDL_Surface (w +8, h +0xC).  The companion builds its own strips of the scrollbar pictures, once, from
       the game's own files, exactly as the game builds its button pictures (they are never freed);
     * `frame_draw`  thiscall(holder; strip, x, y, frame, float alpha) ret 0x14 (the 9-slice panels' own draw);
     * text: `justify` thiscall(holder; text, x, y, width, colour, font, measure_only) ret 0x1C -> height (the
       popups' body text; words wrap, a word wider than the box overflows it on a line of its own); `nbyte`
       thiscall(ctx; text, bytes, x, y, measure_only, colour, font) ret 0x1C -> advance (its words' widths);
     * the event pump hands every mouse event to one dispatcher, thiscall(manager; 1 move / 2 down / 3 up, x, y)
       ret 0xC, from one call site (`mouse_site`), coordinates already in the game's 800 x 600 / 1024 x 768 space;
       it never reads SDL_MOUSEWHEEL (0x403), which an SDL event watch sees (y at +20).

   A WORD WIDER THAN THE BOX.  The justified paragraph cannot place a word wider than its width: it backs off to
   an empty line and tries the same word again, for ever (the game hangs; tests/test_scrolling_popups.py runs it).
   So the class's every call of it -- the constructor's measures (`measure_sites`) and the draw -- is given the
   width of its widest word when that is wider than the box, and the box scrolls sideways over it.

   A POPUP CLASS (sp_class) is a panel (9-slice, any height) whose body text is drawn by one `call justify`
   (`draw_site`, with esi = the popup + `text` pushed as the text) and sized by one `call sizer` in its constructor
   (`size_site`, thiscall(popup; panel picture, width, height) ret 0xC, the panel then centred on the screen and the
   popup's buttons placed from the panel's bottom).  `reserve` says how the class keeps room below its text for
   its buttons, so the box the text may fill is the panel's bottom less that room (stock layout: panel height =
   text top + text height + room).

   Adding a game or a class (A New Home, The Lost Children, the other popups of docs/reports/popups/INVENTORY.md)
   is adding a row; A New Home and The Lost Children have no scroll art of their own and will name picture files
   shipped beside the companion (sp_art.file) instead of image ids. */
#ifndef VVFP_SCROLL_POPUP_H
#define VVFP_SCROLL_POPUP_H

/* How a class keeps room for its buttons below its text. */
enum {
    SP_RESERVE_EVENT_DIALOG = 1   /* the island-event dialog: with two choices ([event]->vtable[4]() true) 4 x the
                                     height of the first choice button, else 5/2 x the OK button's height */
};

typedef struct sp_class {
    unsigned int draw_site;      /* `call justify` drawing the body text */
    unsigned int size_site;      /* `call sizer` in the constructor */
    unsigned int sizer;          /* its target */
    unsigned int size_push;      /* its `push edi` of the height: edi holds the height the constructor then centres
                                    the panel's contents by, so a capped height is put in edi too */
    unsigned char draw_before[6];/* the bytes just before draw_site: add esi, text / push esi / mov ecx, edi */
    unsigned int text;           /* the body text, inside the popup (char[]) */
    unsigned int panel;          /* the panel rectangle: left, top, right, bottom (+0, +4, +8, +0xC) */
    unsigned int box;            /* the text box: x, y, width (+0, +4, +8) */
    unsigned int font;           /* the font the body is drawn in */
    int reserve;                 /* SP_RESERVE_* */
    unsigned int event;          /* the event the dialog shows (its vtable[4]: two choices) */
    unsigned int choice_button;  /* the first choice button */
    unsigned int ok_button;      /* the OK button */
    unsigned int text_cap;       /* the text field's size (not raised here: the 2000-byte cap stays) */
    unsigned int measure_sites[4]; /* the constructor's `call justify` measuring its texts (measure only) */
} sp_class;

/* One picture: an image-table id of the game (or, for the games without the art, a file shipped beside the
   companion: not used yet), cut into `columns` frames side by side; `trim` is its drawn part (left, top, width,
   height; the rest is transparent), measured from the pictures (0: the whole frame). */
typedef struct sp_art {
    unsigned int id;
    int columns;
    const char *file;
    int trim[4];
} sp_art;

/* The message box (theMessageBoxDlg; all five games share its layout): a text control (a label sized to its text,
   every line of it, no wrapping) and one or two buttons below it.  Its constructor asks the sizer for (panel
   picture, w = the wider of the text + 0x3C and the buttons + 0x3C, h = the text + a button + 0x3C) from one call
   (`size_site`, after `push eax; mov ecx, esi`) and then places the text (panel_h - h) / 2 + 0x14 below the top,
   centred, and the buttons from the panel's bottom.  Its vtable (written by every constructor before the sizer)
   tells its text control from the others when that is drawn. */
typedef struct sp_msgbox {
    unsigned int vtable, size_site, sizer;
} sp_msgbox;

/* A panel scrolled whole (the tip): its body draw (vtable+0x30) places everything by the panel rectangle
   (+0x14..+0x20), so the frame draw's call of it (`tail_site`) is made with that rectangle moved by the scroll
   position, under a clip.  Its constructor asks the sizer (after `size_before`) for (picture, w, h) and centres its
   contents by (panel - asked) / 2.  The box: `side` in from the sides, `top` below the top, and above
   `reserve_buttons` x the height of the button at `button`; `line` is an arrow's step. */
typedef struct sp_shift {
    unsigned int vtable, size_site, sizer;
    unsigned char size_before[3];
    unsigned int button;
    int reserve_buttons, top, side, line;
    /* SP_SHIFT_MEASURED (A New Home's and The Lost Children's island-event dialogs): the body is the text shown
       (`text_b` when the byte at `flag` is set -- the result replacing the question in a panel sized for the
       question --, else `text_a`), drawn centred `text_top` below the y the constructor keeps at `yfield`, in the
       font of the text manager at `font_mgr`; its size is measured when drawn (the game's height and width of a
       '\n'-broken text), and the room below it is what the constructor asked for less the text it measured. */
    int mode;
    unsigned int yfield, text_a, text_b, flag, font_mgr;
    int text_top;
    /* A tip that asks for more width than the screen holds (the later three's tutorial tips ask for the screen's
       whole width and more: The Secret City 0x23A + 0x48 wide, The Tree of Life 0x2FA + 0x48, New Believers 0x3EC
       + 0x48): its text (the pointer at `wrap_text`, in the font of the text manager at `font_mgr`) is wrapped at the
       width at `wrap_w`, which the constructor measured its height at with `wrap_height_fn` (font; text, width, float
       scale) ret 0xC.  0: not such a tip.  A tutorial tip (the byte at `tutorial` set and the dword at `tutorial_on`
       0) places its text at a fixed x the game chose to keep the whole text on the screen (The Tree of Life 0x12,
       New Believers 0x0A): only its frame runs past the screen's sides, so its width is kept as the game asks. */
    unsigned int wrap_text, wrap_w, wrap_height_fn;
    unsigned int tutorial, tutorial_on;
    int tutorial_is;              /* the dword's value that makes it a tutorial tip (The Lost Children: 1) */
    /* A New Home's and The Lost Children's tips draw their text's '\n' lines centred, the panel as wide as the widest
       line: the text comes from the string table, `call lookup_fn` (thiscall(text manager; id) ret 4, esi = the tip)
       at `lookup_sites` (the constructor's, which measures it, and the body draw's).  Both calls call the companion,
       which hands over the text with each line wider than the box broken at its spaces; the box: the screen's width
       capped as the size site caps it (the panel picture's cells are `lookup_cell` wide), less `side` each side. */
    unsigned int lookup_fn, lookup_sites[2];
    int lookup_cell;
} sp_shift;
#define SP_SHIFT_ASKED 0
#define SP_SHIFT_MEASURED 1

typedef struct sp_game {
    unsigned int justify, nbyte;
    unsigned int ctx_global;
    unsigned int image_lookup, frame_image;
    unsigned int frame_draw;
    unsigned int mouse_site, mouse_dispatch;
    int screen_w, screen_h;
    /* VerticalScrollTrack (18 x 220), VerticalScrollKnob (12 x 26), UpArrowButton / DownArrowButton (54 x 20, three
       18-pixel states), WideSlider2 (260 x 32), sliderhandle (16 x 32 / 23 x 30).  A New Home and The Lost Children
       have WideSlider2 and sliderhandle of their own (The Secret City's very pictures) but no vertical scrollbar:
       they borrow The Secret City's four, shipped as Images\vvfp_scroll_*.png (byte-identical copies; no game file
       is replaced) and loaded by name by the game's own picture loader. */
    sp_art up, down, track, knob, wide, handle;
    const sp_class *classes;
    int class_count;
    /* The text draw (holder; text, x, y, colour, font) ret 0x14 (`mov ecx, [ecx]; jmp` the core draw: '\n' starts a
       line) and the text control draw's one call of it (`ctl_site`, esi = the control, after `ctl_before`). */
    unsigned int text_draw, ctl_site;
    unsigned char ctl_before[4];
    sp_msgbox msgbox;
    /* The frame draw's tail (`mov edx, [esi]` .. `jmp` to the body draw, after the open fade's check; `tail_pops`
       5 for A New Home to The Secret City, 4 for The Tree of Life and New Believers), the panels scrolled whole,
       and the tip's per-line `call justify` (never stuck on a word wider than its box). */
    unsigned int tail_site;
    int tail_pops;
    const sp_shift *shifts;
    int shift_count;
    unsigned int widen_site;
    /* The text height (font; s) ret 4 and width (font; s, float scale) ret 8. */
    unsigned int height_fn, width_fn;
    /* The tombstone (the grave's readout; a fixed panel, 320 x 320 in A New Home and The Lost Children, 480 x 320
       in the later three): its vtable and its OK / Done button's field (placed 0x14 above the panel's bottom).
       A New Home and The Lost Children draw its lines in its body draw, each with the centred-block draw, whose one
       call of the core draw (`centre_site`, after `push edi; mov ecx, ebx`) the companion measures them at (Cause
       of Death's cause line, drawn from its hook in that body draw, is one of them); the later three make each
       line a text control, drawn by the text control draw (`ctl_site`). */
    unsigned int tomb_vtable, tomb_button;
    unsigned int centre_site, core_draw;
    /* The panels whose lines are text controls (each a label of the window; text boxes and buttons stay as the game
       draws them): when a line runs past the panel (a translation, a long name), every line is drawn moved by the
       scroll position under a clip set to the panel less 16 px on each side, above the controls in its lower half
       (its buttons), with the bars.  By vtable: the tombstone (the later three), the Roster of the Dead (The Secret
       City), Create Nickname (all five), Statistics (A New Home, The Lost Children). */
    const unsigned int *label_panels;
    int label_panel_count;
    /* ONE popup per island event (native/shared/one_popup.h): the choices at the end of the text are drawn as rows
       with the game's own answer-button picture (the one its island-event dialogs make their answers with: A New
       Home's and The Lost Children's ultra_wide_button.png, the later three's image 4 / 0x83 / 0x65, three frames:
       up, over, down) and the label in the game's ldwBurweed27, as the game's own answer buttons draw theirs
       (burweed_vtable below; the body text's own font when it cannot be told), in the game's button-label colour (the dword at
       `row_colour_va`; 0: black, A New Home's and The Lost Children's labels). */
    sp_art row;
    unsigned int row_colour_va;
    /* THE VILLAGER'S PICTURE SCROLLS WITH THE TEXT (the owner, 2026-11-14: "the villager's picture should scroll
       too!").  The island-event dialog's body draw calls the game's portrait draw once, `call portrait_fn` at
       `portrait_site` (after `push eax`; esi = the dialog), thiscall(villager or the villager table; `portrait_args`
       dwords) ret 4 x portrait_args:
         A New Home 0x4187E0 -> 0x4375F0 (the record's index, x 0x16D, y +0x68; +0x68 = the y the constructor keeps
           + 0x23 + three lines), The Lost Children 0x41F430 -> 0x445950 (the same);
         The Secret City 0x418510 -> 0x456CA0 (x +0x840, y +0x844, +0x83C), The Tree of Life 0x416EC0 -> 0x45F7C0
           (x +0x840 + 0x19, y +0x844, +0x83C, 1.0f, 1), New Believers 0x417660 -> 0x466EF0 (x +0x840, y +0x844,
           +0x83C, 1.0f, 1): the picture between the title (+0x84C, one line high) and the text (+0x854), the
           villager at +0x834 (0: none).
       The first two scroll the dialog's whole body (sp_shift), so the picture is drawn moved by the same scroll; the
       later three scroll the text box (sp_class), which then starts under the title and holds the picture first. */
    unsigned int portrait_site, portrait_fn;
    int portrait_args;
    /* LONG TITLES WRAP (the owner, 2026-11-16: "Long titles wrap; nothing is truncated").  The later three's
       island-event dialog draws its title ([dialog+0x54], a pointer: the text is never copied) on one line with the
       centred draw, `call title_fn` at `title_site` (after `push edx; mov ecx, edi`; esi = the dialog), thiscall(holder;
       text, centre x, y, colour, font) ret 0x14: The Secret City 0x418561 -> 0x40A070, The Tree of Life 0x416F1C ->
       0x409BE0, New Believers 0x4176B9 -> 0x409EB0.  A title wider than the text box is held there and drawn by the
       text's draw (sp_body) in as many centred lines as it needs at the top of the scrolled box, the picture and the
       text below it. */
    unsigned int title_site, title_fn;
    /* PRACTICALLY UNLIMITED TEXT in A New Home and The Lost Children (one_popup.h VvfpPopupWholeText).  Each island-
       event dialog's body draw (plain, encounter, crate) draws its '\n'-broken text in two calls of the centred-lines
       draw `whole_fn` (text manager; text, x, y, colour, font) ret 0x14: the first line, cut at its '\n', then the
       rest from that '\n' (`call` at whole_sites[k], after `push eax; push ebx`, ebx = the rest, esi = the dialog).
       That second call draws the rest of the companion's whole text instead when the field holds only its start:
       A New Home 0x4279A9, 0x418885, 0x42AA75 -> 0x4094C0; The Lost Children 0x433299, 0x41F4D5, 0x437545 ->
       0x4096B0. */
    unsigned int whole_sites[3];
    unsigned int whole_fn;
    /* THE CHOICES IN BURWEED (the owner, 2026-12-05: "for the events the game should use Burweed" -- "the choices").
       Every game makes its two fonts once at start-up, ldwBurweed27 with its own constructor (A New Home 0x4126F0,
       The Lost Children 0x4130F0, The Secret City 0x4244B0, The Tree of Life 0x41D890, New Believers 0x41E8B0),
       which gives the 8-byte font object this virtual table, and makes it the drawing context's default font
       ([ctx+0x5C], the one-line setter 0x408300 / 0x408590 / 0x408BD0 / 0x408430 / 0x408400): the font the game's
       own answer buttons, menus, "Food" and "Tech" are drawn in (a label with no font of its own draws in it).  The
       rows' labels are drawn in that font when [ctx+0x5C] is it (checked by this table), else in the body's. */
    unsigned int burweed_vtable;
} sp_game;

/* The later three's island-event dialog (sp_class): the title's y and the villager shown. */
#define SP_TITLE_Y 0x84Cu
#define SP_VILLAGER 0x834u

/* The tips (theTipDialog: tutorial and notices), all five games: the box 0x24 from the sides, 0x0A below the top
   (a tutorial tip's text starts 0x24 - 0x1A below it), above twice the OK button's height. */
static const sp_shift SP_VV1_SHIFTS[] = {
    {0x481AD0u, 0x436006u, 0x40C760u, {0x89, 0x46, 0x70}, 0x6Cu, 2, 0x0A, 0x24, 20,
     SP_SHIFT_ASKED, 0, 0, 0, 0, 0x68u, 0, 0, 0, 0, 0, 0, 0, 0x433970u, {0x435F37u, 0x4362F7u}, 64},
    /* A New Home's island events: plain (0x4286B0), encounter / two choices (0x41A460), crate / visitor (0x42D0E0). */
    {0x459AE4u, 0x428830u, 0x40C760u, {0x50, 0x8B, 0xCE}, 0, 0, 0, 0x0C, 20,
     SP_SHIFT_MEASURED, 0x6Cu, 0x277Fu, 0, 0, 0x50ACu, 0x23},
    {0x459578u, 0x41A634u, 0x40C760u, {0x52, 0x8B, 0xCE}, 0, 0, 0, 0x0C, 20,
     SP_SHIFT_MEASURED, 0x64u, 0x74u, 0x2783u, 0x50u, 0x50ACu, 0x23},
    {0x459BF8u, 0x42D2B4u, 0x40C760u, {0x52, 0x8B, 0xCE}, 0, 0, 0, 0x0C, 20,
     SP_SHIFT_MEASURED, 0x6Cu, 0x74u, 0x2783u, 0x50u, 0x50B0u, 0x23},
};
static const sp_shift SP_VV2_SHIFTS[] = {
    {0x48FAC8u, 0x443D86u, 0x40D140u, {0x00, 0x00, 0x00}, 0x74u, 2, 0x0A, 0x24, 20,
     SP_SHIFT_ASKED, 0, 0, 0, 0, 0x70u, 0, 0, 0, 0, 0x4Cu, 0x38u, 1, 0x441680u, {0x443C3Du, 0x4442D5u}, 64},
    /* The Lost Children's island events: plain (0x4348E0), two choices A (0x422380) and B, sacks and vials
       (0x439DD0). */
    {0x476DF8u, 0x434A6Bu, 0x40D140u, {0x50, 0x8B, 0xCE}, 0, 0, 0, 0x0C, 20,
     SP_SHIFT_MEASURED, 0x6Cu, 0x277Fu, 0, 0, 0x50ACu, 0x23},
    {0x476714u, 0x42255Fu, 0x40D140u, {0x52, 0x8B, 0xCE}, 0, 0, 0, 0x0C, 20,
     SP_SHIFT_MEASURED, 0x64u, 0x7Cu, 0x278Bu, 0x50u, 0x50B4u, 0x23},
    {0x476F30u, 0x439FA4u, 0x40D140u, {0x52, 0x8B, 0xCE}, 0, 0, 0, 0x0C, 20,
     SP_SHIFT_MEASURED, 0x6Cu, 0x74u, 0x2783u, 0x50u, 0x50B0u, 0x23},
};
static const sp_shift SP_VV3_SHIFTS[] = {{0x47F454u, 0x41DFF1u, 0x40DDD0u, {0x50, 0x8B, 0xCE}, 0x74u, 2, 0x0A, 0x24, 20,
                                          SP_SHIFT_ASKED, 0, 0, 0, 0, 0x70u, 0, 0x58u, 0x5Cu, 0x402480u, 0x4Cu, 0x38u}};
static const sp_shift SP_VV4_SHIFTS[] = {{0x48D47Cu, 0x41B4B9u, 0x40DE20u, {0x50, 0x8B, 0xCE}, 0x74u, 2, 0x0A, 0x24, 20,
                                          SP_SHIFT_ASKED, 0, 0, 0, 0, 0x70u, 0, 0x58u, 0x5Cu, 0x4026E0u, 0x4Cu, 0x38u}};
static const sp_shift SP_VV5_SHIFTS[] = {{0x49868Cu, 0x41BD13u, 0x40E310u, {0x50, 0x8B, 0xCE}, 0x74u, 2, 0x0A, 0x24, 20,
                                          SP_SHIFT_ASKED, 0, 0, 0, 0, 0x70u, 0, 0x58u, 0x5Cu, 0x402690u, 0x4Cu, 0x38u}};

/* The Secret City: the island-event dialog 0x4192F0. */
static const sp_class SP_VV3_CLASSES[] = {
    {0x418591u, 0x41983Fu, 0x40DDD0u, 0x41982Fu, {0x83, 0xC6, 0x58, 0x56, 0x8B, 0xCF}, 0x58u, 0x14u, 0x850u, 0x82Cu, SP_RESERVE_EVENT_DIALOG,
     0x50u, 0x85Cu, 0x864u, 2000u, {0x419611u, 0x419648u, 0x419681u, 0x4197F7u}},
};
/* The Tree of Life: the island-event dialog 0x417790. */
static const sp_class SP_VV4_CLASSES[] = {
    {0x416F4Cu, 0x417CEFu, 0x40DE20u, 0x417CDCu, {0x83, 0xC6, 0x58, 0x56, 0x8B, 0xCF}, 0x58u, 0x14u, 0x850u, 0x82Cu, SP_RESERVE_EVENT_DIALOG,
     0x50u, 0x85Cu, 0x864u, 2000u, {0x417AC7u, 0x417B00u, 0x417B3Bu, 0x417CA4u}},
};
/* New Believers: the island-event dialog 0x418020. */
static const sp_class SP_VV5_CLASSES[] = {
    {0x4176E9u, 0x418573u, 0x40E310u, 0x418563u, {0x83, 0xC6, 0x58, 0x56, 0x8B, 0xCF}, 0x58u, 0x14u, 0x850u, 0x82Cu, SP_RESERVE_EVENT_DIALOG,
     0x50u, 0x85Cu, 0x864u, 2000u, {0x41834Eu, 0x418387u, 0x4183C2u, 0x41852Bu}},
};

/* The panels whose lines are text controls (sp_game.label_panels). */
static const unsigned int SP_VV1_LABEL_PANELS[] = {0x45A120u, 0x459388u};               /* Statistics, Create Nickname */
static const unsigned int SP_VV2_LABEL_PANELS[] = {0x477640u, 0x47647Cu};               /* Statistics, Create Nickname */
static const unsigned int SP_VV3_LABEL_PANELS[] = {0x47F498u, 0x47F2C0u, 0x47F344u};    /* tombstone, Roster, Nickname */
static const unsigned int SP_VV4_LABEL_PANELS[] = {0x48D4ECu, 0x48D354u};               /* tombstone, Create Nickname */
static const unsigned int SP_VV5_LABEL_PANELS[] = {0x4986E8u, 0x498564u};               /* tombstone, Create Nickname */
#define SP_LABEL_PANELS(n) SP_VV##n##_LABEL_PANELS, (int)(sizeof SP_VV##n##_LABEL_PANELS / sizeof(unsigned int))

/* The four borrowed pictures (A New Home, The Lost Children). */
#define SP_BORROWED_ART                                                                                           \
    {0, 3, "vvfp_scroll_up.png"}, {0, 3, "vvfp_scroll_down.png"}, {0, 1, "vvfp_scroll_track.png"},               \
    {0, 1, "vvfp_scroll_knob.png"}

static const sp_game SP_GAMES[6] = {
    {0},
    {0, 0, 0x48B2E8u, 0, 0x40A070u, 0x4093E0u, 0x403C6Eu, 0x401FE0u, 800, 600,
     SP_BORROWED_ART, {0, 1, "WideSlider2.png"}, {0, 1, "sliderhandle.png", {0, 3, 12, 27}},
     NULL, 0,
     0x4094B0u, 0x40C197u, {0x8B, 0x4C, 0x24, 0x24}, {0x459AB0u, 0x427378u, 0x40C760u},
     0x40C9A3u, 5, SP_VV1_SHIFTS, 4, 0, 0x402100u, 0x402160u,
     0x481B58u, 0x88u, 0x409501u, 0x409160u, SP_LABEL_PANELS(1), {0, 3, "ultra_wide_button.png"}, 0,
     0x4188A6u, 0x4375F0u, 3, 0, 0, {0x4279A9u, 0x418885u, 0x42AA75u}, 0x4094C0u, 0x459274u},          /* vv1 */
    {0, 0, 0x499BC8u, 0, 0x40A270u, 0x4095D0u, 0x403EFEu, 0x402070u, 800, 600,
     SP_BORROWED_ART, {0, 1, "WideSlider2.png"}, {0, 1, "sliderhandle.png", {0, 3, 12, 27}},
     NULL, 0,
     0x4096A0u, 0x40CB77u, {0x8B, 0x4C, 0x24, 0x24}, {0x476DC4u, 0x432EE8u, 0x40D140u},
     0x40D383u, 5, SP_VV2_SHIFTS, 4, 0, 0x402190u, 0x4021F0u,
     0x48FB48u, 0x90u, 0x4096F1u, 0x409360u, SP_LABEL_PANELS(2), {0, 3, "ultra_wide_button.png"}, 0,
     0x41F4F6u, 0x445950u, 3, 0, 0, {0x433299u, 0x41F4D5u, 0x437545u}, 0x4096B0u, 0x476294u},          /* vv2 */
    {0x40A0C0u, 0x409AD0u, 0x4B34A8u, 0x42E6F0u, 0x40AF10u, 0x409F80u, 0x40451Eu, 0x4020A0u, 800, 600,
     {0x1B, 3, 0}, {0x1C, 3, 0}, {0x1D, 1, 0}, {0x1E, 1, 0}, {0x19, 1, 0}, {0x1A, 1, 0, {0, 3, 12, 27}},
     SP_VV3_CLASSES, (int)(sizeof SP_VV3_CLASSES / sizeof SP_VV3_CLASSES[0]),
     0x40A060u, 0x40D807u, {0x8B, 0x4C, 0x24, 0x24}, {0x47F3ACu, 0x41C53Fu, 0x40DDD0u},
     0x40E013u, 5, SP_VV3_SHIFTS, 1, 0x41E433u, 0x4021C0u, 0x402230u, 0x47F498u, 0x6Cu, 0, 0, SP_LABEL_PANELS(3), {0x04, 3, 0}, 0x4A460Cu,
     0x41853Au, 0x456CA0u, 3, 0x418561u, 0x40A070u, {0, 0, 0}, 0, 0x4807D4u},                          /* vv3 */
    {0x409C30u, 0x4094F0u, 0x4CB928u, 0x44C8A0u, 0x40AB10u, 0x409A00u, 0x404B02u, 0x402320u, 800, 600,
     {0xA3, 3, 0}, {0xA4, 3, 0}, {0xA5, 1, 0}, {0xA6, 1, 0}, {0xA1, 1, 0, {1, 1, 258, 30}},
     {0xA2, 1, 0, {3, 5, 16, 21}},
     SP_VV4_CLASSES, (int)(sizeof SP_VV4_CLASSES / sizeof SP_VV4_CLASSES[0]),
     0x409BD0u, 0x40CFC9u, {0x57, 0x51, 0x8B, 0xCD}, {0x48D3C4u, 0x419BE0u, 0x40DE20u},
     0x40E07Cu, 4, SP_VV4_SHIFTS, 1, 0x41B9B0u, 0x402500u, 0x402430u, 0x48D4ECu, 0x6Cu, 0, 0, SP_LABEL_PANELS(4), {0x83, 3, 0}, 0x4B8E34u,
     0x416EF5u, 0x45F7C0u, 5, 0x416F1Cu, 0x409BE0u, {0, 0, 0}, 0, 0x48D5A0u},                          /* vv4 */
    {0x409F00u, 0x409720u, 0x4DB0E8u, 0x44F760u, 0x40B010u, 0x409C30u, 0x404A92u, 0x4022D0u, 1024, 768,
     {0x81, 3, 0}, {0x82, 3, 0}, {0x83, 1, 0}, {0x84, 1, 0}, {0x7F, 1, 0, {1, 1, 258, 30}},
     {0x80, 1, 0, {3, 5, 16, 21}},
     SP_VV5_CLASSES, (int)(sizeof SP_VV5_CLASSES / sizeof SP_VV5_CLASSES[0]),
     0x409EA0u, 0x40D4B9u, {0x57, 0x51, 0x8B, 0xCD}, {0x4985D4u, 0x41A47Bu, 0x40E310u},
     0x40E56Cu, 4, SP_VV5_SHIFTS, 1, 0x41C200u, 0x4024B0u, 0x4023E0u, 0x4986E8u, 0x6Cu, 0, 0, SP_LABEL_PANELS(5), {0x65, 3, 0}, 0x4C6D24u,
     0x417692u, 0x466EF0u, 5, 0x4176B9u, 0x409EB0u, {0, 0, 0}, 0, 0x4987E8u},                          /* vv5 */
};

#endif /* VVFP_SCROLL_POPUP_H */
