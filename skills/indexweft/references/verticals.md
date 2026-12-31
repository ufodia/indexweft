# Verify the page against the underlying business

Use only the sections matching the page. Select a normal case and one that could reveal an expensive error. Capture the exact URL, locale, device, date, authoritative record and observed discrepancy. Keep account details and private addresses out of examples and reports.

## Structured data that survives a real check

1. Identify the page's main entity and the intended search feature. Look up the current [Google feature gallery](https://developers.google.com/search/docs/appearance/structured-data/search-gallery) and its requirements. Schema.org vocabulary and support for a particular search feature are separate questions.
2. Inspect the initial document and rendered page. Inventory JSON-LD including arrays and `@graph`, Microdata and RDFa. Follow local `@id` links across blocks. Find conflicting entities emitted by a theme, plugin or application. Multiple blocks alone are harmless when they agree.
3. Compare each consequential value with visible evidence and the authoritative source. Record `entity | property | rendered value | markup value | source | action`. Check locale, units, currency, date zone and availability. Omit unsupported optional facts. Report missing required evidence instead of inventing values.
4. For an authorized fix update the responsible template or data source. Retest a sibling page with different data and one missing an optional field. Remove stale values when the record changes. Keep [structured data policies](https://developers.google.com/search/docs/appearance/structured-data/sd-policies) in scope.
5. Report parsing, semantic consistency, feature eligibility and observed appearance independently. With public or approved material, check [Schema.org validation](https://validator.schema.org/) and the [Rich Results Test](https://search.google.com/test/rich-results) as appropriate. Keep private content local. A valid test cannot predict display.

## Local business and map results

Classify a staffed storefront, a business visiting customers, or a hybrid. Verify each actual branch against public business records and its authorized profile. Reconcile displayed name, phone, location or service area, regular and holiday hours, time zone, and booking destination. Distinguish formatting changes from different facts.

For a business that travels to customers, preserve any hidden home address. Never expose it through JSON-LD, maps or source code to satisfy a field requirement. If the [LocalBusiness feature](https://developers.google.com/search/docs/appearance/structured-data/local-business) requires facts that cannot be published, flag the eligibility limit. Check [profile rules](https://support.google.com/business/answer/3038177?hl=en) and [review restrictions](https://developers.google.com/search/docs/appearance/structured-data/review-snippet) before recommending changes.

**Test.** Open two branches with different Saturday hours. Check the visible hours, machine-readable schedule and booking preview for each. A copied phone number reaching the wrong branch is a user problem even if markup validates. Stop before placing a call, posting a review or making a reservation.

## Ecommerce and variants

Separate a category, a product overview, a selected variant and an editorial review. Pick two offers that differ in stock or price. Record the market, currency, SKU, customer eligibility, offer dates and shipping or tax assumptions. Compare the catalog, selected page, structured offer, merchant feed if available and a permitted checkout preview under the same conditions.

- Check [product variants](https://developers.google.com/search/docs/appearance/structured-data/product-variants) against the actual single-page or multi-page design. Inspect distinct product identifiers, shared `ProductGroup`, group identifier, `variesBy`, variant relationships and offer URLs. A shared block can describe multiple offers. Match by SKU and selection.
- Open each variant link in a clean session, switch variants, reload the copied link and go back. Confirm the intended size, image, availability, price and purchase state survive. Test expired offers, range prices and out-of-stock options where applicable.
- Suppose the blue medium shirt costs TRY 650, but its deep link opens the TRY 500 red small shirt. Repair preselection and matching offer data before changing copy. Reopen both links without placing an order. Flag unavailable feed or checkout evidence separately.

## Programmatic pages

Before generating a batch, choose representative high-demand, sparse, empty, stale, duplicate and translated records. Record how they were selected and what remains unsampled. Keep a distinct customer task and verifiable fact for each proposed destination.

| Test | Decision |
|---|---|
| Remove the variable name from two pages. Does either provide distinct information or an action for that location or product? | If both funnel readers through the same generic claims, recommend a shared destination or improve the underlying data. |
| A field goes missing or expires. Does another record's value leak into the page or markup? | Hold the affected template until the fallback is truthful and sibling records remain unchanged. |
| A town has no service, inventory or useful local information. | Do not fabricate a branch or publish a doorway. Provide an honest coverage checker where useful. |

Report counts for the tested sample only. A template defect calls for a regression test across the affected data states. A word count or uniqueness percentage cannot clear [doorway or scaled content abuse](https://developers.google.com/search/docs/essentials/spam-policies).

## Publishers, images and video

| Surface | Compare | Acceptance test |
|---|---|---|
| [Article](https://developers.google.com/search/docs/appearance/structured-data/article) | Headline, author identities and profiles, publication and meaningful modification dates with zones, image rights, corrections and sources. | Reopen an original and a corrected story. The update date reflects a real edit and publication history remains visible. |
| [Paywalled content](https://developers.google.com/search/docs/appearance/structured-data/paywalled-content) | Public teaser and intended restricted sections against `isAccessibleForFree` and the matching section selectors where applicable. | Verify each selector targets the intended content. Test the public boundary without bypassing access or exposing paid text. |
| [Images](https://developers.google.com/search/docs/appearance/google-images) | Compare the selected source at narrow and wide widths, response type, intrinsic size, surrounding text, fallback `img src` and [purpose-based alt text](https://www.w3.org/WAI/tutorials/images/decision-tree/). | A key visual loads without interaction at both sizes. Decorative images use empty alt text. A linked image conveys the destination or purpose. |
| [Video](https://developers.google.com/search/docs/appearance/video) | Distinguish a dedicated watch page from a supporting clip. Check player visibility, stable thumbnail, title, duration and the correct media or embed URL. | On fresh entry the main video and its thumbnail are discoverable. Check playability for the intended audience and compare markup with the selected clip. Keep page and video indexing separate. |

For visual regressions use Formsemble when available. A screenshot can show the wrong image or hidden control. Verify the underlying resource and selected record independently.
