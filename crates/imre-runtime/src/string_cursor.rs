//! Translate Python character indices to UTF-8 offsets on each long string.

use std::cell::RefCell;

use crate::StrOwner;

pub(crate) const MIN_BYTES: usize = 256;
// One machine word per block, allocated only for nonlocal access.
const BLOCK: usize = 64;

#[derive(Clone, Copy, Default)]
struct Position {
    scalar: usize,
    byte: usize,
}

// Shared owners are single-threaded. The allocation address stays stable
// until the last strong owner drops or unwraps the string. The owner removes
// its entry before either operation, and before permitting arbitrary edits.
thread_local! {
    static INDICES: RefCell<hashbrown::HashMap<usize, Cursor>> = RefCell::default();
}

fn indexed<T>(text: &StrOwner, f: impl FnOnce(&mut Cursor) -> T) -> T {
    INDICES.with_borrow_mut(|indices| {
        let key = StrOwner::as_ptr(text).addr();
        let cursor = indices.entry(key).or_insert_with(|| {
            text.mark_indexed();
            Cursor::default()
        });
        f(cursor)
    })
}

pub(crate) fn forget(key: usize) {
    // Other TLS destructors can release owners after the index table is gone.
    let _ = INDICES.try_with(|indices| {
        let mut indices = indices.borrow_mut();
        indices.remove(&key);
        if indices.capacity() > 64 && indices.len() < indices.capacity() / 4 {
            indices.shrink_to_fit();
        }
    });
}

#[derive(Default)]
struct Cursor {
    // Furthest known boundary. All offsets survive an append, even if it moves
    // the buffer. Arbitrary mutation discards the entire index.
    counted: Position,
    recent: Position,
    // Byte offsets of characters BLOCK, 2 * BLOCK, ... (zero is implicit).
    blocks: Vec<usize>,
    #[cfg(test)]
    walked: usize,
}

impl Cursor {
    fn length(&mut self, text: &str) -> usize {
        if self.counted.byte != text.len() {
            let extra = text[self.counted.byte..].chars().count();
            self.counted.scalar += extra;
            self.counted.byte = text.len();
            #[cfg(test)]
            {
                self.walked += extra;
            }
        }
        self.counted.scalar
    }

    fn remember(&mut self, position: Position) {
        self.recent = position;
        if position.byte > self.counted.byte {
            self.counted = position;
        }
    }

    /// Extend the sparse index only through the requested block. Each complete
    /// block is traversed at most once, even as the string grows.
    fn checkpoint(&mut self, text: &str, target: usize) -> Position {
        let block = target / BLOCK;
        while self.blocks.len() < block {
            let start = self.blocks.last().copied().unwrap_or(0);
            let mut chars = text[start..].chars();
            chars.nth(BLOCK - 1).expect("within the counted prefix");
            self.blocks.push(text.len() - chars.as_str().len());
            #[cfg(test)]
            {
                self.walked += BLOCK;
            }
        }
        Position {
            scalar: block * BLOCK,
            byte: if block == 0 {
                0
            } else {
                self.blocks[block - 1]
            },
        }
    }

    /// An unknown suffix is walked once. Within the counted prefix, walk at
    /// most BLOCK characters from a nearby boundary or a sparse checkpoint.
    fn seek(&mut self, text: &str, target: usize) -> Option<usize> {
        let end = self.counted;
        let from = if target > end.scalar {
            if target - end.scalar > text.len() - end.byte {
                return None;
            }
            end
        } else if end.scalar == end.byte {
            // Every character in this prefix occupies one byte.
            return Some(target);
        } else if self.recent.scalar.abs_diff(target) <= BLOCK {
            self.recent
        } else if end.scalar - target <= BLOCK {
            end
        } else {
            self.checkpoint(text, target)
        };
        #[cfg(test)]
        {
            self.walked += from.scalar.abs_diff(target);
        }
        let byte = match target.cmp(&from.scalar) {
            std::cmp::Ordering::Equal => from.byte,
            std::cmp::Ordering::Less => {
                text[..from.byte]
                    .char_indices()
                    .rev()
                    .nth(from.scalar - target - 1)?
                    .0
            }
            std::cmp::Ordering::Greater => {
                let mut chars = text[from.byte..].chars();
                if chars.nth(target - from.scalar - 1).is_none() {
                    // Record the true length so repeated misses cost O(1).
                    self.length(text);
                    return None;
                }
                text.len() - chars.as_str().len()
            }
        };
        self.remember(Position {
            scalar: target,
            byte,
        });
        Some(byte)
    }
}

pub(crate) fn length(text: &StrOwner) -> usize {
    if text.len() < MIN_BYTES {
        text.chars().count()
    } else {
        indexed(text, |cursor| cursor.length(text))
    }
}

pub(crate) fn character(text: &StrOwner, index: isize) -> Option<char> {
    // Keep endpoint reads cheap even for a cold, very large string.
    if text.len() < MIN_BYTES || index.unsigned_abs() < 8 {
        return if index < 0 {
            text.chars().rev().nth(index.unsigned_abs() - 1)
        } else {
            text.chars().nth(index as usize)
        };
    }
    indexed(text, |cursor| {
        let target = if index < 0 {
            cursor.length(text).checked_sub(index.unsigned_abs())?
        } else {
            index as usize
        };
        text[cursor.seek(text, target)?..].chars().next()
    })
}

pub(crate) fn find(text: &StrOwner, needle: &str, start: usize) -> Option<usize> {
    indexed(text, |cursor| {
        let byte = cursor.seek(text, start)?;
        let remainder = &text[byte..];
        let offset = match needle.as_bytes() {
            [ascii] => remainder.find(char::from(*ascii)),
            _ => remainder.find(needle),
        }?;
        let scalar = if cursor.counted.scalar == text.len() {
            byte + offset
        } else {
            start + remainder[..offset].chars().count()
        };
        cursor.remember(Position {
            scalar,
            byte: byte + offset,
        });
        Some(scalar)
    })
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::Str;

    #[test]
    fn index_lives_only_as_long_as_the_value_even_with_weak_observers() {
        for unwrap in [false, true] {
            let text = StrOwner::new(Str::from("é".repeat(MIN_BYTES)));
            let key = StrOwner::as_ptr(&text).addr();
            let present = || INDICES.with_borrow(|indices| indices.contains_key(&key));
            assert_eq!(character(&text, -1), Some('é'));
            assert!(!present());
            let alias = text.clone();
            assert_eq!(length(&alias), MIN_BYTES);
            drop(alias);
            assert!(present());
            let observer = StrOwner::downgrade(&text);
            assert!(StrOwner::ptr_eq(
                &text,
                &observer.clone().upgrade().unwrap()
            ));
            if unwrap {
                assert!(StrOwner::try_unwrap(text).is_ok());
            } else {
                drop(text);
            }
            assert!(observer.upgrade().is_none());
            assert!(!present());
        }
    }

    #[test]
    fn interleaved_scans_walk_linear_prefixes_without_checkpoints() {
        for n in [1024, 4096, 16_384] {
            let a = StrOwner::new(Str::from("xé".repeat(n)));
            let b = StrOwner::new(Str::from("🦊e".repeat(n)));
            for i in 0..2 * n {
                assert_eq!(length(&a), 2 * n);
                assert_eq!(character(&a, i as isize), Some(['x', 'é'][i % 2]));
                assert_eq!(character(&b, -1 - i as isize), Some(['e', '🦊'][i % 2]));
            }
            for text in [&a, &b] {
                indexed(text, |cursor| {
                    assert!(cursor.blocks.is_empty());
                    // One length pass and one traversal, regardless of n.
                    assert!((2 * n + 1..=4 * n).contains(&cursor.walked));
                });
            }
        }
    }

    #[test]
    fn nonlocal_access_has_bounded_work_per_read() {
        for n in [1024, 4096, 16_384] {
            let text = StrOwner::new(Str::from("aé界🦊".repeat(n / 4)));
            for i in 0..n {
                let at = (i * 457) % n;
                assert_eq!(
                    character(&text, at as isize),
                    Some(['a', 'é', '界', '🦊'][at % 4])
                );
            }
            indexed(&text, |cursor| {
                // At most two passes to count and index, then at most one block per read.
                assert!(cursor.walked <= n * (2 + BLOCK));
                assert!(!cursor.blocks.is_empty());
                assert!(cursor.blocks.len() <= n / BLOCK);
            });
        }
    }

    #[test]
    fn appends_count_only_the_suffix_and_other_edits_discard_offsets() {
        let mut text = StrOwner::new(Str::from("x".repeat(MIN_BYTES)));
        assert_eq!(length(&text), MIN_BYTES);
        for i in 1..=2048 {
            StrOwner::get_mut_for_append(&mut text).unwrap().push('é');
            assert_eq!(length(&text), MIN_BYTES + i);
        }
        assert_eq!(indexed(&text, |cursor| cursor.walked), MIN_BYTES + 2048);
        assert_eq!(character(&text, 1000), Some('é'));
        assert_eq!(character(&text, isize::MIN), None);
        assert_eq!(character(&text, isize::MAX), None);
        let bytes = text.len();
        *StrOwner::get_mut(&mut text).unwrap() = Str::from("a".repeat(bytes));
        assert_eq!(character(&text, 1000), Some('a'));
        assert_eq!(length(&text), bytes);
        assert!(indexed(&text, |cursor| cursor.blocks.is_empty()));
    }

    #[test]
    fn searches_and_indices_can_move_in_either_direction() {
        for unit in ["abc", "aé🦀", "e\u{301}\0"] {
            let text = StrOwner::new(Str::from(unit.repeat(400)));
            let chars: Vec<_> = text.chars().collect();
            for at in [1, 503, 87, 1199, 600, 1200, 1201, 0] {
                for needle in ["", "a", "é", "🦀", "absent"] {
                    let rest: String = chars.iter().skip(at).collect();
                    let expected = (at <= chars.len())
                        .then(|| rest.find(needle))
                        .flatten()
                        .map(|byte| at + rest[..byte].chars().count());
                    assert_eq!(find(&text, needle, at), expected);
                }
                assert_eq!(length(&text), chars.len());
                assert_eq!(character(&text, at as isize), chars.get(at).copied());
                assert_eq!(
                    character(&text, -(at as isize) - 1),
                    chars.iter().rev().nth(at).copied()
                );
            }
            let observer = StrOwner::downgrade(&text);
            drop(text);
            assert!(observer.upgrade().is_none());
        }
    }
}
