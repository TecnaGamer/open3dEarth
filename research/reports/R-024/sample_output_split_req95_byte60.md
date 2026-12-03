# USD/month ex-tax, PROJECTION. request-hit=0.95 byte-hit=0.6 (CDN stacks only); stored object 4096 KB; client GET 1024 KB; EUR/USD=1.1; unit audit OK
# '[Nb]' = documented per-bucket default exceeded: N buckets needed (capacity not demonstrated); '[>acct]' = exceeds documented account bandwidth; n/a = not priced or policy-limited

## downloads = 1.0x stored per month

| stack | 25 TB | 100 TB | 1000 TB |
|---|---:|---:|---:|
| R2 + CF cache | 376 | 1,505 | 15,051 |
| R2 no cache | 385 | 1,538 | 15,385 |
| B2 direct | 174 | 695 | 6,950 |
| B2 + Bunny std | 424 | 1,695 | 16,950 |
| B2 + Bunny volume | 299 | 1,195 | 11,450 |
| OVH MZ no cache | 366 | 1,392 | 12,439 [2b] |
| OVH OneZone no cache | 189 | 755 | 7,553 [2b] |
| OVH OneZone + backup box | 245 | 979 | 9,786 [2b] |
| Scaleway MZ | 716 | 2,866 | 28,665 |
| Hetzner OS | 204 | 821 | 8,216 [2b] |
| Wasabi | 200 | 799 | 7,990 |
| Storj | 350 | 1,400 | 14,000 |
| IDrive e2 | 150 | 600 | 6,000 |
| Tigris | 513 | 2,052 | 20,525 |
| S3 direct | 2,568 | 9,474 | 71,001 |
| S3 + Bunny std | 1,616 | 6,315 | 52,690 |
| Bunny storage(1r)+Bunny std | 500 | 2,000 | 20,000 |
| Bunny storage(3r)+Bunny volume | 750 | 3,000 | 29,500 |
| Hetzner SX135 x2 self | 2,501 | 3,002 | 11,515 |
| Hetzner SX295 x2 self | 3,461 | 4,441 | 21,106 |
| Hybrid: OVH OneZone canonical + R2 public + Hetzner box backup | 358 | 1,431 | 14,314 |
| S3 + CloudFront flat plan | 737 | 4,356 | n/a |
| S3 + CloudFront pay-as-you-go | 2,378 | 8,769 | 58,264 |
| R2 + CF + Worker gateway | 386 | 1,536 | 15,346 |
| Akamai OS direct (rates UNVERIFIED) | 620 | 2,495 | 24,995 |
| Hetzner SX135 x2 + Bunny volume | 2,626 | 3,001 | 14,012 |
| Hetzner SX135 x2 + Bunny std | 2,751 | 3,501 | 19,512 |
| Hetzner SX295 x2 + Bunny volume | 3,586 | 3,961 | 14,823 |

## downloads = 10.0x stored per month

| stack | 25 TB | 100 TB | 1000 TB |
|---|---:|---:|---:|
| R2 + CF cache | 380 | 1,521 | 15,209 |
| R2 no cache | 464 | 1,855 | 18,549 |
| B2 direct | 1,924 | 7,695 | 76,950 |
| B2 + Bunny std | 2,674 | 10,695 | 106,950 |
| B2 + Bunny volume | 1,424 | 5,195 | n/a |
| OVH MZ no cache | 366 | 1,392 [2b] | 12,439 [13b] |
| OVH OneZone no cache | 189 | 755 [2b] | 7,553 [13b] |
| OVH OneZone + backup box | 245 | 979 [2b] | 9,786 [13b] |
| Scaleway MZ | 3,191 | 12,766 | 127,665 |
| Hetzner OS | 452 | 1,811 [2b] | 18,116 [16b] |
| Wasabi | n/a | n/a | n/a |
| Storj | 1,925 | 7,700 | 77,000 |
| IDrive e2 | 1,900 | 7,600 | 76,000 |
| Tigris | 623 | 2,492 | 24,919 |
| S3 direct | 16,162 | 52,947 | 493,611 |
| S3 + Bunny std | 10,373 | 34,636 | 310,504 |
| Bunny storage(1r)+Bunny std | 2,750 | 11,000 | 110,000 |
| Bunny storage(3r)+Bunny volume | 1,875 | 7,000 | n/a |
| Hetzner SX135 x2 self | 4,504 | 11,515 | 95,139 |
| Hetzner SX295 x2 self | 7,382 | 21,106 | 184,819 |
| Hybrid: OVH OneZone canonical + R2 public + Hetzner box backup | 362 | 1,447 | 14,472 |
| S3 + CloudFront flat plan | 6,541 | n/a | n/a |
| S3 + CloudFront pay-as-you-go | 14,149 | 40,210 | 257,011 |
| R2 + CF + Worker gateway | 455 | 1,816 | 18,140 |
| Akamai OS direct (rates UNVERIFIED) | 1,745 | 6,995 | 69,995 |
| Hetzner SX135 x2 + Bunny volume | 4,252 | 10,507 | n/a |
| Hetzner SX135 x2 + Bunny std | 5,502 | 16,007 | 139,557 |
| Hetzner SX295 x2 + Bunny volume | 5,691 | 14,823 | n/a |
