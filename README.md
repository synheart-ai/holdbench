# HoldBench at `v4-frozen`

This commit is the state of the scenarios, harness and analysis code hashed by
`research/PREREG_TEST_v4.md`. Check it from this directory:

```bash
grep '^| `' research/PREREG_TEST_v4.md | awk -F'`' '{print $4"  "$2}' | shasum -a 256 -c -
```

For the benchmark itself, see the README on `main`.
