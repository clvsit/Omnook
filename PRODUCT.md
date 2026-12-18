# Omnook

<!-- impeccable:product-schema 1 -->

## Platform

web

## Product Purpose

Repository evidence: Omnook is a local multimedia workspace with a Vue frontend and local media services. This task concerns the `/video` surface only.

## Capabilities and Constraints

The video page supports local files and network video URLs, thumbnail browsing, search, author filtering, sorting, favorites, saved playback progress, continuous playback, playback speed, picture in picture, fullscreen, player sizing, directory scanning and random video clipping with quiz status. Preserve existing service contracts and saved settings.

## Brand Commitments

Confirmed by the user for the video page: a modern interface with a light media library and dark player. The existing shared navigation remains part of the workspace.

## Evidence on Hand

Implementation: `src/components/VideoPlayer.vue`, `src/layout/AppShell.vue`, `src/router/index.js` and `README.md`. Browser review fixtures are synthetic and isolated from the user's media service; fixture media titles are not product content.

## Open Decisions

Audience details beyond the repository's local media workflow, wider product positioning, and a product-wide redesign were not established in this task.
