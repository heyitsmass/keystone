# Caching lifecycle

## Contents
- Should this be cached at all?
- Design checklist
- Placement and tiers
- Invalidation strategies
- Stampede and thundering-herd protection
- Memoization in code
- Failure modes

## Should this be cached at all?

Cache when (a) the miss is measurably expensive, (b) the same key is requested repeatedly (hit rate will be meaningful), and (c) some staleness is acceptable or invalidation is reliable. Otherwise, first make the underlying operation cheaper (index, precompute, better query). A cache hides problems as well as solving them.

## Design checklist

For every cache, decide and write down:

1. **What and why**: the value, the miss cost (measured), expected hit rate.
2. **Where**: in-process, shared (Redis/Memcached/Valkey), HTTP/CDN, client, database (materialized view).
3. **Key**: include every input that affects the value (tenant, locale, version, permissions). Missing inputs cause wrong data for someone.
4. **Freshness**: TTL (with ±10-20% jitter), or event-driven invalidation, or immutable/content-addressed (no invalidation needed).
5. **Bounds**: max entries or bytes; eviction policy (LRU, LFU/W-TinyLFU, size-aware).
6. **Write strategy**: cache-aside (default), read-through, write-through, write-behind (only with durability analysis).
7. **Stampede protection**: single-flight, stale-while-revalidate, probabilistic early refresh.
8. **Negative caching**: cache "not found" briefly to protect the backend.
9. **Warming**: on deploy or at write time for known hot keys.
10. **Observability**: hit/miss rate, latency, evictions, memory, staleness age.
11. **Security**: never let a cache cross a permission boundary; per-user data keyed by user or kept out of shared caches.

## Placement and tiers

- **L1 in-process** (Caffeine, moka, `cachetools`, `MemoryCache`): fastest, per-instance, small; risk of inconsistency across instances; short TTLs.
- **L2 shared** (Redis/Valkey/Memcached): consistent across instances, network hop; serialize compactly.
- **HTTP/CDN**: `Cache-Control`, `ETag`/`If-None-Match`, `stale-while-revalidate`; immutable, fingerprinted asset URLs with long TTLs.
- **Precomputed/materialized**: when every read needs it, compute at write time instead of caching at read time.
- Tiering L1 + L2 with short L1 TTLs or pub/sub invalidation of L1 is a common sweet spot.

## Invalidation strategies

| Strategy | Use when | Watch out |
|---|---|---|
| TTL only | Staleness tolerable; simple | Pick TTL from how stale the data can acceptably be; add jitter |
| Delete on write (cache-aside) | Single writer path | Race: read-old → write → delete → set-old; use versioned keys or short TTL as backstop |
| Versioned / generational keys | Bulk invalidation (`v{n}:key`, bump n) | Old keys age out via TTL |
| Event-driven (CDC, pub/sub) | Many writers, need freshness | Delivery failures → keep TTL backstop |
| Content-addressed / immutable | Derived artifacts, assets | Requires hashing inputs; invalidation becomes unnecessary |

## Stampede and thundering-herd protection

- **Single-flight / request coalescing**: one loader per key; others wait for its result.
- **Stale-while-revalidate**: serve stale value while one background refresh runs.
- **Probabilistic early expiration** (XFetch): refresh slightly before expiry with probability rising near TTL.
- **Jittered TTLs** so keys loaded together don't expire together.
- **Locks with timeouts** in shared caches (and fallback to stale) for very expensive loads.

## Memoization in code

- Bound it: `functools.lru_cache(maxsize=N)`, not unbounded `@cache`, unless the domain is provably small.
- Don't decorate instance methods with `lru_cache` (it holds `self` alive); use `cachetools` with a key excluding `self`, or a per-instance cache.
- Only memoize pure functions of hashable inputs; include versions of external data in the key.
- Clear or scope caches per request/job when results depend on request context.

## Failure modes

- Cache becomes a load-bearing dependency: if it fails, the backend can't take the full load. Plan degradation (fallback rate limits, L1 still serving).
- Memory growth from unbounded caches → OOM.
- Wrong data across tenants/users from incomplete keys.
- Cold start after deploy causing backend spikes → warm or ramp.
- Serialization cost exceeding the saved work for small values.
