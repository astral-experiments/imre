//! Lazy metadata for single-threaded string handles. Each allocation has a
//! stable address and removes its entries on mutation, unwrap or final drop.

use std::cell::RefCell;

use hashbrown::HashMap;

use crate::{StrOwner, string_cursor::Cursor};

// Separate tables keep cursor and checkpoint storage out of hash-only keys.
#[derive(Default)]
struct Cache {
    cursors: HashMap<usize, Cursor>,
    hashes: HashMap<usize, Hashes>,
}

thread_local! {
    static CACHE: RefCell<Cache> = RefCell::default();
}

fn entry<'a, V: Default>(map: &'a mut HashMap<usize, V>, text: &StrOwner) -> &'a mut V {
    map.entry(StrOwner::as_ptr(text).addr()).or_insert_with(|| {
        text.mark_cached();
        V::default()
    })
}

pub(crate) fn indexed<T>(text: &StrOwner, f: impl FnOnce(&mut Cursor) -> T) -> T {
    CACHE.with_borrow_mut(|cache| f(entry(&mut cache.cursors, text)))
}

pub(crate) const MIN_HASH_BYTES: usize = 64;

#[derive(Default)]
struct Hashes {
    bytes: usize,
    // Independent keys and encodings. The table hashes UTF-8, whereas
    // hash(str) uses PYTHONHASHSEED and CPython's native-width code units.
    table: Option<u64>,
    python: Option<i64>,
}

fn hashed<T>(text: &StrOwner, f: impl FnOnce(&mut Hashes) -> T) -> T {
    CACHE.with_borrow_mut(|cache| {
        let hashes = entry(&mut cache.hashes, text);
        // Only appends preserve metadata. They keep cursor boundaries valid
        // but change both hashes. All other edits discard the entry outright.
        if hashes.bytes != text.len() {
            *hashes = Hashes {
                bytes: text.len(),
                ..Hashes::default()
            };
        }
        f(hashes)
    })
}

pub(crate) fn table_hash(text: &StrOwner, compute: impl FnOnce(&str) -> u64) -> u64 {
    if text.len() < MIN_HASH_BYTES {
        return compute(text);
    }
    hashed(text, |h| *h.table.get_or_insert_with(|| compute(text)))
}

pub(crate) fn python_hash(text: &StrOwner) -> i64 {
    if text.len() < MIN_HASH_BYTES {
        return crate::python_hash::text(text);
    }
    hashed(text, |h| {
        *h.python
            .get_or_insert_with(|| crate::python_hash::text(text))
    })
}

fn remove<V>(map: &mut HashMap<usize, V>, key: usize) {
    if map.remove(&key).is_some() && map.capacity() > 64 && map.len() < map.capacity() / 4 {
        map.shrink_to_fit();
    }
}

pub(crate) fn forget(key: usize) {
    // Other TLS destructors can release owners after this cache is gone.
    let _ = CACHE.try_with(|cache| {
        let mut cache = cache.borrow_mut();
        remove(&mut cache.cursors, key);
        remove(&mut cache.hashes, key);
    });
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::{
        Str,
        string_cursor::{MIN_BYTES, character, length},
    };

    #[test]
    fn both_hashes_survive_reads_but_neither_survives_edits() {
        let mut text = StrOwner::new(Str::from("a".repeat(MIN_BYTES)));
        assert_eq!(table_hash(&text, |_| 0), 0);
        assert_eq!(python_hash(&text), crate::python_hash::text(&text));
        assert_eq!(length(&text), MIN_BYTES);
        assert_eq!(table_hash(&text, |_| panic!("cached")), 0);

        StrOwner::get_mut_for_append(&mut text).unwrap().push('🙂');
        assert_eq!(length(&text), MIN_BYTES + 1);
        assert_eq!(python_hash(&text), crate::python_hash::text(&text));
        assert_eq!(table_hash(&text, |_| u64::MAX), u64::MAX);

        // A same-byte-length rewrite must invalidate even without a length change.
        let replacement = Str::from("é".repeat(text.len() / 2));
        *StrOwner::get_mut(&mut text).unwrap() = replacement;
        assert_eq!(table_hash(&text, |_| 42), 42);
        assert_eq!(python_hash(&text), crate::python_hash::text(&text));
        assert_eq!(length(&text), text.len() / 2);
    }

    #[test]
    fn metadata_lives_only_as_long_as_the_value_even_with_weak_observers() {
        for unwrap in [false, true] {
            let text = StrOwner::new(Str::from("é".repeat(MIN_BYTES)));
            let key = StrOwner::as_ptr(&text).addr();
            let present = || {
                CACHE.with_borrow(|c| (c.cursors.contains_key(&key), c.hashes.contains_key(&key)))
            };
            assert_eq!(character(&text, -1), Some('é'));
            assert_eq!(present(), (false, false));
            let alias = text.clone();
            assert_eq!(length(&alias), MIN_BYTES);
            python_hash(&alias);
            drop(alias);
            assert_eq!(present(), (true, true));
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
            assert_eq!(present(), (false, false));
        }
    }
}
