# USD/month ex-tax, PROJECTION. request-hit=0.9 byte-hit=0.9 (CDN stacks only); stored object 20 KB; client GET 1024 KB; EUR/USD=1.1; unit audit OK
# '[Nb]' = documented per-bucket default exceeded: N buckets needed (capacity not demonstrated); '[>acct]' = exceeds documented account bandwidth; n/a = not priced or policy-limited

## cold-class storage $/TB-month and one-off restore $/TB (stored object 20 KB)

| class | $/TB-mo | restore $/TB |
|---|---:|---:|
| Cloudflare R2 Infrequent Access | 10.0 | 55.0 |
| OVHcloud One Zone Infrequent Access | 4.1 | 4.1 |
| Amazon S3 Glacier Instant Retrieval | 23.8 | 47.9 |
| Amazon S3 Glacier Deep Archive (archive only) | 2.8 | UNVERIFIED |
| Hetzner Storage Box BX41 (20 TB, backup only) | 2.2 | 0.0 |
