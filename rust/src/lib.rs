//! Typed async Rust REST client, WebSocket posterior stream frames, and Fernandez-Steel
//! Skew-t PDF/CDF & Degree-Day (HDD/CDD) quadrature for MetProb (`https://api.metprob.com/v1`).

use reqwest::{header, Client};
use serde::{Deserialize, Serialize};
use std::f64::consts::PI;
use std::time::Duration;

/// Lanczos approximation for `ln(Gamma(z))` on `z > 0` (~15 digits of precision, zero external FFI).
fn ln_gamma(z: f64) -> f64 {
    const COEFFS: [f64; 9] = [
        0.999_999_999_999_809_9,
        676.520_368_121_885_1,
        -1_259.139_216_722_402_8,
        771.323_428_777_653_1,
        -176.615_029_162_140_6,
        12.507_343_278_686_905,
        -0.138_571_095_265_720_12,
        9.984_369_578_019_572e-6,
        1.505_632_735_149_311_6e-7,
    ];
    let zm1 = z - 1.0;
    let mut x = COEFFS[0];
    for (i, &c) in COEFFS.iter().enumerate().skip(1) {
        x += c / (zm1 + i as f64);
    }
    let t = zm1 + 7.5;
    0.5 * (2.0 * PI).ln() + (zm1 + 0.5) * t.ln() - t + x.ln()
}

fn student_t_pdf(z: f64, nu: f64) -> f64 {
    let log_norm = ln_gamma(0.5 * (nu + 1.0)) - ln_gamma(0.5 * nu) - 0.5 * (nu * PI).ln();
    (log_norm - 0.5 * (nu + 1.0) * (1.0 + (z * z) / nu).ln()).exp()
}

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

    /// Evaluate Fernandez-Steel Skew-t probability density `f(x | mu, sigma, gamma, nu)`.
    pub fn pdf(&self, x: f64) -> f64 {
        let z = (x - self.mu) / self.sigma;
        let scale = 2.0 / (self.sigma * (self.gamma + 1.0 / self.gamma));
        let sz = if z >= 0.0 { z / self.gamma } else { z * self.gamma };
        scale * student_t_pdf(sz, self.nu)
    }

    /// Evaluate cumulative distribution `P(X <= x)` via composite Simpson quadrature.
    pub fn cdf(&self, x: f64, steps: usize) -> f64 {
        let lower = self.mu - 14.0 * self.sigma * (1.0_f64).max(1.0 / self.gamma);
        let upper = self.mu + 14.0 * self.sigma * (1.0_f64).max(self.gamma);
        if x <= lower {
            return 0.0;
        }
        if x >= upper {
            return 1.0;
        }
        let n = if steps % 2 == 0 { steps.max(2) } else { steps + 1 };
        let h = (x - lower) / (n as f64);
        let mut acc = self.pdf(lower) + self.pdf(x);
        for i in 1..n {
            let w = if i % 2 == 1 { 4.0 } else { 2.0 };
            acc += w * self.pdf(lower + (i as f64) * h);
        }
        (acc * h / 3.0).clamp(0.0, 1.0)
    }

    /// Upper-tail exceedance probability `P(X >= threshold)`.
    pub fn exceedance_prob(&self, threshold: f64) -> f64 {
        1.0 - self.cdf(threshold, 800)
    }

    /// Expected Cooling Degree Days `E[max(0, X - base_temp)]`.
    pub fn expected_cdd(&self, base_temp: f64) -> f64 {
        let upper = self.mu + 14.0 * self.sigma * (1.0_f64).max(self.gamma);
        if base_temp >= upper {
            return 0.0;
        }
        let lower = base_temp.max(self.mu - 14.0 * self.sigma * (1.0_f64).max(1.0 / self.gamma));
        let n = 800usize;
        let h = (upper - lower) / (n as f64);
        let f = |t: f64| (t - base_temp).max(0.0) * self.pdf(t);
        let mut acc = f(lower) + f(upper);
        for i in 1..n {
            let w = if i % 2 == 1 { 4.0 } else { 2.0 };
            acc += w * f(lower + (i as f64) * h);
        }
        (acc * h / 3.0).max(0.0)
    }

    /// Expected Heating Degree Days `E[max(0, base_temp - X)]`.
    pub fn expected_hdd(&self, base_temp: f64) -> f64 {
        let lower = self.mu - 14.0 * self.sigma * (1.0_f64).max(1.0 / self.gamma);
        if base_temp <= lower {
            return 0.0;
        }
        let upper = base_temp.min(self.mu + 14.0 * self.sigma * (1.0_f64).max(self.gamma));
        let n = 800usize;
        let h = (upper - lower) / (n as f64);
        let f = |t: f64| (base_temp - t).max(0.0) * self.pdf(t);
        let mut acc = f(lower) + f(upper);
        for i in 1..n {
            let w = if i % 2 == 1 { 4.0 } else { 2.0 };
            acc += w * f(lower + (i as f64) * h);
        }
        (acc * h / 3.0).max(0.0)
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
            .user_agent("metprob-rust/0.1.4")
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

    #[test]
    fn skew_t_quadrature_and_degree_day_convexity() {
        let sym = SkewTParams {
            family: "skew_t".to_string(),
            mu: 18.0,
            sigma: 1.35,
            gamma: 1.0,
            nu: 7.0,
        };
        assert!((sym.cdf(18.0, 800) - 0.5).abs() < 1e-3);

        let skewed = SkewTParams {
            family: "skew_t".to_string(),
            mu: 18.0,
            sigma: 1.35,
            gamma: 1.18,
            nu: 6.2,
        };
        let cdd = skewed.expected_cdd(18.0);
        let hdd = skewed.expected_hdd(18.0);
        assert!(cdd > 0.55);
        assert!(cdd > hdd);
    }
}
