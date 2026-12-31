//! Typed async Rust client for the MetProb Probabilistic Weather API (`https://api.metprob.com/v1`).

use reqwest::{header, Client};
use serde::{Deserialize, Serialize};
use std::time::Duration;

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct SkewTParams {
    pub family: String,
    pub mu: f64,
    pub sigma: f64,
    pub gamma: f64,
    pub nu: f64,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ProbabilityBucket {
    pub label: String,
    pub lo: Option<f64>,
    pub hi: Option<f64>,
    pub probability: f64,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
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
            .user_agent("metprob-rust/0.1.2")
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
