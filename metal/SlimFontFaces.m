/*
 * SlimFontFaces.m — the faces slim ships, registered from the library's own
 * bytes.
 *
 * This file holds the bytes and is an object of its own in libslim.a, and
 * nothing else in the library refers to it. The linker takes an object from an
 * archive only when something asks for it, so an app that never calls
 * SlimRegisterFonts carries no font. Keep it so: a call from SlimFonts.m
 * would put a megabyte in every app that draws a word.
 */
#import "SlimFonts.h"

/* The files in fonts/, as they are. A font added there is added here, twice:
 * its bytes, and its line in the table under them. scripts/check-fonts.sh
 * fails for one that is not embedded, and the compiler for one that is not in
 * the table. #embed is C23's, and clang takes it in every language, saying so
 * once a use. */
#pragma clang diagnostic push
#pragma clang diagnostic ignored "-Wc23-extensions"
#pragma clang diagnostic error "-Wunused-const-variable"
static const uint8_t plex_mono_bold[] = {
#embed "../fonts/IBMPlexMono-Bold.woff2"
};
static const uint8_t plex_mono_bold_italic[] = {
#embed "../fonts/IBMPlexMono-BoldItalic.woff2"
};
static const uint8_t plex_mono_italic[] = {
#embed "../fonts/IBMPlexMono-Italic.woff2"
};
static const uint8_t plex_mono_medium[] = {
#embed "../fonts/IBMPlexMono-Medium.woff2"
};
static const uint8_t plex_mono_regular[] = {
#embed "../fonts/IBMPlexMono-Regular.woff2"
};
static const uint8_t plex_mono_semi_bold[] = {
#embed "../fonts/IBMPlexMono-SemiBold.woff2"
};
static const uint8_t plex_sans_bold[] = {
#embed "../fonts/IBMPlexSans-Bold.woff2"
};
static const uint8_t plex_sans_bold_italic[] = {
#embed "../fonts/IBMPlexSans-BoldItalic.woff2"
};
static const uint8_t plex_sans_extra_light[] = {
#embed "../fonts/IBMPlexSans-ExtraLight.woff2"
};
static const uint8_t plex_sans_italic[] = {
#embed "../fonts/IBMPlexSans-Italic.woff2"
};
static const uint8_t plex_sans_light[] = {
#embed "../fonts/IBMPlexSans-Light.woff2"
};
static const uint8_t plex_sans_medium[] = {
#embed "../fonts/IBMPlexSans-Medium.woff2"
};
static const uint8_t plex_sans_regular[] = {
#embed "../fonts/IBMPlexSans-Regular.woff2"
};
static const uint8_t plex_sans_semi_bold[] = {
#embed "../fonts/IBMPlexSans-SemiBold.woff2"
};
static const uint8_t plex_sans_text[] = {
#embed "../fonts/IBMPlexSans-Text.woff2"
};
static const uint8_t plex_sans_thin[] = {
#embed "../fonts/IBMPlexSans-Thin.woff2"
};
static const uint8_t keys_bold[] = {
#embed "../fonts/TugKeys-Bold.woff2"
};
static const uint8_t keys_medium[] = {
#embed "../fonts/TugKeys-Medium.woff2"
};
static const uint8_t keys_regular[] = {
#embed "../fonts/TugKeys-Regular.woff2"
};
static const uint8_t keys_mono_bold[] = {
#embed "../fonts/TugKeysMono-Bold.woff2"
};
static const uint8_t keys_mono_medium[] = {
#embed "../fonts/TugKeysMono-Medium.woff2"
};
static const uint8_t keys_mono_regular[] = {
#embed "../fonts/TugKeysMono-Regular.woff2"
};
#pragma clang diagnostic pop

typedef struct {
    const uint8_t *bytes;
    size_t size;
} slim_font_face;

#define FACE(bytes) {bytes, sizeof(bytes)}
static const slim_font_face slim_font_faces[] = {
    FACE(plex_mono_bold),
    FACE(plex_mono_bold_italic),
    FACE(plex_mono_italic),
    FACE(plex_mono_medium),
    FACE(plex_mono_regular),
    FACE(plex_mono_semi_bold),
    FACE(plex_sans_bold),
    FACE(plex_sans_bold_italic),
    FACE(plex_sans_extra_light),
    FACE(plex_sans_italic),
    FACE(plex_sans_light),
    FACE(plex_sans_medium),
    FACE(plex_sans_regular),
    FACE(plex_sans_semi_bold),
    FACE(plex_sans_text),
    FACE(plex_sans_thin),
    FACE(keys_bold),
    FACE(keys_medium),
    FACE(keys_regular),
    FACE(keys_mono_bold),
    FACE(keys_mono_medium),
    FACE(keys_mono_regular),
};
#undef FACE

/* Core Text registers a font held in memory through this call alone. It is
 * deprecated in macOS 15 in favour of two that cannot do it: the descriptors
 * made from data are never found by a lookup, and registering by URL needs a
 * file, which a library does not have. */
static bool register_font(CGFontRef font, CFErrorRef *error) {
#pragma clang diagnostic push
#pragma clang diagnostic ignored "-Wdeprecated-declarations"
    return CTFontManagerRegisterGraphicsFont(font, error);
#pragma clang diagnostic pop
}

static bool register_face(const slim_font_face *face) {
    CGDataProviderRef data = CGDataProviderCreateWithData(NULL, face->bytes, face->size, NULL);
    CGFontRef font = data ? CGFontCreateWithDataProvider(data) : NULL;
    CGDataProviderRelease(data);
    if (!font) {
        return false;
    }
    CFErrorRef error = NULL;
    bool there = register_font(font, &error);
    if (!there && error) {
        /* The app has registered the face itself, so it is there to draw with. */
        const CFIndex code = CFErrorGetCode(error);
        there = code == kCTFontManagerErrorAlreadyRegistered || code == kCTFontManagerErrorDuplicatedName;
        CFRelease(error);
    }
    CGFontRelease(font);
    return there;
}

BOOL SlimRegisterFonts(void) {
    static BOOL all;
    static dispatch_once_t once;
    dispatch_once(&once, ^{
      all = YES;
      for (size_t i = 0; i < sizeof(slim_font_faces) / sizeof(slim_font_faces[0]); i++) {
          if (!register_face(&slim_font_faces[i])) {
              all = NO;
          }
      }
    });
    return all;
}
