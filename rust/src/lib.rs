//! Typed async Rust REST client and WebSocket posterior stream frames for MetProb (`https://api.metprob.com/v1`).

use reqwest::{header, Client};
use serde::{Deserialize, Serialize};
use std::time::Duration;

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct SkewTParams {
    #[serde(default = "default_skew_t_family")]
    pub family: String,
    pub mu: f64,
    pub sigma: f64,
    pub gamma: f64,
    pub nu: f64,
}

fn default_skew_t_family() -> String {
    "skew_t".to_string()
}

impl SkewTParams {
    pub fn is_valid(&self) -> bool {
        self.mu.is_finite()
            && self.sigma.is_finite()
            && self.gamma.is_finite()
            && self.nu.is_finite()
            && self.sigma > 0.0
            && self.gamma > 0.0
            && self.nu > 2.0
    }
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct ProbabilityBucket {
    pub label: String,
    pub lo: Option<f64>,
    pub hi: Option<f64>,
    pub probability: f64,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct DailyExtremeResponse {
    pub schema_version: u32,
    pub station: String,
    pub target_local_date: String,
    pub as_of_ms: i64,
    pub valid_until_ms: i64,
    pub provenance_sha256: String,
    pub distribution: SkewTParams,
    pub buckets: Vec<ProbabilityBucket>,
}

/// Real-time WebSocket stream envelope (`wss://stream.metprob.com/v1/ws`).
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(tag = "channel", rename_all = "snake_case")]
pub enum StreamEvent {
    PosteriorUpdate {
        station: String,
        target_local_date: String,
        trigger_source: String,
        as_of_ms: i64,
        available_ms: i64,
        provenance_sha256: String,
        distribution: SkewTParams,
    },
    MetarObservation {
        station: String,
        observed_ms: i64,
        received_ms: i64,
        temp_c: f64,
        dewpoint_c: Option<f64>,
        report_type: String,
        raw_metar: String,
    },
    Heartbeat {
        server_ms: i64,
    },
}

impl StreamEvent {
    /// Enforce zero-lookahead provenance invariant (`available_ms >= as_of_ms`).
    pub fn validate_provenance(&self) -> Result<(), &'static str> {
        match self {
            StreamEvent::PosteriorUpdate {
                as_of_ms,
                available_ms,
                provenance_sha256,
                distribution,
                ..
            } => {
                if available_ms < as_of_ms {
                    return Err("available_ms precedes as_of_ms");
                }
                if provenance_sha256.trim().len() < 16 {
                    return Err("provenance_sha256 digest too short");
                }
                if !distribution.is_valid() {
                    return Err("invalid Skew-t parameters");
                }
                Ok(())
            }
            StreamEvent::MetarObservation {
                observed_ms,
                received_ms,
                ..
            } => {
                if received_ms < observed_ms {
                    return Err("received_ms precedes observed_ms");
                }
                Ok(())
            }
            StreamEvent::Heartbeat { .. } => Ok(()),
        }
    }
}

#[derive(Clone)]
pub struct MetProbClient {
    http: Client,
    base_url: String,
}

impl MetProbClient {
    pub fn new(api_key: &str) -> Result<Self, reqwest::Error> {
        Self::with_base_url(api_key, "https://api.metprob.com/v1")
    }

    pub fn with_base_url(api_key: &str, base_url: &str) -> Result<Self, reqwest::Error> {
        let mut headers = header::HeaderMap::new();
        let auth_val = header::HeaderValue::from_str(&format!("Bearer {}", api_key.trim()))
            .expect("valid bearer token header");
        headers.insert(header::AUTHORIZATION, auth_val);

        let http = Client::builder()
            .default_headers(headers)
            .timeout(Duration::from_secs(5))
            .user_agent("metprob-rust/0.1.3")
            .build()?;

        Ok(Self {
            http,
            base_url: base_url.trim_end_matches('/').to_string(),
        })
    }

    pub async fn get_daily_max(
        &self,
        station: &str,
        lead_days: u8,
    ) -> Result<DailyExtremeResponse, reqwest::Error> {
        let url = format!("{}/distributions/daily-max", self.base_url);
        self.http
            .get(&url)
            .query(&[
                ("station", station.to_uppercase()),
                ("lead_days", lead_days.to_string()),
            ])
            .send()
            .await?
            .error_for_status()?
            .json::<DailyExtremeResponse>()
            .await
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn parses_and_validates_posterior_ws_frame() {
        let raw = r#"{
            "channel": "posterior_update",
            "station": "RJTT",
            "target_local_date": "2027-01-02",
            "trigger_source": "SPECI_RJTT_0530Z",
            "as_of_ms": 1798781400000,
            "available_ms": 1798781400380,
            "provenance_sha256": "a4f18c902b7e4d139c05f8a21e66b310",
            "distribution": { "mu": 11.85, "sigma": 1.04, "gamma": 1.18, "nu": 6.5 }
        }"#;
        let ev: StreamEvent = serde_json::from_str(raw).expect("valid json");
        assert!(ev.validate_provenance().is_ok());
    }

    #[test]
    fn rejects_lookahead_timestamp_violation() {
        let bad = r#"{
            "channel": "posterior_update",
            "station": "EGLL",
            "target_local_date": "2027-01-02",
            "trigger_source": "METAR_EGLL",
            "as_of_ms": 1798781400900,
            "available_ms": 1798781400100,
            "provenance_sha256": "a4f18c902b7e4d139c05f8a21e66b310",
            "distribution": { "mu": 8.74, "sigma": 1.09, "gamma": 1.04, "nu": 7.0 }
        }"#;
        let ev: StreamEvent = serde_json::from_str(bad).expect("valid json");
        assert!(ev.validate_provenance().is_err());
    }
}
