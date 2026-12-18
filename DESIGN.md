---
name: Omnook Video
description: Scoped visual reference for /video and its video shell variant.
colors:
  primary: "#4f46e5"
  primary-hover: "#4338ca"
  canvas: "#f7f8fc"
  surface: "#fff"
  text: "#202330"
  muted: "#686d7c"
  border: "#e6e7ed"
  focus: "#8178ed"
  player: "#13151c"
  stage: "#0c0d12"
  player-text: "#c4c6d1"
  player-muted: "#a2a6b8"
  current-row: "#efedfc"
  favorite: "#efedff"
  search: "#f7f8fa"
typography:
  headline:
    fontFamily: '"Inter", "PingFang SC", "Microsoft YaHei", sans-serif'
    fontSize: "28px"
    fontWeight: 750
    letterSpacing: "-.03em"
  title:
    fontSize: "24px"
    fontWeight: 700
    lineHeight: 1.5
    letterSpacing: "-.02em"
  library-title:
    fontSize: "20px"
    fontWeight: 700
  body:
    fontSize: "16px"
    fontWeight: 600
    lineHeight: 1.6
  label:
    fontSize: "14px"
rounded:
  control: "6px"
  input: "8px"
  row: "9px"
  action: "10px"
  panel: "14px"
spacing:
  compact: "8px"
  control: "12px"
  inset: "16px"
  section: "24px"
components:
  button-primary:
    backgroundColor: "{colors.primary}"
    textColor: "{colors.surface}"
    rounded: "{rounded.action}"
    padding: "0 16px"
    height: "42px"
  button-primary-hover:
    backgroundColor: "{colors.primary-hover}"
  button-favorite:
    backgroundColor: "{colors.surface}"
    rounded: "{rounded.input}"
    padding: "0 13px"
    height: "38px"
  search:
    backgroundColor: "{colors.search}"
    textColor: "{colors.text}"
    rounded: "{rounded.input}"
    padding: "0 11px"
    height: "44px"
  library:
    backgroundColor: "{colors.surface}"
    rounded: "{rounded.panel}"
  library-row-current:
    backgroundColor: "{colors.current-row}"
    rounded: "{rounded.row}"
  player:
    backgroundColor: "{colors.player}"
    textColor: "{colors.player-text}"
    rounded: "{rounded.panel}"
---

# Design System: Omnook Video

## Overview

**Creative North Star: "Light media library and dark player"**

This reference applies only to `/video` and the shell styles activated for that route. It does not prescribe the appearance of unrelated app routes. The confirmed direction is a modern, familiar media interface: watching has the strongest visual presence, while a light library makes the next video easy to find.

The dark player, restrained indigo accents and compact controls support the existing local and network media workflow. No wider brand positioning was established. Surface-specific strategy remains in `.impeccable/surfaces/video.md`.

**Key Characteristics:**

- A dark playback stage beside a light browsing panel.
- Compact metadata, clear selection states and native video transport controls.
- Responsive library placement and a compact mobile navigation strip.

## Colors

### Primary

Indigo identifies the primary action, active tabs, favorites and playback selection. The primary-hover token deepens the main button; focus is a distinct lighter violet.

### Neutral

Canvas separates the route from the white library. Text, muted and border provide hierarchy without extra cards. Player and stage create the dark viewing area; player-text and player-muted remain legible within it. Current-row and favorite are pale selection surfaces. Search has a subtly tinted field background.

**The Scoped Palette Rule.** Apply these tokens within the video surface; preserve the independent visual systems of other routes.

## Typography

The video workspace uses the headline token's font stack throughout. Inter is an optional installed font; no fonts are downloaded. PingFang SC and Microsoft YaHei provide system CJK fallbacks, followed by sans-serif.

Headline is the page title; title is the current video's heading; library-title names the browsing panel. Body describes the two-line media row title, not a universal paragraph style. Metadata and compact labels have a 14px floor; body text and library titles use 16px. Mobile inputs remain 16px for comfortable entry. Tabular numerals stabilize counts, progress and duration. At the mobile breakpoint the page title becomes (26px), video title (22px), and media-row title remains (16px). Long video names wrap; row titles clamp to two lines.

## Layout

The desktop shell sidebar is (248px), or (76px) collapsed. Video content uses (24px 28px 40px) padding. The main grid gives the player remaining width and the library (380px), separated by (24px). At widths of (1600px) and above the library becomes (380px) with a (28px) gap. From (901px) through (1200px), it uses (300px) and an (18px) gap; through (1050px) it stacks into one column. Cinema mode always gives the player a full-width row and moves the library below.

The library is sticky at (20px) on desktop. Its virtual list height is `clamp(320px, calc(100dvh - var(--library-header-height, 240px) - 130px), 720px)`. At (900px) and below the library is static, its list is (480px) high, and route padding becomes (20px 16px 32px). The shared navigation becomes a (64px) horizontal icon strip with scrolling links. At (520px) and below, size controls span the width and metadata/options stack.

Video aspect ratio follows media metadata, with landscape, portrait and square fallbacks. Standard landscape width is `min(92%, 1080px)`; compact landscape is `min(72%, 720px)`. Square modes retain their orientation-specific width caps. On desktop widths above 900px, portrait videos instead size from window height: standard uses `clamp(280px, calc(100dvh - 380px), 820px)`, compact uses `clamp(240px, calc(100dvh - 480px), 560px)`, large uses `clamp(320px, calc(100dvh - 280px), 1000px)`, and cinema uses `clamp(360px, calc(100dvh - 260px), 1200px)`. Width follows the source aspect ratio. Outside cinema mode, the portrait player frame and details are centered with a 680px width cap. These portrait overrides are desktop-only. The empty viewport keeps a (320px) minimum height. Video uses `object-fit: contain`; thumbnails use cover cropping. Metadata and size settings sit below the player without an additional card wrapper.

## Elevation & Depth

The video player and library use tonal contrast and a fine border rather than drop shadows. The inherited shell sidebar uses a translucent white surface and blur; its existing gradient brand mark has an ambient shadow. Existing quiz status panels retain their utility-class styling and small status-icon shadows. These are not a new route-wide elevation scale.

## Shapes

Large panels use the panel radius; controls use smaller curves and fine borders. Current rows use the row radius, and thumbnails use the control radius. Creator avatars and status indicators are circular. The player clips its contents to its panel corners. The mobile library radius tightens to (12px).

## Components

- **Primary action:** solid indigo, compact icon and label; darker on hover. Disabled controls reduce opacity to (.45) and use a not-allowed cursor.
- **Favorite action:** white bordered button; a pale violet surface, indigo text and filled star identify selection. Library row favorites remain separate buttons from video selection.
- **Search and filters:** a tinted search field, underlined active text tabs, and paired native author/sort selects. Search focus changes its border; controls also receive the shared visible focus outline.
- **Library rows:** thumbnail, two-line title, author and metadata. Current selection uses a pale violet background, title emphasis and a thumbnail playback overlay. Saved progress appears as a thin thumbnail bar. Failed thumbnails use a neutral inline icon; no fabricated artwork is required.
- **Player:** native browser video controls handle transport. A separate lower toolbar contains autoplay, playback speed, picture in picture and fullscreen. Browser capability and current-media state control availability. The top line reports playback state and format.
- **Size selector:** a compact segmented group with a white active segment and indigo label. Cinema mode changes layout while settings and progress retain existing persistence.
- **Feedback:** preserve separate empty-library and filtered-empty states, scanning, clipping/quiz status, and recoverable service/playback errors. Network-video entry remains an expandable form in the library.
- **Accessibility and motion:** scoped buttons, inputs and selects use a visible focus outline (3px) with offset (3px). Buttons transition color/background/border (160ms ease); viewport width transitions (240ms cubic-bezier(.16, 1, .3, 1)). Reduced-motion preference disables transitions and animations inside the video workspace. The existing shell page transition is outside that scoped override. Maintain accessible names, pressed states and the native media controls.
- **Assets:** inline SVG icons and service-provided thumbnails; no canvas or authored bitmap assets. Review fixtures are synthetic, not product content.

## Do's and Don'ts

### Do:

- **Do** keep the light library and dark player relationship on the video route.
- **Do** preserve native browser media controls, visible focus and scoped reduced-motion handling.
- **Do** retain orientation-aware player sizing and the compact empty viewport.
- **Do** keep mobile navigation and media browsing reachable without horizontal page overflow.

### Don't:

- **Don't** apply this scoped visual reference to unrelated routes.
- **Don't** introduce required downloaded fonts or treat synthetic fixture media as product content.
- **Don't** wrap the video metadata in an extra card or replace failed thumbnails with invented media imagery.

## Article workspace · /articles

The article surface follows the user-approved management and reading sketches. Its rules are independent of the video palette above. See `docs/article-workspace.md` for behavior and validation.

Management uses a paper ground (#faf9f4), a quieter category rail (#f0f1e9), green text (#294a34), muted text (#63705e), fine separators (#dce0d2), and green primary actions (#34563e). The main composition is a category rail and a dense article list; an information editor enters from the right. Desktop rail width is 186px, reducing to 160px at intermediate widths. At 760px and below, filters wrap above the list and article metadata reflows into rows. Controls use 6px radii and visible green focus outlines.

Reading hides global navigation, centers a configurable text measure, and shows an optional 210px Markdown outline. Serif text remains the default, with the existing sans option. Reader controls retain paper, light and dark themes. On mobile the outline becomes a dismissible overlay, while voice and appearance controls stay within the viewport. The upload dialog uses a file selector beside per-file metadata and stacks on mobile. Favor short color transitions and disable motion for reduced-motion preference.
