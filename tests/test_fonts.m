/*
 * test_fonts.m — the faces slim ships: registered from the library's bytes,
 * and found by the names and weights the tokens ask for.
 */
#import "SlimFonts.h"

#include "slim_test.h"

static void fonts_register_and_again(void) {
    SLIM_CHECK_MSG(SlimRegisterFonts(), "every face registers");
    SLIM_CHECK_MSG(SlimRegisterFonts(), "a second call is harmless");
}

static void each_weight_finds_its_face(void) {
    static const struct {
        const char *family;
        int weight;
        const char *face;
    } faces[] = {
        {"IBM Plex Sans", 400, "IBMPlexSans"},        {"IBM Plex Sans", 500, "IBMPlexSans-Medm"},
        {"IBM Plex Sans", 600, "IBMPlexSans-SmBld"},  {"IBM Plex Sans", 700, "IBMPlexSans-Bold"},
        {"IBM Plex Mono", 400, "IBMPlexMono"},        {"IBM Plex Mono", 500, "IBMPlexMono-Medm"},
        {"IBM Plex Mono", 600, "IBMPlexMono-SmBld"},  {"IBM Plex Mono", 700, "IBMPlexMono-Bold"},
        {"Tug Keys", 400, "TugKeys"},                 {"Tug Keys", 500, "TugKeys-Medium"},
        {"Tug Keys", 700, "TugKeys-Bold"},            {"Tug Keys Mono", 400, "TugKeysMono"},
        {"Tug Keys Mono", 500, "TugKeysMono-Medium"}, {"Tug Keys Mono", 700, "TugKeysMono-Bold"},
    };
    SlimRegisterFonts();
    for (size_t i = 0; i < sizeof(faces) / sizeof(faces[0]); i++) {
        CTFontRef font = SlimFontResolve(faces[i].family, faces[i].weight, 13);
        NSString *name = CFBridgingRelease(CTFontCopyPostScriptName(font));
        char msg[160];
        snprintf(msg, sizeof(msg), "%s at %d is %s: got %s", faces[i].family, faces[i].weight, faces[i].face,
                 name.UTF8String);
        SLIM_CHECK_MSG([name isEqualToString:@(faces[i].face)], msg);
    }
}

const slim_test_case slim_font_tests[] = {
    {"slim's fonts register, and a second time harmlessly", fonts_register_and_again},
    {"each weight of a shipped family finds its own face", each_weight_finds_its_face},
    {NULL, NULL},
};
