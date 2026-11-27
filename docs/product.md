# Kestrel: product

> Snapshot of Linear, 2026-11-27. Linear is the source of truth.
> Source: [Kestrel project](https://linear.app/sagarinhell/project/kestrel-8f346df3b8f7), SAG-5, SAG-16.

## Goal

A face-search API for Indian wedding and event photo platforms: a guest uploads a selfie and gets every photo they appear in.
Rekognition-style endpoints at flat, capacity-tier pricing instead of per-request pricing.

**Direction changed on 2026-11-27.** The original plan (general image recognition for ShutterCloud's 40 TB library) is parked.
Faces only, scoped per event.

## Why it can work

- Rekognition (Mumbai) costs about ₹880 per 5,000-photo wedding (index, search and 12 months of face storage).
- Self-hosted on free models costs about ₹55–260 per wedding at 100–1,000 weddings a month.
- Break-even is roughly 20–30 weddings a month across all customers.
- Target price is about ₹100–150 per wedding equivalent.
- Platforms like Kwikpic sell the whole product at about ₹290–375 per wedding, so face search must stay cheap. Samaro event plans are ₹1,798–8,998.
- Per-event search keeps the gallery small (~20k faces). This makes free models closer to paid accuracy and removes the need for a vector database.

Details: [cost-model.md](cost-model.md).

## Edge over Rekognition

Per-event identity clustering, outfit matching within a function, per-event thresholds, multiple selfies, guest feedback.
Later, fine-tune on consented wedding data.

## Privacy

- India DPDP Act. Kestrel is the processor, the platform is the fiduciary.
- Never store selfies or face crops.
- Deletes must remove vectors immediately.
- Never commit photos, selfies, crops or embeddings. Datasets and weights live in R2, with manifests in git.

Still to be settled (SAG-16, needs a lawyer for the final view):

- DPDP position and draft DPA terms.
- Guest consent that platforms must collect before calling the API.
- Retention and deletion rules: delete by image, by event and by person.
- Abuse controls: who can search, audit logging, rate limits.
- Whether open face models trained on research-only datasets can be shipped.

## Open questions

- Which platforms use Rekognition today, and what do they spend? Talk to 3–5 (SAG-5).
- Consented wedding photos for the benchmark: 3–5 weddings, 50–100 labeled guests each (SAG-15).
- No public source names any platform's face engine (research of 2026-11-27).

## Requirements to collect (SAG-5)

Interview 3–5 platforms (for example Samaro, Kamero, Memzo, Photomall). For each:

- Face engine used today and monthly spend.
- Photos per event, guests, searches per event, weddings per month, seasonal peaks.
- How soon after upload photos must be searchable.
- Renditions available (originals, ~1600 px previews) and where photos are stored.
- Acceptable share of wrong or missed photos.
- How guest consent is collected, how long albums are kept, deletion needs.
- Willingness to pay about ₹100–150 per wedding equivalent for a flat capacity tier.

Output: a one-page requirements note. Choosing models or infrastructure is out of scope.
