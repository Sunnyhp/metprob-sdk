# `metprob-sdk` — Official Python & Rust Clients for the MetProb Weather Probability API

[![CI](https://github.com/Sunnyhp/metprob-sdk/actions/workflows/ci.yml/badge.svg)](https://github.com/Sunnyhp/metprob-sdk/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![OpenAPI 3.1](https://img.shields.io/badge/OpenAPI-3.1-38bdf8.svg)](openapi.yaml)
[![API Docs](https://img.shields.io/badge/Docs-metprob.com%2Fdocs-6366f1.svg)](https://metprob.com/docs)

Official client libraries, local Skew-*t* density utilities, and OpenAPI 3.1 specification for **[MetProb](https://metprob.com)** — the low-latency REST and WebSocket API delivering calibrated probabilistic weather and atmospheric risk distributions across 45+ global ICAO and WMO stations.

---

## Why Probabilistic Distributions Instead of Point Forecasts?

Deterministic weather APIs return a single point estimate (e.g., `"Tokyo Haneda high: 11.1°C"`), discarding ensemble spread, skewness, and intraday observation updates.

MetProb continuously ingests multi-model numerical weather prediction ensembles (**ECMWF IFS/ENS**, **NOAA GFS**, **NCEP NBS**, **DWD MOSMIX_S**), geostationary infrared radiance (**Himawari-9**), and sub-hourly **ICAO airport METAR/SPECI** bulletins across dual AWS regions (`eu-west-1` & `ap-northeast-1`), exposing:

- **Parametric Skew-*t* moments** (`mu`, `sigma`, `gamma`, `nu`) for continuous tail-risk integration;
- **Discrete `1°C` / `1°F` strike-bucket probability ladders** guaranteed to sum to `1.0`;
- **Sub-500ms WebSocket posterior updates** as intraday METAR observations arrive;
- **Cryptographic point-in-time provenance** (`available_ms` + `provenance_sha256`) for zero-lookahead historical backtesting.

---

## Repository Layout

| Path | Description |
| :--- | :--- |
| [`openapi.yaml`](openapi.yaml) | OpenAPI 3.1 specification for MetProb REST endpoints (`/v1/distributions/daily-max`, `/v1/stations`) |
| [`python/`](python/) | Zero-dependency / `websockets`-ready Python 3.10+ SDK (`metprob` `v0.1.4`), HDD/CDD degree-day integrators, CLI (`python -m metprob.cli`), and WebSocket stream decoder |
| [`rust/`](rust/) | Strongly-typed async Rust SDK (`metprob-sdk` `v0.1.4`) with pure-Rust Skew-*t* PDF/CDF/HDD/CDD quadrature and `StreamEvent` provenance guards |

---

## Quickstart — Python

```python
from metprob import MetProbClient

client = MetProbClient(api_key="mp_sandbox_demo")

dist = client.get_daily_max(station="RJTT", lead_days=1)
print(f"Station: {dist.station} ({dist.target_local_date})")
print(f"Skew-t:  mu={dist.distribution.mu:.2f}C, sigma={dist.distribution.sigma:.2f}C, "
      f"gamma={dist.distribution.gamma:.2f}, nu={dist.distribution.nu:.1f}")

# Evaluate continuous exceedance probability P(Tmax >= 13.0°C) locally from Skew-t parameters
tail_prob = dist.distribution.exceedance_prob(13.0)
print(f"P(Tmax >= 13.0°C) = {tail_prob:.2%}")

for b in dist.buckets:
    print(f"  {b.label:>8s}: {b.probability:.2%}")
```

---

## Quickstart — Rust

```rust
use metprob_sdk::MetProbClient;

#[tokio::main]
async fn main() -> Result<(), Box<dyn std::error::Error>> {
    let client = MetProbClient::new("mp_sandbox_demo")?;
    let snap = client.get_daily_max("EGLL", 1).await?;

    println!(
        "EGLL {} -> mu={:.2}, sigma={:.2}, sha256={}",
        snap.target_local_date,
        snap.distribution.mu,
        snap.distribution.sigma,
        snap.provenance_sha256
    );
    Ok(())
}
```

---

## Documentation & Sandbox Access

- **Website**: [https://metprob.com](https://metprob.com)
- **API Reference**: [https://metprob.com/docs](https://metprob.com/docs)
- **Sandbox API Keys & Enterprise PrivateLink**: `founder@metprob.com`
