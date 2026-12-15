# Branding Specification

## Purpose
The browser tab, bookmarks and home-screen shortcuts show the Perform Compass icon instead of a generic globe.

## Requirements

### Requirement: App icon
The frontend SHALL serve a compass icon as `/favicon.svg`, `/favicon.ico`, `/apple-touch-icon.png`, `/icon-192.png`, `/icon-512.png` and `/icon-maskable-512.png`, and `index.html` SHALL link them via `rel="icon"`, `rel="apple-touch-icon"` and `rel="manifest"` (`/manifest.webmanifest`).

#### Scenario: Tab icon
- **WHEN** the page is opened
- **THEN** the declared icon links resolve to real images (not the SPA fallback) and the manifest icons resolve too
