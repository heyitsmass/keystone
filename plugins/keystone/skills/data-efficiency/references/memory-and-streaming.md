# Memory and streaming

## Contents
- Memory budgets
- Streaming building blocks per ecosystem
- Zero-copy and views
- Buffer and object reuse
- Interning and deduplication
- Memory mapping
- Measuring memory

## Memory budgets

State the budget: "peak memory must stay under 512 MB for any input size". Then design so peak memory is O(chunk size), not O(input size). If a step truly needs the whole dataset (global sort, join), use external algorithms (external merge sort, spill-to-disk joins) or an engine that does (DuckDB, Polars streaming, Spark).

## Streaming building blocks per ecosystem

- **Python**: iterate file objects (`for line in f`), `f.read(CHUNK)` loops, generators/`yield`, `itertools`, `csv.reader` over the file object, `ijson` for streaming JSON, `pyarrow.dataset`/Polars `scan_*` lazy frames, `requests`/`httpx` `stream=True` + `iter_bytes`, SQLAlchemy `yield_per`/`stream_results`, `shutil.copyfileobj`.
- **Node**: `stream.pipeline` with `createReadStream`/`Transform`/`createWriteStream`, `readline` for lines, `for await` over streams, web streams (`ReadableStream`) in fetch.
- **Go**: `io.Reader`/`io.Writer` composition, `bufio.Scanner` (raise buffer for long lines), `io.Copy`, `json.Decoder` token streaming.
- **Rust**: `BufReader`/`BufWriter`, `Read`/`Write` traits, `tokio::io` + `futures::Stream`, `serde_json::StreamDeserializer`.
- **.NET**: `Stream`, `System.IO.Pipelines`, `IAsyncEnumerable<T>`, `Utf8JsonReader`/`JsonSerializer.DeserializeAsyncEnumerable`, `File.ReadLines` (lazy) instead of `ReadAllLines`.
- **JVM**: `InputStream`/`BufferedReader.lines()`, `Files.lines`, Jackson streaming parser, reactive streams.
- **Databases**: server-side cursors, keyset pagination (not OFFSET), `COPY ... TO STDOUT` / `COPY FROM STDIN` for bulk.
- **HTTP APIs**: chunked transfer, NDJSON or streaming gRPC for large result sets, resumable uploads for big files, presigned URLs so data bypasses your servers.

## Zero-copy and views

- Python `memoryview`, NumPy views, `bytes` slicing creates copies but `memoryview` doesn't.
- Rust `&[u8]`, `Bytes` (refcounted, cheap clone), `Cow`.
- .NET `Span<T>`/`Memory<T>`/`ReadOnlySequence<T>`.
- Go slices share backing arrays (beware retaining huge arrays via small slices).
- C++ `std::span`, `std::string_view`.
- OS-level: `sendfile`/`splice`, memory-mapped I/O; FlatBuffers/Cap'n Proto/Arrow read in place without deserialization.

## Buffer and object reuse

- Pools: `ArrayPool<T>`/`ObjectPool`, `sync.Pool`, Netty `ByteBuf` pools, preallocated `bytearray`.
- Preallocate collections with the known size (`reserve`, `with_capacity`, `make([]T, 0, n)`).
- Arena/bump allocation for many short-lived objects with a shared lifetime (per request, per parse).
- Reuse expensive clients (HTTP sessions, DB pools, compiled regexes, serializers) instead of recreating per call.

## Interning and deduplication

- Intern repeated strings (`sys.intern`, `string.Intern`, symbol tables) and categorical columns (Arrow dictionary encoding, pandas `category`).
- Deduplicate blobs by content hash (content-addressed storage); dedupe derived work by hashing inputs.
- Flyweight pattern for many objects sharing state.

## Memory mapping

`mmap` large read-mostly files to let the OS page them in on demand and share them across processes; ideal for indexes, model weights, lookup tables. Mind portability and file growth.

## Measuring memory

Python `tracemalloc`, `memray`, `scalene`; .NET `dotnet-counters`/`dotnet-gcdump`; Go `pprof` heap; Rust `dhat`/`heaptrack`; JVM JFR/heap dumps; Node `--heapsnapshot-near-heap-limit`, DevTools. Check peak RSS with inputs at 1× and 10×; streaming code should show nearly flat peaks.
