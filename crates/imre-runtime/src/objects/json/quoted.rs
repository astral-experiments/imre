//! Find the closing quote, optionally proving the spelling is canonical for
//! either ensure_ascii setting. Both scans start after the opening quote.

#[cfg(target_arch = "x86_64")]
#[inline]
fn masks(block: &[u8; 16]) -> (u16, u16, u16) {
    use std::arch::x86_64::*;
    // SAFETY: SSE2 is baseline on x86-64. The borrow covers one unaligned load.
    unsafe {
        let v = _mm_loadu_si128(block.as_ptr().cast());
        let eq = |b: u8| _mm_cmpeq_epi8(v, _mm_set1_epi8(b as i8));
        let mask = |v| _mm_movemask_epi8(v) as u16;
        // Signed comparison excludes high-bit bytes and ASCII controls.
        let invalid = _mm_or_si128(_mm_cmplt_epi8(v, _mm_set1_epi8(32)), eq(127));
        (mask(eq(b'"')), mask(eq(b'\\')), mask(invalid))
    }
}

fn end<const CANONICAL: bool>(mut rest: &[u8]) -> Option<usize> {
    let len = rest.len();
    let mut escape = false;
    while !rest.is_empty() {
        let base = len - rest.len();
        #[cfg(target_arch = "x86_64")]
        if let Some(block) = rest.first_chunk() {
            let (quotes, slashes, invalid) = masks(block);
            let escaped = (slashes << 1) | u16::from(escape);
            // Without adjacent backslashes, each escapes exactly the next byte.
            // Use the scalar loop for runs whose parity determines the result.
            if escaped & slashes == 0 {
                let closing = (quotes & !escaped).trailing_zeros();
                if CANONICAL && (invalid | (escaped & !quotes)).trailing_zeros() < closing {
                    return None;
                }
                if closing < 16 {
                    return Some(base + closing as usize);
                }
                escape = slashes >> 15 != 0;
                rest = &rest[16..];
                continue;
            }
        }
        let (block, tail) = rest.split_at(rest.len().min(16));
        for (i, &b) in block.iter().enumerate() {
            escape = match (escape, b) {
                (true, b'"' | b'\\') => false,
                (true, _) if CANONICAL => return None,
                (false, b'"') => return Some(base + i),
                (false, b'\\') => true,
                (_, b' '..=b'~') => false,
                _ if CANONICAL => return None,
                _ => false,
            };
        }
        rest = tail;
    }
    None
}

pub(super) fn closing_quote(rest: &[u8]) -> Option<usize> {
    end::<false>(rest)
}

/// Only printable ASCII, with escapes solely for double quotes and backslashes.
pub(super) fn canonical_ascii_end(rest: &[u8]) -> Option<usize> {
    end::<true>(rest)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn backslash_parity_across_blocks_and_garbage_after_the_token() {
        for pad in 0..32 {
            for n in 0..33 {
                let tail = format!("{}{}\"\"\\u0000🚀", "a".repeat(pad), "\\".repeat(n));
                let expected = Some(pad + n + n % 2);
                assert_eq!(closing_quote(tail.as_bytes()), expected);
                assert_eq!(canonical_ascii_end(tail.as_bytes()), expected);
            }
            for bad in ["\\n", "\0", "é", "\x7f", "\\/"] {
                let tail = format!("{}{bad}\"                  ", "a".repeat(pad));
                assert_eq!(closing_quote(tail.as_bytes()), Some(pad + bad.len()));
                assert_eq!(canonical_ascii_end(tail.as_bytes()), None);
            }
        }
        for tail in ["", "abc", "\\", "\\\""] {
            assert_eq!(closing_quote(tail.as_bytes()), None);
        }
    }
}
