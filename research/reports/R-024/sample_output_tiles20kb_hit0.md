# USD/month ex-tax, PROJECTION. request-hit=0.0 byte-hit=0.0 (CDN stacks only); stored object 20 KB; client GET 20 KB; EUR/USD=1.1; unit audit OK
# '[Nb]' = documented per-bucket default exceeded: N buckets needed (capacity not demonstrated); '[>acct]' = exceeds documented account bandwidth; n/a = not priced or policy-limited

## downloads = 1.0x stored per month

| stack | 25 TB | 100 TB | 1000 TB |
|---|---:|---:|---:|
| R2 + CF cache | 994 | 3,975 | 39,750 |
| R2 no cache | 994 | 3,975 | 39,750 |
| B2 direct | 174 | 695 | 6,950 |
| B2 + Bunny std | 424 | 1,695 | 16,950 |
| B2 + Bunny volume | 299 | 1,195 | 11,450 |
| OVH MZ no cache | 366 [2b] | 1,392 [7b] | 12,439 [65b] |
| OVH OneZone no cache | 189 [2b] | 755 [7b] | 7,553 [65b] |
| OVH OneZone + backup box | 245 [2b] | 979 [7b] | 9,786 [65b] |
| Scaleway MZ | 716 | 2,866 | 28,665 |
| Hetzner OS | 596 [2b] | 2,386 [8b] | 23,873 [78b] |
| Wasabi | 200 | 799 | 7,990 |
| Storj | 612 | 2,450 | 24,500 |
| IDrive e2 | 150 | 600 | 6,000 |
| Tigris | 1,312 | 5,250 | 52,500 |
| S3 direct | 3,245 | 12,182 | 98,073 |
| S3 + Bunny std | 3,495 | 13,182 | 108,073 |
| Bunny storage(1r)+Bunny std | 500 | 2,000 | 20,000 |
| Bunny storage(3r)+Bunny volume | 750 | 3,000 | 29,500 |
| Hetzner SX135 x2 self | 2,501 | 3,002 | 11,515 |
| Hetzner SX295 x2 self | 3,461 | 4,441 | 21,106 |
| Hybrid: OVH OneZone canonical + R2 public + Hetzner box backup | 858 | 3,431 | 34,311 |
| S3 + CloudFront flat plan | 3,473 | 14,850 | n/a |
| S3 + CloudFront pay-as-you-go | 4,290 | 16,416 | 134,731 |
| R2 + CF + Worker gateway | 1,371 | 5,477 | 54,752 |
| Akamai OS direct (rates UNVERIFIED) | 620 | 2,495 | 24,995 |
| Hetzner SX135 x2 + Bunny volume | 2,626 | 3,502 | 16,015 |
| Hetzner SX135 x2 + Bunny std | 2,751 | 4,002 | 21,515 |
| Hetzner SX295 x2 + Bunny volume | 3,586 | 4,941 | 25,606 |

## downloads = 10.0x stored per month

| stack | 25 TB | 100 TB | 1000 TB |
|---|---:|---:|---:|
| R2 + CF cache | 5,044 | 20,175 | 201,750 |
| R2 no cache | 5,044 | 20,175 | 201,750 |
| B2 direct | 1,924 | 7,695 | 76,950 |
| B2 + Bunny std | 2,674 | 10,695 | 106,950 |
| B2 + Bunny volume | 1,424 | 5,195 | n/a |
| OVH MZ no cache | 366 [17b] | 1,392 [65b] | 12,439 [644b] |
| OVH OneZone no cache | 189 [17b] | 755 [65b] | 7,553 [644b] |
| OVH OneZone + backup box | 245 [17b] | 979 [65b] | 9,786 [644b] |
| Scaleway MZ | 3,191 | 12,766 | 127,665 |
| Hetzner OS | 843 [20b] | 3,376 [78b] | 33,773 [>cap] |
| Wasabi | n/a | n/a | n/a |
| Storj | 2,188 | 8,750 | 87,500 |
| IDrive e2 | 1,900 | 7,600 | 76,000 |
| Tigris | 6,938 | 27,750 | 277,500 |
| S3 direct | 21,251 | 73,302 | 697,168 |
| S3 + Bunny std | 23,751 | 83,302 | 797,168 |
| Bunny storage(1r)+Bunny std | 2,750 | 11,000 | 110,000 |
| Bunny storage(3r)+Bunny volume | 1,875 | 7,000 | n/a |
| Hetzner SX135 x2 self | 4,504 | 11,515 | 95,139 |
| Hetzner SX295 x2 self | 7,382 | 21,106 | 184,819 |
| Hybrid: OVH OneZone canonical + R2 public + Hetzner box backup | 4,908 | 19,631 | 196,311 |
| S3 + CloudFront flat plan | n/a | n/a | n/a |
| S3 + CloudFront pay-as-you-go | 31,586 | 109,960 | 954,513 |
| R2 + CF + Worker gateway | 8,796 | 35,177 | 351,752 |
| Akamai OS direct (rates UNVERIFIED) | 1,745 | 6,995 | 69,995 |
| Hetzner SX135 x2 + Bunny volume | 5,754 | 16,015 | n/a |
| Hetzner SX135 x2 + Bunny std | 7,004 | 21,515 | 195,139 |
| Hetzner SX295 x2 + Bunny volume | 8,632 | 25,606 | n/a |
