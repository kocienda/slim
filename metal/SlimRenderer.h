/*
 * SlimRenderer.h — draws a display list on Metal.
 *
 * The renderer only consumes a list. It walks it in order, batching each run
 * of same-kind elements into one instanced draw, so painter's order is the
 * list's order; text is shaped by Core Text and its glyphs rasterized into an
 * atlas the renderer owns.
 */
#import <CoreGraphics/CoreGraphics.h>
#import <Foundation/Foundation.h>
#import <Metal/Metal.h>

#include "slim.h"

NS_ASSUME_NONNULL_BEGIN

/* The pixel format every slim target uses: 8-bit BGRA, blended in sRGB
 * space as a browser blends. */
extern const MTLPixelFormat SlimPixelFormat;

/* The shaders the build embedded in the library: `size` bytes that are a Metal
 * library when `compiled`, and otherwise the source, which is what a build
 * with no Metal toolchain carries (scripts/build.sh). */
typedef struct {
    const void *bytes;
    uint64_t size;
    uint64_t compiled;
} slim_shader_code;
extern const slim_shader_code slim_shaders;

/* A Metal library of `code`, whose bytes must outlive it: loaded when it is
 * compiled, and compiled here when it is source. Nil, with `error` set, when
 * Metal refuses it. A source with warnings gives a library and an `error`. */
id<MTLLibrary> _Nullable SlimShaderLibrary(id<MTLDevice> device, slim_shader_code code, NSError **error);

/* Adds a rounded rect with per-corner radii (in the rect's own units) to
 * `path`, y down from the top left, as WebKit builds one: Core Graphics' own
 * rounded rect when the corners agree, else four Béziers with WebKit's
 * control-point factor. Both backends draw a box's shape with it. */
void SlimPathAddRoundedRect(CGMutablePathRef path, CGRect r, slim_corners radii);

@interface SlimRenderer : NSObject

@property(nonatomic, readonly) id<MTLDevice> device;
@property(nonatomic, readonly) id<MTLCommandQueue> queue;

/* Whether a list has drawn anything that needs the glyph atlas: text, a
 * vector, or a box Core Graphics draws (a gradient or rounded corners). The
 * atlas is made then and not before, so a view of plain quads never holds its
 * 16 MB. */
@property(nonatomic, readonly) BOOL madeAtlas;

/* A renderer of the embedded shaders. Nil, with `error` set, when Metal
 * refuses them. */
- (nullable instancetype)initWithDevice:(id<MTLDevice>)device error:(NSError **)error;

/* A renderer of the shaders in `library`. */
- (nullable instancetype)initWithDevice:(id<MTLDevice>)device
                                library:(id<MTLLibrary>)library
                                  error:(NSError **)error;

/* Encodes `list` into `commandBuffer`, clearing `target` to `clear` first.
 * `scale` is pixels per point. The list may be reused as soon as this
 * returns. */
- (void)encodeList:(const slim_display_list *)list
     commandBuffer:(id<MTLCommandBuffer>)commandBuffer
            target:(id<MTLTexture>)target
             clear:(slim_color)clear
             scale:(float)scale;

@end

NS_ASSUME_NONNULL_END
