# travis-builtup

Built-up change in Travis County, Texas, from Sentinel-2 imagery, 2017 to the present.

For every 20 m pixel, the pipeline fits a segmented trend-plus-seasons model to NDBI, detects breaks (construction is usually a step, not a slope), and reports when change happened, how large it was, and its direction.

The design decisions, the alternatives I rejected, and the testing plan are in [DESIGN.md](DESIGN.md).

## Status

Step 1 of 6: project setup (locked environment, Docker, CI, output contract).

## Run the tests

The easiest way is a GitHub Codespace: it builds the environment from `.devcontainer/` automatically. Then:

```bash
uv sync
uv run pytest
```

## Note on tooling

Built with AI coding assistance. The design, the tests and the definition of correct are mine.
