---
name: algorithmic-design
description: "Choose data structures and algorithms from the workload's operation profile instead of defaulting to lists, dicts and loops. Use whenever you implement a core data path, index, cache, scheduler, queue, matcher, graph, search, ranking, dedupe, diff, interval/range query, top-k, streaming aggregate or anything with a hot loop; whenever input size could grow beyond thousands; when code does lookups, inserts, deletes or ordering repeatedly; and when a design says \"store them in a list\" or \"loop over everything\". Use it even when the user doesn't mention performance, because the wrong structure is a design bug that surfaces later."
---

# Algorithmic design

The default model behavior is "a list, a dict, and a for-loop", chosen before anyone asked what operations the data must support. Good engineers work backwards: **operations and their frequencies first, structure second, code last.** The difference is often O(n²) versus O(n log n), or a rewrite versus a one-line change.

The selection tables (structures by operation profile, algorithm paradigms by problem shape, concurrent structures) are in `references/structure-selection.md`. Read them whenever this skill triggers on a non-trivial data path.

## Procedure

1. **Write the operation profile.** For each collection on the hot path, list the operations and their relative frequency and expected sizes:

   | Operation | Frequency | Size / notes |
   |---|---|---|
   | insert | 10k/s | n up to 50M |
   | lookup by key | 100k/s | |
   | min / top-k | 1k/s | k=100 |
   | range query by time | rare | |
   | iterate in order | nightly | |
   | delete | ... | |

   Also note: ordering requirements, duplicates, mutability, concurrency (readers/writers), persistence, memory budget, and whether exact answers are required.

2. **Name the shape.** Most profiles map to a known structure: priority queue (heap), ordered map (B-tree / balanced BST / skip list), FIFO with both ends (deque / ring buffer), membership at scale (hash set, Bloom/cuckoo filter), prefix queries (trie / radix tree / FST), intervals (interval tree / segment tree), connectivity (union-find), graphs (adjacency list vs. matrix vs. CSR), LRU (hash map + linked list), streaming counts (count-min sketch / HyperLogLog), nearest neighbor (k-d tree, HNSW).

3. **Name the algorithm paradigm** if there's computation beyond storage: sorting + sweep line, two pointers, sliding window, binary search on the answer, divide and conquer, dynamic programming, greedy with an exchange-argument proof, graph search (BFS/Dijkstra/A*/topological sort), incremental computation, memoization, batching.

4. **Compare 2-3 candidates** on the profile: asymptotic cost per operation, constant factors, memory, cache locality, implementation risk, and library availability. Big-O is the first filter; constant factors and locality decide among survivors (a sorted array with binary search often beats a tree for read-heavy data; a flat hash map beats a node-based one).

5. **Prefer the standard library or a proven crate/package** (`heapq`, `bisect`, `collections.deque`, `sortedcontainers`, `std::collections::BTreeMap`, `PriorityQueue<T>`, `std::priority_queue`, Java `ConcurrentSkipListMap`, etc.). Hand-implement a structure only when none fits, and check it against a naive reference implementation (a quick randomized comparison script is enough until the code settles).

6. **State it in the code or design**: a one-line comment or design note: "Heap keyed by deadline: O(log n) push/pop, O(1) peek; n ≤ 1e6."

7. **Verify at scale.** If the path is hot, measure with `/keystone:measure` at realistic and 10× sizes.

## Tells that the structure is wrong

- `x in some_list` or `.index()` inside a loop (O(n²)): use a set/map.
- `list.pop(0)` / `insert(0, ...)` / `array.shift()` in a loop: use a deque.
- Sorting the whole collection to get the min, max or top-k: use a heap or `nlargest`.
- Re-sorting after every insert: use an ordered structure or `bisect.insort`.
- Repeated linear scans for ranges: sort once and binary search, or use an interval tree.
- Nested loops joining two collections: hash join or sort-merge.
- Recomputing an aggregate from scratch on every change: maintain it incrementally.
- Unbounded caches as plain dicts: LRU/LFU with a size bound.

## Output

For a design: the operation profile table, the chosen structure/algorithm per hot collection with costs, and the rejected alternatives in one line each. For code: the structure in the code, the one-line cost comment, and a quick check against a naive version for anything hand-implemented.
