//! Measures and copies separated decimal bytes into the destination's own string storage.
use crate::{Result, Str, StrOwner};
use std::mem::MaybeUninit;

struct Digits {
    bytes: [u8; 3],
    len: u8,
}

const fn spelling(b: u8) -> Digits {
    let ones = b'0' + b % 10;
    let tens = b'0' + b / 10 % 10;
    let (bytes, len) = match b {
        0..10 => ([ones, 0, 0], 1),
        10..100 => ([tens, ones, 0], 2),
        _ => ([b'0' + b / 100, tens, ones], 3),
    };
    Digits { bytes, len }
}

static DIGITS: [Digits; 256] = {
    let mut table = [const { spelling(0) }; 256];
    let mut b = 0;
    while b < table.len() {
        table[b] = spelling(b as u8);
        b += 1;
    }
    table
};

pub(in crate::objects) struct DecimalRow<'a> {
    prefix: &'a str,
    separator: &'a str,
    data: &'a [u8],
    suffix: &'a str,
    len: usize,
}

fn put(dst: &mut &mut [MaybeUninit<u8>], bytes: &[u8]) {
    dst.split_off_mut(..bytes.len())
        .unwrap()
        .write_copy_of_slice(bytes);
}

impl<'a> DecimalRow<'a> {
    pub(in crate::objects) fn new(
        prefix: &'a str,
        separator: &'a str,
        data: &'a [u8],
        suffix: &'a str,
    ) -> Option<Self> {
        let overhead = separator
            .len()
            .checked_mul(data.len().saturating_sub(1))?
            .checked_add(prefix.len())?
            .checked_add(suffix.len())?;
        let len = data.iter().try_fold(overhead, |n, &b| {
            n.checked_add(usize::from(DIGITS[b as usize].len))
        })?;
        Some(Self {
            prefix,
            separator,
            data,
            suffix,
            len,
        })
    }

    pub(in crate::objects) fn len(&self) -> usize {
        self.len
    }

    /// Expects space already reserved for the complete row.
    pub(in crate::objects) fn append_to(&self, text: &mut Str) {
        let end = text.len() + self.len;
        // SAFETY: the row fills this spare capacity with valid UTF-8 and sets the length below.
        let mut spare = &mut unsafe { text.spare_capacity_mut() }[..self.len];
        put(&mut spare, self.prefix.as_bytes());
        for (i, &b) in self.data.iter().enumerate() {
            if i != 0 {
                match self.separator.as_bytes() {
                    [a, b] => put(&mut spare, &[*a, *b]),
                    sep => put(&mut spare, sep),
                }
            }
            let digits = &DIGITS[b as usize];
            match digits.len {
                1 => put(&mut spare, &digits.bytes[..1]),
                2 => put(&mut spare, &digits.bytes[..2]),
                _ => put(&mut spare, &digits.bytes),
            }
        }
        put(&mut spare, self.suffix.as_bytes());
        assert!(spare.is_empty());
        // SAFETY: each put consumed and initialized a disjoint prefix of spare.
        // Decimal ASCII and the complete UTF-8 strings preserve the encoding.
        unsafe { text.set_len(end) };
    }

    pub(in crate::objects) fn materialize(&self) -> Result<StrOwner> {
        let mut text =
            Str::try_with_capacity(self.len).map_err(|_| crate::Error::memory_error())?;
        self.append_to(&mut text);
        crate::objects::stdlib::own_joined(text)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn measured_lengths_match_utf8_writes_across_inline_capacity() {
        let bytes: Vec<u8> = (0..=255).collect();
        for sep in ["", ",", "é", "🐍"] {
            for n in (0..32).chain([bytes.len()]) {
                let data = &bytes[..n];
                let row = DecimalRow::new("[", sep, data, "雪").unwrap();
                let numbers = data.iter().map(u8::to_string).collect::<Vec<_>>().join(sep);
                assert_eq!(
                    row.materialize().ok().unwrap().as_str(),
                    format!("[{numbers}雪")
                );
            }
        }
    }
}
