# Good example (`proposed`: invented, not validated by the user)

Never reuse its names or values in a real project.

| | Name | Mobile | Desktop | For | Uses | |
| -- | -- | -- | -- | -- | -- | -- |
| V1 | `color/page` | #FAFAF7 | same | Background of every screen | 6 | renamed from `c1` |
| V2 | `color/action/primary` | #1D4E3A | same | Main button | 9 | kept |
| V3 | `text/title` | 24 | 40 | Title of a screen | 4 | new |
| V4 | `space/card/padding` | 16 | 24 | Inside of a card | 8 | new |

**Left out:** 13 px (one text), `#EEE` (kit only), the greens inside the logo.

**Questions**

- Q1. `#1D4E3A` (9 buttons) and `#1F5040` (2 buttons) look the same. Keep one? I recommend `#1D4E3A`. The two buttons would change.

## Why it is good

* Each name says a use, and one name holds both screen sizes.
* The close colors are a question, with what it would change.
* Nothing is written before the answer.
