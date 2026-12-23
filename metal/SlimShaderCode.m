/*
 * SlimShaderCode.m — the shaders, as the library carries them.
 *
 * With SLIM_METALLIB naming a compiled Metal library, that; without, the
 * source, straight from its two files, with the header both sides read ahead
 * of the shaders. scripts/build.sh names one when Apple's Metal compiler is
 * there, and compiles this file a second time, as the source, for the tests.
 */
#import "SlimRenderer.h"

/* #embed is C23's. Clang takes it in every language and says so, once a use. */
#pragma clang diagnostic push
#pragma clang diagnostic ignored "-Wc23-extensions"
__attribute__((aligned(16))) static const uint8_t code[] = {
#ifdef SLIM_METALLIB
#embed SLIM_METALLIB
#else
#embed "slim_shader_types.h"
    ,
#embed "SlimShaders.metal"
#endif
};
#pragma clang diagnostic pop

const slim_shader_code slim_shaders = {
    .bytes = code,
    .size = sizeof(code),
#ifdef SLIM_METALLIB
    .compiled = 1,
#endif
};
