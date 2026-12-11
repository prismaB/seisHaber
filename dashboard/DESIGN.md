# seisHaber frontend

## Public news

The visual reference is GreyDEC 27. Chrome inspection at 1440 × 900 and
390 × 844 showed a black page, white hero text, off-white section text
(`#f5f5f7`), amber accents (`#ffc84d`), and a 1px navigation rule at
8% white. The reference declares `Grey Sans` using a Geist variable
font file and platform fallbacks. Its display title computes to 86.4px
on desktop and 48px on mobile at weight 400. Navigation measures 86px
on desktop and 68px on mobile, with 72px and 24px horizontal padding at
the inspected widths. Desktop reference sections use heading measures
between 900px and 1080px. The footer uses a 1px rule at 11% white.

The publication uses these proportions for its header and headline.
The reading layout starts the feed beneath the heading, uses a 1080px
maximum width, and keeps longer prose to 72 characters per line.
A solid sticky header supports reading over moving content. Source
names receive the amber accent. Compact form fields, thin rules and a
pill-shaped submit button establish the visual hierarchy.

The Geist files are distributed under the SIL Open Font License.
Approved logos belong in `dashboard/public/brand/`; set the public URL
in `dashboard/src/brand.ts`.

## Editorial workspace

Public Linear application references show compact sidebar navigation,
short row heights, close-set controls and a bordered right-hand
properties surface. The editorial application uses a 214px desktop
sidebar, 32px filters, 43px minimum list rows and a neutral palette
with violet selection. At tablet widths, the sidebar becomes an icon
rail and the article panel opens as a dedicated workspace view.

The management frontend is available in Vite development mode over
loopback. A production deployment needs server-side access controls
before exposing the shared management API to external traffic.
