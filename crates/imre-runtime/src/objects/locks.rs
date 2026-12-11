//! Timeout validation for native locks.
use super::exceptions::Result;
use super::{Error, Int, Kind};
use std::time::Duration;

// CPython rounds up to microseconds. Windows reserves 0xffffffff milliseconds for INFINITE.
const MAX_TIMEOUT_NS: i64 = if cfg!(windows) {
    0xffff_fffe * 1_000_000
} else {
    i64::MAX / 1_000 * 1_000
};

/// Validate the requested wait before inspecting the lock, including nonblocking calls.
fn wait_duration(blocking: bool, ns: i64) -> Result<Option<Duration>> {
    if ns == -1_000_000_000 {
        return Ok(None);
    }
    if !blocking {
        return Err(Error::new(
            Kind::ValueError,
            "can't specify a timeout for a non-blocking call",
        ));
    }
    if ns < 0 {
        return Err(Error::new(
            Kind::ValueError,
            "timeout value must be a non-negative number",
        ));
    }
    if ns > MAX_TIMEOUT_NS {
        return Err(Error::new(
            Kind::OverflowError,
            "timeout value is too large",
        ));
    }
    Ok(Some(Duration::from_nanos(ns as u64)))
}

/// CPython rounds fractional timeouts away from zero before converting to PyTime_t.
pub(crate) fn timeout_float(blocking: bool, seconds: f64) -> Result<Option<Duration>> {
    if seconds.is_nan() {
        return Err(Error::new(
            Kind::ValueError,
            "Invalid value NaN (not a number)",
        ));
    }
    const LIMIT: f64 = 9_223_372_036_854_775_808.0;
    let ns = seconds * 1e9;
    let ns = if ns < 0.0 { ns.floor() } else { ns.ceil() };
    if !(-LIMIT..LIMIT).contains(&ns) {
        return Err(Error::new(
            Kind::OverflowError,
            "timestamp out of range for platform time_t",
        ));
    }
    wait_duration(blocking, ns as i64)
}

/// Convert integer seconds without losing precision before validating the timeout.
pub(crate) fn timeout_int(blocking: bool, seconds: &Int) -> Result<Option<Duration>> {
    let ns = seconds
        .as_small()
        .and_then(|s| s.checked_mul(1_000_000_000));
    ns.ok_or_else(|| {
        Error::new(
            Kind::OverflowError,
            "timestamp too large to convert to C PyTime_t",
        )
    })
    .and_then(|ns| wait_duration(blocking, ns))
}
