# Good example (`proposed`: invented, not validated by the user)

Never reuse its names or values in a real project.

Part: "Cart", Mobile. 64 values checked: 20 right, 38 to link, 6 to decide.

**To link, nothing moves:** `color/surface` (9 layers), `text/body` (12), `space/gap/default` (17).

| | Where | Now | Closest | What would move | Recommendation |
| -- | -- | -- | -- | -- | -- |
| F1 | Total of the order | text 15 | `text/body` 14 | 1 px smaller | D. Used once, so always a fix |
| F2 | Three delete buttons | color #B42318 | none close | – | S, `color/action/danger` |
| F3 | Card of a product (main component) | radius 22 | `radius/card` 20 | Also "Wishlist" | D |
| F4 | Photo of one card | gap 7 | `space/gap/small` 8 | 1 px | D. Used once, to discuss |

**No use in the file:** `color/info`.

## Why it is good

* What moves nothing is one answer; the rest is picked one by one.
* F3 says what else moves, and is listed once for all its instances.
* Nothing is changed before the answer.
