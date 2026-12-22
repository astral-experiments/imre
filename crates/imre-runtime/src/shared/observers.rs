//! A string exposed to C owns a stable, NUL-terminated UTF-8 view. A C
//! reference retains that string. Append, unwrap and destruction can reclaim
//! the view only when no C reference remains, even if weak observers survive.

use super::{FLAGS, Shared};
use crate::Str;
use allocator_api2::{alloc::AllocError, boxed::Box};
use std::cell::Cell;

// The other two low bits record ASCII and cached-string metadata.
const VIEW: usize = FLAGS + 1;
const WEAK_UNIT: usize = VIEW << 1;
const _: () = assert!(align_of::<Utf8View>() >= WEAK_UNIT);

// Python.h reads this prefix. Vec and all reference counts stay private.
#[repr(C)]
struct Utf8Span {
    data: *const std::ffi::c_char,
    len: isize,
}

#[repr(C)]
pub(crate) struct Utf8View {
    span: Utf8Span,
    pub(crate) owner: *const Str,
    terminated: Vec<u8>,
    weak_count: Cell<usize>,
}

thread_local! {
    // Consecutive calls on temporary strings can reuse both allocations.
    static SPARE: Cell<Option<Box<Utf8View>>> = const { Cell::new(None) };
}

#[cold]
fn recycle(mut view: Box<Utf8View>) {
    if view.terminated.capacity() <= 4096 {
        view.owner = std::ptr::null();
        view.terminated.clear();
        let _ = SPARE.try_with(|slot| slot.set(Some(view)));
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
    fn view(&self) -> Option<*mut Utf8View> {
        let word = self.0.get();
        (word & VIEW != 0).then(|| std::ptr::with_exposed_provenance_mut(word & !(FLAGS | VIEW)))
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
        let count = match self.view() {
            // SAFETY: only attach_utf8 installs a pointer, to our owned box.
            // No reference to its counter escapes this operation.
            Some(view) => unsafe { &(*view).weak_count },
            None => &self.0,
        };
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
            // SAFETY: this allocation owns the box. Callers detach it only
            // on exclusive mutation or final release of the native value.
            let view = unsafe { Box::from_raw(view) };
            self.0.set(view.weak_count.get() | self.flags());
            recycle(view);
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
            Ok(view)
        } else {
            self.attach_utf8(weak)
        }
    }

    #[cold]
    fn attach_utf8(&self, weak: &Observers) -> Result<*const Utf8View, AllocError> {
        let mut view = match SPARE.try_with(Cell::take).ok().flatten() {
            Some(spare) => spare,
            None => Box::try_new(Utf8View {
                span: Utf8Span {
                    data: std::ptr::null(),
                    len: 0,
                },
                owner: std::ptr::null(),
                terminated: Vec::new(),
                weak_count: Cell::new(0),
            })?,
        };
        view.owner = Self::as_ptr(self);
        let terminated = &mut view.terminated;
        terminated
            .try_reserve_exact(self.len() + 1)
            .map_err(|_| AllocError)?;
        terminated.extend_from_slice(self.as_bytes());
        terminated.push(0);
        view.span = Utf8Span {
            data: terminated.as_ptr().cast(),
            len: self.len() as isize,
        };
        view.weak_count.set(weak.0.get() & !FLAGS);
        let view = Box::into_raw(view);
        weak.0.set(view.expose_provenance() | VIEW | weak.flags());
        Ok(view)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::string_cache::table_hash;

    fn c_bytes(owner: &Shared<Str>) -> &[u8] {
        // SAFETY: the borrowed owner keeps its view live and immutable.
        unsafe { &(*owner.extension_view().unwrap()).terminated }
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
    }
}
