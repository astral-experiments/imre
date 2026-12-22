//! A string exposed to C owns a stable, NUL-terminated UTF-8 view. A C
//! reference retains that string. Append, unwrap and destruction can reclaim
//! the view only when no C reference remains, even if weak observers survive.

use super::{FLAGS, Shared};
use crate::Str;
use allocator_api2::alloc::AllocError;
use std::cell::Cell;
use std::mem::{ManuallyDrop, MaybeUninit};
use triomphe::{Arc, HeaderSlice, HeaderWithLength, ThinArc, UniqueArc};

// The other two low bits record ASCII and cached-string metadata.
const VIEW: usize = FLAGS + 1;
const WEAK_UNIT: usize = VIEW << 1;
const _: () = assert!(align_of::<Utf8View>() >= WEAK_UNIT);

// Python.h reads this prefix. The owner and counts stay private.
#[repr(C)]
struct Utf8Span {
    data: Cell<*const std::ffi::c_char>,
    len: isize,
}

#[repr(C, align(16))]
pub(crate) struct Utf8View {
    span: Utf8Span,
    pub(crate) owner: *const Str,
    weak_count: Cell<usize>,
}

// One allocation holds the header and the terminated bytes immediately after it.
type View = ThinArc<Utf8View, MaybeUninit<u8>>;

type Buffer = UniqueArc<HeaderSlice<HeaderWithLength<Utf8View>, [MaybeUninit<u8>]>>;

// Consecutive calls on short-lived strings can reuse a single block.
// Large strings neither take nor replace it.
const MAX_SPARE: usize = 256;

thread_local! {
    static SPARE: Cell<Option<Buffer>> = const { Cell::new(None) };
}

#[cold]
fn recycle(view: View) {
    if view.slice.len() <= MAX_SPARE
        && let Ok(mut buffer) = Arc::try_unique(Arc::from_thin(view))
    {
        buffer.header.header.owner = std::ptr::null();
        let _ = SPARE.try_with(|slot| slot.set(Some(buffer)));
    }
}

// The allocation stores its weak count inline until a C view takes over
// the count. ASCII and CACHED stay in the low bits either way, so native
// string scans can still read them without following a pointer.
#[repr(transparent)]
pub(super) struct Observers(Cell<usize>);

impl Observers {
    pub(super) const fn new() -> Self {
        Self(Cell::new(WEAK_UNIT))
    }

    #[inline]
    fn view(&self) -> Option<ManuallyDrop<View>> {
        let word = self.0.get();
        (word & VIEW != 0).then(|| {
            let ptr = std::ptr::with_exposed_provenance(word & !(FLAGS | VIEW));
            // SAFETY: attach_utf8 transfers this raw ThinArc into this word.
            // detach_utf8 alone releases it.
            ManuallyDrop::new(unsafe { View::from_raw(ptr) })
        })
    }

    #[inline]
    pub(super) fn flags(&self) -> usize {
        self.0.get() & FLAGS
    }

    #[inline]
    pub(super) fn set_flags(&self, flags: usize) {
        self.0.set((self.0.get() & !FLAGS) | (flags & FLAGS));
    }

    #[inline]
    fn count_after(&self, delta: i8) -> usize {
        let view = self.view();
        let count = view
            .as_ref()
            .map_or(&self.0, |v| &v.header.header.weak_count);
        if delta != 0 {
            count.set(
                count
                    .get()
                    .checked_add_signed(isize::from(delta) * WEAK_UNIT as isize)
                    .unwrap_or_else(|| std::process::abort()),
            );
        }
        count.get() / WEAK_UNIT
    }

    #[inline]
    pub(super) fn is_unique(&self) -> bool {
        self.count_after(0) == 1
    }

    #[inline]
    pub(super) fn acquire(&self) {
        self.count_after(1);
    }

    #[inline]
    pub(super) fn release(&self) -> usize {
        let remaining = self.count_after(-1);
        debug_assert!(
            remaining != 0 || self.0.get() == 0,
            "metadata outlived its owner"
        );
        remaining
    }

    #[inline]
    pub(super) fn detach_utf8(&self) {
        if let Some(view) = self.view() {
            self.0
                .set(view.header.header.weak_count.get() | self.flags());
            recycle(ManuallyDrop::into_inner(view));
        }
    }
}

impl Shared<Str> {
    /// Valid as long as the caller retains this strong owner.
    #[inline]
    pub(crate) fn extension_view(&self) -> Result<*const Utf8View, AllocError> {
        // SAFETY: this owner roots the allocation.
        let weak = &unsafe { self.0.as_ref() }.weak;
        if let Some(view) = weak.view() {
            Ok(&view.header.header as *const _)
        } else {
            self.attach_utf8(weak)
        }
    }

    #[cold]
    fn attach_utf8(&self, weak: &Observers) -> Result<*const Utf8View, AllocError> {
        let desc = Utf8View {
            span: Utf8Span {
                data: Cell::new(std::ptr::null()),
                len: self.len() as isize,
            },
            owner: Self::as_ptr(self),
            weak_count: Cell::new(0),
        };
        let n = self.len() + 1;
        let spare = if n <= MAX_SPARE {
            SPARE.try_with(Cell::take).unwrap_or_default()
        } else {
            None
        };
        let mut buffer = match spare {
            Some(mut buffer) if buffer.slice.len() >= n => {
                buffer.header.header = desc;
                buffer
            }
            _ => UniqueArc::try_from_header_and_uninit_slice(HeaderWithLength::new(desc, n), n)
                .map_err(|_| AllocError)?,
        };
        buffer.slice[..self.len()].write_copy_of_slice(self.as_bytes());
        buffer.slice[self.len()].write(0);
        let view = Arc::into_thin(buffer.shareable());
        let header = &view.header.header;
        header.span.data.set(view.slice.as_ptr().cast());
        header.weak_count.set(weak.0.get() & !FLAGS);
        let result = std::ptr::from_ref(header);
        weak.0
            .set(view.into_raw().expose_provenance() | VIEW | weak.flags());
        Ok(result)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::string_cache::table_hash;

    fn c_bytes(owner: &Shared<Str>) -> &[u8] {
        // SAFETY: the borrowed owner keeps its view live and immutable.
        unsafe {
            let span = &(*owner.extension_view().unwrap()).span;
            std::slice::from_raw_parts(span.data.get().cast(), span.len as usize + 1)
        }
    }

    #[test]
    fn attaching_a_view_preserves_observers_and_flags() {
        let mut owner = Shared::new(Str::new("x".repeat(80)));
        let before = Shared::downgrade(&owner);
        owner.mark_ascii();
        assert_eq!(table_hash(&owner, |_| 42), 42);
        let view = owner.extension_view().unwrap();
        let after = before.clone();
        drop(before);
        assert!(Shared::get_mut(&mut owner).is_none());
        let alias = after.upgrade().unwrap();
        drop(owner);
        assert_eq!(alias.extension_view().unwrap(), view);
        assert!(alias.known_ascii());
        assert_eq!(table_hash(&alias, |_| unreachable!()), 42);
        assert_eq!(Shared::try_unwrap(alias).unwrap(), "x".repeat(80));
        assert!(after.upgrade().is_none());
    }

    #[test]
    fn append_and_same_length_replacement_both_retire_the_view() {
        let mut owner = Shared::new(Str::new("ok"));
        assert_eq!(c_bytes(&owner), b"ok\0");
        owner.mark_ascii();
        Shared::get_mut_for_append(&mut owner)
            .unwrap()
            .push_str("\0λ");
        assert!(!owner.known_ascii());
        assert_eq!(c_bytes(&owner), "ok\0λ\0".as_bytes());
        *Shared::get_mut(&mut owner).unwrap() = Str::new("other");
        assert_eq!(c_bytes(&owner), b"other\0");
        *Shared::get_mut(&mut owner).unwrap() = Str::new("");
        assert_eq!(c_bytes(&owner), b"\0");
    }
}
