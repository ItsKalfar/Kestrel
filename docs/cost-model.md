# Cost model v1

> Snapshot of Linear, 2026-11-27. Source: SAG-6 (description and comment).
> Prices were read that day from the AWS Price List API (ap-south-1) and the Cloudflare R2 and Supabase pricing pages.

## Assumptions (guesses to check)

- 5,000 photos per wedding
- 4 faces per photo
- 600 selfie searches per wedding
- Faces kept 12 months
- 0.1 CPU-seconds per photo
- ₹89 per $

## Rekognition baseline (Mumbai)

- IndexFaces and SearchFacesByImage, per image per month: $0.00125 up to 1M, $0.001 to 5M, $0.00075 to 35M, $0.0005 after.
- Face storage: $0.000012 per face per month.
- About **$10 (₹880) per wedding**.

## Self-hosted (R2 + Supabase variant)

Graviton API and worker on ECS, Supabase Postgres, R2 for per-event vectors, no vector DB.

| Weddings per month | Kestrel per month | Kestrel per wedding | Rekognition per month |
| -- | -- | -- | -- |
| 10 | $159 | ₹1,416 | $99 |
| 100 | $296 | ₹263 | $988 |
| 1,000 | $622 | ₹55 | $8,580 |

Break-even is roughly 20–30 weddings a month across all customers.

Not included: people, GST, savings plans (about 30% off compute).
No automatic database failover; a Supabase read replica adds $15–210 a month.

## Unit prices (USD)

| Item | Price |
| -- | -- |
| c7g.large | $0.0491/h |
| c7g.xlarge | $0.0982/h |
| ALB | $0.0239/h + $0.008/LCU-h |
| S3 | $0.025/GB-month |
| Egress | $0.1093/GB |
| R2 | $0.015/GB-month, free egress |
| Supabase Pro | $25 + compute (Small $15, Medium $60, XL $210) |

## Still open

- Check the assumptions against the SAG-5 interviews and SAG-8 throughput numbers.
- SAG-6 marks the self-hosted bill as itemized, but its comment gives only monthly totals and unit prices, not a per-item bill.

Final infrastructure sizing is out of scope.
