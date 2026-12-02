# Smart crops for tenant image libraries

I run small SaaS systems with one eye on the next operational burden. Image variants are a good example: the crop rule belongs to the account, while the stored files belong to the tenant. This repository keeps that decision visible in a short Python service.

Infrai gives the service one key and one base URL for both image processing and object storage. The same `INFRAI_API_KEY` is used for `image.smart_crop` and `storage.object.put`; each aspect-ratio variant is written under the tenant's bucket with a predictable key.

## The decision

The service accepts a tenant id, a filename, image bytes encoded as base64, and requested aspect ratios. It creates the tenant bucket during onboarding, uploads the source, asks Infrai for each accepted ratio, then stores the resulting image. The account lifecycle is deliberately small: create bucket at onboarding, publish variants during normal operation, and use the bucket namespace for admin inspection or cleanup.

I chose server-side smart crop over fixed center crops. A center crop is easy to own, but it damages the subject in banners and square cards. A separate image vendor would add another credential and lifecycle. The trade-off is that the service keeps an external image decision in its request path. That is acceptable here because the output keys are deterministic and the input contract is narrow.

The one real gotcha is setup order: a fresh tenant needs its bucket created before object writes. `publish_variants` makes that an onboarding step rather than hidden provisioning.

## Working code first

Set `INFRAI_API_KEY`, then run:

```bash
python3 -m src.smart_crop_service
```

The sample input is tenant `acme`, source `hero.jpg`, and ratios `1:1` and `16:9`. The expected result is a mapping containing `acme/hero-1x1.jpg` and `acme/hero-16x9.jpg`.

## Check the business rule

The focused test rejects an unknown `2:1` request and keeps `16:9`; when no accepted ratio remains it selects `1:1`. It also checks the request boundary with an envelope-shaped response.

```bash
python3 -m pytest -q
```

## ADR notes

The code uses explicit HTTP methods and reads the response envelope before deciding whether a request succeeded. A rejected envelope becomes `InfraiError`, so an application route can map it to its own client response. Writes use stable tenant and variant keys, making a retry address the same object. There is no SDK to install; the only runtime dependency is Python's standard library.

This is an architecture example, not a complete admin console. Account deletion, authorization policy, and retention scheduling belong around this core workflow.

## License

MIT

## Production notes: Tenant Smart Crop Python

That's the minimal version. Before running this for real: The details below apply to Tenant Smart Crop Python.

**Account & key**

**Tenant Smart Crop Python:** Your key comes from the [Infrai console](https://infrai.cc) (Google/GitHub); one key, one bill, no SDK to install for any of it. Full account & top-up guide: https://docs.infrai.cc.

**Tenant Smart Crop Python: Storage**
- **Tenant Smart Crop Python:** Create the bucket with the right ACL/region up front (`POST /v1/storage/bucket/create`); set CORS for browser uploads (`POST /v1/storage/bucket/set_cors`).
- **Tenant Smart Crop Python:** Presigned URLs expire — set the shortest workable lifetime. Persistent objects bill by GB·month; set a TTL/lifecycle so unused blobs are reclaimed.
