# Web fonts (self-hosted, T592; replaces Source Serif 4 from T532)

Both fonts are the Latin subset of the variable-weight build, copied unchanged from the npm registry to
`src/arena/site/static/fonts/`. Read from the registry on 2026-12-16. Licence: SIL Open Font License 1.1.
The sha256 values are checked by `tests/unit/test_site_font.py`.

| Font | Use | Package | File | Bytes | sha256 | Licence file |
|---|---|---|---|---|---|---|
| Plus Jakarta Sans (weights 200 to 800) | headings, site name, big numbers | `@fontsource-variable/plus-jakarta-sans@5.3.1` | `files/plus-jakarta-sans-latin-wght-normal.woff2` | 27,348 | `153fc85b70298beeb1d61a5f723331649e7f23bb77302a66e61cb3e2fbdb5e79` | `third_party/licenses/plus-jakarta-sans-OFL.txt` |
| DM Sans (weights 100 to 1000) | body text and UI | `@fontsource-variable/dm-sans@5.3.1` | `files/dm-sans-latin-wght-normal.woff2` | 36,932 | `9fea608a947e67020c33cad9a6fe3d60c54119dfb8cff87768a8117a15ed7543` | `third_party/licenses/dm-sans-OFL.txt` |

Loaded from this site with `font-display: swap`, never from a third party (the site makes no third-party request).
No italic files are shipped: the browser slants the upright face, which is acceptable for the few italic words on the site.
Characters outside the Latin subset fall back to the system sans stack named after each family in `style.css`.
