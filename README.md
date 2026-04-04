# ringbuf

Ring buffer log collector with channels, levels, search, and auto-pruning.

## Usage

```bash
python3 ringbuf.py push "Server started" -c app -l info
python3 ringbuf.py tail -n 20 -c app
python3 ringbuf.py search "error"
python3 ringbuf.py stats
echo "line1\nline2" | python3 ringbuf.py pipe -c build
python3 ringbuf.py export -c app
python3 ringbuf.py clear --before 24   # clear >24h old
```

## Features

- Fixed-size ring buffer (auto-prunes at 10K entries)
- Channels and log levels
- Tail, search, and filter
- Pipe stdin for bulk ingestion
- JSON export
- Age-based cleanup
- SQLite persistence
- Zero dependencies
