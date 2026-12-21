//! Join decimal integers without allocating a string for each tagged value.

use std::ptr;

use super::{check_interrupt, own_joined};
use crate::integer_text::decimal_string;
use crate::{Error, Int, List, Str, StrOwner};

enum Fault {
    Conversion(Error),
    Join(Error),
}

struct Row {
    len: Option<usize>,
    boxed: Vec<Str>,
}

impl Row {
    fn measure(values: &[Int], separator_len: usize) -> Result<Self, Fault> {
        let mut boxed = Vec::new();
        let mut len = separator_len.checked_mul(values.len().saturating_sub(1));
        for value in values {
            check_interrupt().map_err(Fault::Join)?;
            let width = if let Some(n) = value.as_small() {
                1 + n.unsigned_abs().checked_ilog10().unwrap_or(0) as usize + usize::from(n < 0)
            } else {
                let text = decimal_string(value).map_err(Fault::Conversion)?;
                let width = text.len();
                boxed
                    .try_reserve(1)
                    .map_err(|_| Fault::Join(Error::memory_error()))?;
                boxed.push(text);
                width
            };
            // A later conversion error takes precedence over join overflow.
            len = len.and_then(|len| len.checked_add(width));
        }
        check_interrupt().map_err(Fault::Join)?; // Exhaustion, including an empty list.
        Ok(Self { len, boxed })
    }

    fn render(&self, values: &[Int], separator: &str) -> Option<Str> {
        let len = self.len?;
        let mut result = crate::try_str_buffer(len)?;
        // SAFETY: Fill the buffer in order with valid UTF-8. The inline tag
        // can only be overwritten as the last byte of a full inline string.
        let mut out = &mut (unsafe { result.spare_capacity_mut() })[..len];
        let mut put = |s: &str| {
            out.split_off_mut(..s.len())
                .unwrap()
                .write_copy_of_slice(s.as_bytes());
        };
        let mut boxed = self.boxed.iter();
        let mut digits = itoa::Buffer::new();
        for (i, value) in values.iter().enumerate() {
            if i != 0 {
                put(separator);
            }
            put(match value.as_small() {
                Some(n) => digits.format(n),
                None => boxed.next().unwrap(),
            });
        }
        assert!(out.is_empty());
        // SAFETY: All len bytes are initialized and each fragment is valid UTF-8.
        unsafe { result.set_len(len) };
        Some(result)
    }
}

fn join(values: &[Int], separator: &str) -> Result<StrOwner, Fault> {
    if let [value] = values {
        // A singleton join returns the exact string produced by str(value).
        check_interrupt().map_err(Fault::Join)?;
        let owner = decimal_string(value)
            .and_then(own_joined)
            .map_err(Fault::Conversion)?;
        check_interrupt().map_err(Fault::Join)?;
        return Ok(owner);
    }
    let row = Row::measure(values, separator.len())?;
    let text = row
        .render(values, separator)
        .ok_or_else(|| Fault::Join(Error::memory_error()))?;
    own_joined(text).map_err(Fault::Join)
}

/// Transfers one owned result. With an exception pending, address 1 denotes
/// failure in str(value), and null denotes failure at join (including
/// interruption while requesting the next item).
///
/// # Safety
/// Keep the exact string and list[int] rooted for the call on the list's
/// owning thread. No concurrent mutation or outstanding mutable borrow.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn imre_str_join_ints(
    separator: *const Str,
    values: *const List,
) -> *const Str {
    const { assert!(align_of::<Str>() > 1) }
    // SAFETY: The caller roots both operands. Formatting and interrupt checks
    // run no Python callbacks, so the same list contents are measured and copied.
    match unsafe { (*values).0.with(|values| join(values, &*separator)) } {
        Ok(owner) => StrOwner::into_raw(owner),
        Err(Fault::Conversion(error)) => error.returning(ptr::without_provenance(1)),
        Err(Fault::Join(error)) => error.returning(ptr::null()),
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn empty_joins_share_an_owner_but_even_one_digit_is_fresh() {
        let result = |values: &[Int]| join(values, "").ok().unwrap();
        assert!(StrOwner::ptr_eq(&result(&[]), &result(&[])));
        let digit = [Int::small(0).unwrap()];
        let first = result(&digit);
        let second = result(&digit);
        assert_eq!(first.as_str(), "0");
        assert!(!StrOwner::ptr_eq(&first, &second));
    }

    #[test]
    fn overflow_and_reservation_failure_are_deferred_until_join() {
        let values = [1, 2, 3].map(|i| Int::small(i).unwrap());
        // Two separators plus three digits either fill usize or overflow it.
        for width in [(usize::MAX - 3) / 2, usize::MAX] {
            let row = Row::measure(&values, width).ok().unwrap();
            assert!(row.render(&values, ",").is_none());
        }
    }
}
