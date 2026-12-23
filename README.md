# Slim

Slim draws user interfaces natively on macOS, in C and Objective-C, with no web view and no dependencies beyond Apple's frameworks. It runs on macOS 15 and later.

It has two layers:

- **Slim** is the drawing. Functions such as `slim_push_button_draw` turn a control's state into a **display list**, a flat list of boxes, shadows, text and icons. The list can be drawn on the GPU with Metal or with Core Graphics.
- **Slak** is the behaviour. It puts slim's controls in an AppKit view and makes them act as AppKit's own do: buttons, switches, segmented controls, lists, text fields, menus and tooltips, with the pointer and the keyboard.

The controls are push button, popup button, switch, chip, badge, list row, segmented control, text field, menu and tooltip. There are 20 themes, all of [Lucide](https://lucide.dev)'s icons, and the system's own symbols.

Slim is young. Its API still changes, and its controls do not support accessibility yet.

## Add it to your app

Slim is a Swift package. In Xcode, choose *File ▸ Add Package Dependencies…*, enter `https://github.com/kocienda/slim.git`, and set the rule to *Exact Version*. In a `Package.swift`, add it to `dependencies`:

```swift
.package(url: "https://github.com/kocienda/slim.git", exact: "0.1.0")
```

It has two products. Add both `Slim` and `Slak` to your target, or `Slim` alone if you want the drawing and not the behaviour.

**Name an exact version.** While the major version is 0, a new minor version, such as 0.2.0, may change the API. A patch, such as 0.1.1, does not. [`release-notes/`](release-notes) says what each version asks an app to change.

**Turn on dead-code stripping**, the *Dead Code Stripping* build setting (`DEAD_CODE_STRIPPING`). An app then carries only the parts of slim it uses. A small app that drew with slim and used none of its fonts was 117 KB with it and 2.6 MB without. SwiftPM's release builds do this already.

Your app must be for macOS 15 or later. Slim is built with Xcode 27. It should build with Xcode 26.3, which has not been tried.

## Use it

This is a window with one button. To run it, make a folder with these two files in it. The first is `Package.swift`:

```swift
// swift-tools-version: 6.0
import PackageDescription

let package = Package(
    name: "hello",
    platforms: [.macOS(.v15)],
    dependencies: [
        .package(url: "https://github.com/kocienda/slim.git", exact: "0.1.0"),
    ],
    targets: [
        .executableTarget(name: "hello", dependencies: [
            .product(name: "Slim", package: "slim"),
            .product(name: "Slak", package: "slim"),
        ]),
    ]
)
```

The second is `Sources/hello/main.swift`:

```swift
import AppKit
import Slak
import Slim

final class Hello: NSObject, NSApplicationDelegate {
    // Slim keeps pointers to these two, so they stay where they are.
    let measurer = UnsafeMutablePointer<slim_measurer>.allocate(capacity: 1)
    let ui = UnsafeMutablePointer<slim_ui>.allocate(capacity: 1)
    var surface: SlakSurface!
    var window: NSWindow!

    func applicationDidFinishLaunching(_ notification: Notification) {
        SlimRegisterFonts()
        measurer.initialize(to: SlimCoreTextMeasurer())
        slim_ui_init(ui, slim_theme_named("ironclad"), measurer)

        let view = SlakView(frame: NSRect(x: 0, y: 0, width: 320, height: 120))
        view.background = slim_token_color(ui.pointee.theme, "tug7-surface-global-primary-normal-default-rest",
                                           slim_rgba(0, 0, 0, 1))
        surface = SlakSurface(view: view, root: slim_id_root())
        let button = surface.addPart(.momentary, id: slim_id_child(slim_id_root(), "greet"),
                                     at: slim_point(x: 24, y: 40)) { [ui] list, id, origin, look in
            "Greet".withCString { label in
                "hand".withCString { icon in
                    var face = slim_push_button()
                    face.label = label
                    face.icon = icon
                    face.emphasis = SLIM_EMPHASIS_FILLED
                    face.role = SLIM_ROLE_ACTION
                    face.size = SLIM_SIZE_MD
                    face.pointer = look.pointer
                    return slim_push_button_draw(list, ui, id, origin, &face)
                }
            }
        }
        button.target = self
        button.action = #selector(greet)
        surface.refresh()

        window = NSWindow(contentRect: view.frame, styleMask: [.titled, .closable], backing: .buffered, defer: false)
        window.isReleasedWhenClosed = false
        window.contentView = view
        window.center()
        window.makeKeyAndOrderFront(nil)
        NSApp.activate()
    }

    @objc func greet() {
        print("Hello")
    }

    func applicationShouldTerminateAfterLastWindowClosed(_ app: NSApplication) -> Bool { true }
}

let hello = Hello()
NSApplication.shared.delegate = hello
NSApplication.shared.setActivationPolicy(.regular)
NSApplication.shared.run()
```

Then, in that folder:

```sh
swift run
```

`SlimRegisterFonts` gives the app IBM Plex, the typeface slim is designed around. An app that never calls it carries no fonts if it strips dead code, and its text is drawn in the system's.

For a view drawn by the GPU, see `SlimView` in `appkit/SlimView.h`. The headers in `include/` are all an app can call, and their comments are the reference.

## Build it from a clone

You need Xcode or its command line tools, and nothing else:

```sh
bash scripts/build.sh
```

That makes `build/libslim.a`, a demo app and the development programs. With [`just`](https://just.systems) installed, `just slim-build` does the same, and `just` lists every command.

If Apple's Metal compiler is installed, the shaders are compiled into the library. If not, their source goes in and macOS compiles it as the app runs, which is also what the package does. To install the compiler:

```sh
xcodebuild -downloadComponent MetalToolchain
```

### Use the library

An Objective-C program can also be compiled against `build/libslim.a`. Save this as `hello.m`. It is the same window:

```objc
#import <AppKit/AppKit.h>
#import "SlakSurface.h"
#import "SlimFonts.h"

@interface Hello : NSObject <NSApplicationDelegate>
@end

@implementation Hello {
    NSWindow *_window;
    SlakSurface *_surface;
    slim_measurer _measurer;
    slim_ui _ui;
}

- (SlakView *)makeView {
    SlimRegisterFonts();
    _measurer = SlimCoreTextMeasurer();
    slim_ui_init(&_ui, slim_theme_named("ironclad"), &_measurer);
    slim_ui *ui = &_ui;

    SlakView *view = [[SlakView alloc] initWithFrame:NSMakeRect(0, 0, 320, 120)];
    view.background = slim_token_color(ui->theme, "tug7-surface-global-primary-normal-default-rest",
                                       slim_rgba(0, 0, 0, 1));
    _surface = [[SlakSurface alloc] initWithView:view root:slim_id_root()];
    SlakPart *button = [_surface addPart:SlakPartMomentary
                                      id:slim_id_child(slim_id_root(), "greet")
                                      at:(slim_point){24, 40}
                                    draw:^(slim_display_list *list, slim_id itemId, slim_point origin, SlakLook look) {
                                      slim_push_button face = {.label = "Greet",
                                                               .icon = "hand",
                                                               .emphasis = SLIM_EMPHASIS_FILLED,
                                                               .role = SLIM_ROLE_ACTION,
                                                               .size = SLIM_SIZE_MD,
                                                               .pointer = look.pointer};
                                      return slim_push_button_draw(list, ui, itemId, origin, &face);
                                    }];
    button.target = self;
    button.action = @selector(greet:);
    [_surface refresh];
    return view;
}

- (void)greet:(SlakPart *)sender {
    NSLog(@"Hello");
}

- (void)applicationDidFinishLaunching:(NSNotification *)note {
    SlakView *view = [self makeView];
    _window = [[NSWindow alloc] initWithContentRect:view.frame
                                          styleMask:NSWindowStyleMaskTitled | NSWindowStyleMaskClosable
                                            backing:NSBackingStoreBuffered
                                              defer:NO];
    _window.releasedWhenClosed = NO;
    _window.contentView = view;
    [_window center];
    [_window makeKeyAndOrderFront:nil];
    [NSApp activate];
}

- (BOOL)applicationShouldTerminateAfterLastWindowClosed:(NSApplication *)app {
    return YES;
}
@end

int main(void) {
    @autoreleasepool {
        Hello *hello = [Hello new];
        NSApplication.sharedApplication.delegate = hello;
        [NSApp setActivationPolicy:NSApplicationActivationPolicyRegular];
        [NSApp run];
    }
}
```

Then build it and run it from slim's folder:

```sh
xcrun clang -fobjc-arc -fmodules -Icore -Imetal -Islak -Iappkit hello.m build/libslim.a \
    -framework AppKit -framework Metal -framework QuartzCore -framework CoreText \
    -framework CoreGraphics -framework ImageIO -framework UniformTypeIdentifiers -o hello
./hello
```

`demo/` is a whole app made this way.

## See it

```sh
just slim-demo                                       # the demo app: lists, controls, fields, icons, themes
just slim-gallery                                    # every control in every state, drawn with Metal
just slim-gallery --backend slak                     # the same controls live, answering the pointer and keys
just slim-gallery --page menu --out build/menu.png   # one page drawn to a picture, with no window
```

`just slim-gallery --list` names the pages, and `--theme` takes a theme's name.

## Find your way around

| Folder | What is in it |
|---|---|
| `core/` | The display list, the controls, the themes and the icons, in plain C |
| `metal/` | Drawing a display list on the GPU, the shaders, and fonts |
| `slak/` | Drawing one with Core Graphics, and the behaviour: views, surfaces, lists, fields, menus, tooltips |
| `appkit/` | `SlimView`, a view that draws with Metal |
| `include/`, `Package.swift` | The Swift package, and the headers an app sees |
| `fonts/` | IBM Plex and Tug Keys, which the build embeds |
| `demo/`, `gallery/` | The demo app and the gallery |
| `tests/` | The test suite |
| `reference/`, `drive/`, `readings/` | A window of AppKit's own controls, the program that makes the same gesture in it and in slak, and what AppKit did |
| `package-check/` | A small Swift app that uses the package, to prove it |
| `release-notes/` | What each version changed |
| `scripts/`, `tools/` | The build, the lab, the release, and the tools that make the icon table and compare readings |
| `briefs/` | The findings and decisions behind each piece of work |

[`READING.md`](READING.md) is the record of what was measured, and how AppKit's controls were seen to behave.

## Test it

```sh
just ci             # under a minute, on this Mac: the build, the package, the scripts and the tools
just slim-replay    # seconds, on this Mac: slak's lists against what AppKit's did
just test-slim      # the whole suite, on macOS 15, 26 and 27
just ci-full        # just ci, then the suite
```

The suite opens windows and takes the pointer, so it runs in throwaway virtual machines and not on the Mac you work at. [`scripts/lab/README.md`](scripts/lab/README.md) says what that needs.

`just ci` needs [ShellCheck](https://www.shellcheck.net), [Bun](https://bun.sh) and Python 3. `just slim-replay` needs Bun, and so does `just slim-icons`, which writes the icon table again after a change in `tools/`.

## Release it

A release is a tag on `main`, such as `0.1.0`, and nothing else in the repository holds the number.

```sh
just bless                     # could slim be released now, and what is in the way
just release minor --dry-run   # the whole walk, with nothing run
just release minor             # the walk: major, minor or patch
```

`just release` has the notes drafted, runs the full tests, pushes `main`, uses the pushed commit from a Swift app, and only then makes the tag and the version's page on GitHub. It prints each command that changes something and asks before running it, so it needs a terminal. Enter means yes. If you say no, or something fails, `just release` carries on from there. Words after the component steer the notes: `just release minor say more about menus`.

Read the notes when they are shown, and answer `e` to change them. Say yes to the tag only when you mean it. A tag that has been pushed is never moved, because apps that fetched the version would refuse the new one. If a version turns out to be bad, release the next patch, and say so in its notes.

It needs what `just ci` and the lab need, and [`gh`](https://cli.github.com) and [`claude`](https://claude.com/claude-code), both signed in. `python3 scripts/release.py --help` lists the steps.

## Where it came from

Slim began inside Tug, a macOS app, and its looks are those of Tug's own interface. You will meet that history in three places:

- The controls are ports of Tug's web components, which comments call "the deck". Names such as `tug-button.css` say which file a control's measurements came from.
- Those ports were checked pixel by pixel against the originals in WebKit, by a tool the comments and `READING.md` call "the oracle". Both the originals and the oracle are in Tug.
- `READING.md` and every brief but `briefs/slim-move-brief.md` were written there. Where they name a file under `tugslim/`, it is the same path here without that folder. Other paths they name are Tug's.

## License

MIT; see [`LICENSE`](LICENSE). The icons and fonts have licenses of their own, in [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md). If your app ships them, pass those on.
