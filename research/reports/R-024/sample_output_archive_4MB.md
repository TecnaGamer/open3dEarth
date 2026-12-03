# USD/month ex-tax, PROJECTION. request-hit=0.9 byte-hit=0.9 (CDN stacks only); stored object 4096 KB; client GET 1024 KB; EUR/USD=1.1; unit audit OK
# '[Nb]' = documented per-bucket default exceeded: N buckets needed (capacity not demonstrated); '[>acct]' = exceeds documented account bandwidth; n/a = not priced or policy-limited

## cold-class storage $/TB-month and one-off restore $/TB (stored object 4096 KB)

| class | $/TB-mo | restore $/TB |
|---|---:|---:|
| Cloudflare R2 Infrequent Access | 10.0 | 10.2 |
| OVHcloud One Zone Infrequent Access | 4.1 | 4.1 |
| Amazon S3 Glacier Instant Retrieval | 3.7 | 28.0 |
| Amazon S3 Glacier Deep Archive (archive only) | 0.9 | UNVERIFIED |
| Hetzner Storage Box BX41 (20 TB, backup only) | 2.2 | 0.0 |
