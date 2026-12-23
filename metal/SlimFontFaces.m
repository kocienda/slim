/*
 * SlimFontFaces.m — the faces slim ships, registered from the library's own
 * bytes.
 *
 * This file and the bytes are objects of their own in libslim.a, and nothing
 * else in the library refers to either. The linker takes an object from an
 * archive only when something asks for it, so an app that never calls
 * SlimRegisterFonts carries no font. Keep it so: a call from SlimFonts.m
 * would put a megabyte in every app that draws a word.
 */
#import "SlimFonts.h"

/* The table scripts/build.sh writes over the files in fonts/. */
typedef struct {
    const uint8_t *bytes;
    uint64_t size;
} slim_font_face;
extern const slim_font_face slim_font_faces[];
extern const uint64_t slim_font_face_count;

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
      for (uint64_t i = 0; i < slim_font_face_count; i++) {
          if (!register_face(&slim_font_faces[i])) {
              all = NO;
          }
      }
    });
    return all;
}
