# Structure and algorithm selection

Starting points, not laws. Check constant factors and locality after the asymptotic filter.

## Contents
- 1. Structures by operation profile
- 2. Cost cheat sheet
- 3. Probabilistic and succinct structures
- 4. Concurrent structures
- 5. Algorithm paradigms by problem shape
- 6. Locality and constant factors
- 7. Persistence and on-disk structures

## 1. Structures by operation profile

| Dominant operations | Choose | Notes |
|---|---|---|
| Append, iterate, index by position | Dynamic array (list/Vec/vector) | Best locality. Default only when this is truly the profile. |
| Push/pop both ends, FIFO queue | Deque / ring buffer | Bounded ring buffer for fixed-capacity streams and backpressure. |
| Lookup/insert/delete by key, no order | Hash map/set | Flat/open-addressing maps beat node-based for speed and memory. |
| Same, plus ordered iteration, range queries, floor/ceiling | B-tree map, balanced BST (red-black/AVL), skip list | B-trees win on cache behavior; skip lists are easy to make concurrent. |
| Read-mostly sorted data, rare updates | Sorted array + binary search | Often beats trees; rebuild on batch updates. |
| Repeated min/max extraction, scheduling, top-k, Dijkstra | Binary heap (priority queue) | d-ary heap for decrease-key-heavy loads; indexed heap when priorities change. |
| Top-k of a stream | Min-heap of size k | O(n log k). |
| Median / percentiles of a stream | Two heaps; t-digest or HDR histogram for approximate | |
| Prefix search, autocomplete, routing tables | Trie, radix/Patricia tree, FST | FST for large static dictionaries. |
| Interval overlap / stabbing queries | Interval tree; segment tree; sorted endpoints + sweep | Calendars, IP ranges, genomic ranges. |
| Range sum/min with point updates | Fenwick tree (BIT), segment tree | O(log n) both. |
| Dynamic connectivity / grouping / dedupe clusters | Union-find (disjoint set) with path compression + union by rank | Near-O(1) amortized. |
| Graph traversal | Adjacency list; CSR for large static graphs; matrix only when dense | |
| LRU / LFU cache | Hash map + doubly linked list; or a library (Caffeine, moka, cachetools) | Always bound the size. |
| Spatial queries (nearest, within radius) | k-d tree, R-tree, quadtree, geohash/S2/H3 grids | R-tree for rectangles and on-disk. |
| High-dimensional nearest neighbor | HNSW, IVF (FAISS, hnswlib) | Approximate; tune recall. |
| Text search | Inverted index (Tantivy/Lucene/SQLite FTS) | Don't scan. |
| Undo/versioning, shared immutable state | Persistent (immutable) structures, HAMT, ropes for text | Structural sharing. |
| Large editable text | Rope or piece table; gap buffer for single cursor | |
| Bit-level membership over a dense integer domain | Bitset / Roaring bitmap | Roaring for sparse/compressed sets. |

## 2. Cost cheat sheet (typical, average case)

| Structure | Access | Search | Insert | Delete | Ordered iter | Notes |
|---|---|---|---|---|---|---|
| Array | O(1) | O(n) / O(log n) sorted | O(n) (amort. O(1) at end) | O(n) | yes if sorted | best locality |
| Hash map | — | O(1) | O(1) | O(1) | no | worst case O(n); hash flooding → use keyed hashes |
| B-tree / BST | — | O(log n) | O(log n) | O(log n) | yes | |
| Heap | O(1) peek | O(n) | O(log n) | O(log n) pop | no | |
| Deque | O(1) ends | O(n) | O(1) ends | O(1) ends | insertion order | |
| Trie | — | O(key len) | O(key len) | O(key len) | lexicographic | memory heavy unless compressed |
| Union-find | — | ~O(1) find | ~O(1) union | — | — | |
| Skip list | — | O(log n) | O(log n) | O(log n) | yes | probabilistic |

## 3. Probabilistic and succinct structures

Use when "approximately right, at a tiny fraction of the memory" is acceptable:
- **Bloom / cuckoo / xor filters**: set membership with false positives only. Pre-check before expensive lookups.
- **HyperLogLog**: distinct counts. **Count-min sketch**: frequency estimates and heavy hitters.
- **t-digest / HDR histogram / KLL**: quantiles over streams.
- **MinHash / SimHash / LSH**: near-duplicate detection at scale.
- **Reservoir sampling**: uniform samples from unbounded streams.

## 4. Concurrent structures

- Prefer **message passing / single-owner** designs over shared mutable structures.
- Shared maps: sharded/striped locks, `ConcurrentHashMap`, `DashMap`; read-mostly → RCU or copy-on-write snapshots (`arc-swap`, immutable maps swapped atomically).
- Queues: bounded MPMC/MPSC channels (crossbeam, `asyncio.Queue(maxsize)`, `Channel<T>` bounded) for backpressure; LMAX Disruptor-style ring buffers for extreme throughput.
- Ordered concurrent: `ConcurrentSkipListMap`.
- Counters under contention: striped counters (`LongAdder`), per-thread accumulation then merge.
- Watch for **false sharing**: pad hot per-thread data to cache-line size.

## 5. Algorithm paradigms by problem shape

| Problem shape | Paradigm |
|---|---|
| Overlapping subproblems, optimal substructure (edit distance, knapsack, scheduling with weights) | Dynamic programming (top-down memo or bottom-up table; roll arrays to save memory) |
| Locally optimal choice provably global (interval scheduling, Huffman, MST) | Greedy, with an exchange argument |
| Events over a line/time (overlaps, skyline, merging ranges) | Sort + sweep line |
| Contiguous subarray/substring constraints | Sliding window / two pointers |
| "Smallest X such that predicate holds", monotone predicate | Binary search on the answer |
| Shortest paths | BFS (unweighted), Dijkstra (non-negative), Bellman-Ford (negative), A* (heuristic), Floyd-Warshall (all-pairs, small n) |
| Dependencies / build order | Topological sort (Kahn) with cycle detection |
| Matching / assignment / flows | Hopcroft-Karp, Hungarian, max-flow/min-cut |
| String search | KMP / Boyer-Moore / Aho-Corasick (many patterns), suffix array/automaton |
| Diffing sequences | Myers / patience / histogram diff |
| Constraint satisfaction, scheduling with rules | Use a solver (OR-Tools, Z3, a MILP solver) before hand-writing search |
| Huge data, aggregate queries | Partition + map/reduce; columnar engine (DuckDB, Polars) |
| Repeated recomputation on small changes | Incremental computation (dirty flags, dependency graphs, Salsa-style queries) |
| Many small I/O operations | Batching, pipelining, coalescing |

## 6. Locality and constant factors

- Contiguous memory beats pointer chasing; linked lists are rarely right except as intrusive LRU links.
- Struct-of-arrays for scans over one field; array-of-structs for whole-record access.
- Small-n: linear scan of a tiny array can beat a hash map below roughly 16-64 elements.
- Allocation churn often dominates: reuse buffers, arenas, object pools, `reserve()`.
- Branch-heavy inner loops: consider sorting or partitioning data first so branches become predictable.

## 7. Persistence and on-disk structures

- Need ordered, range-scannable, durable storage: B+tree (SQLite, LMDB) for read-heavy; LSM tree (RocksDB) for write-heavy.
- Append-only log + index for event data; compaction for space.
- Don't invent a file format: SQLite, Parquet/Arrow, or a well-defined log format first.
