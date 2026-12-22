//! Opaque, single-threaded Python.h references. Tagged native values preserve
//! list identity and allow PyList_GetItem to borrow the actual stored integer.

use super::{ModuleDef, Py, extensions_error};
use crate::objects::records::{imre_record_release, imre_record_retain};
use crate::shared::Utf8View;
use crate::{
    Bytes, BytesOwner, Error, Int, Kind, List, StrOwner, imre_int_release, imre_int_retain,
    imre_list_release, imre_list_retain,
};
use num_bigint::BigInt;
use smallvec::SmallVec;
use std::cell::{Cell, RefCell};
use std::collections::HashMap;
use std::rc::{Rc, Weak};

const BYTES: usize = 2;
const TEXT: usize = 8;
const TEXT_MASK: usize = MASK | TEXT;
const LIST: usize = 4;
const BIG_INT: usize = 6;
const MASK: usize = 7;
const _: () = assert!(
    align_of::<BigInt>() >= 8
        && align_of::<List>() >= 8
        && align_of::<Utf8View>() >= 16
        && align_of::<Boxed>() >= 16
        && align_of::<Bytes>() >= 8
);

#[repr(align(16))]
pub(super) enum Boxed {
    Module(*const ModuleDef),
    Tuple(SmallVec<[Owned; 2]>),
    IntCallback(*const usize),
}

thread_local! {
    // Aliases to an existing callable must compare equal as PyObject pointers
    // while C owns it. Weak interning never prolongs the receiver's lifetime.
    static CALLBACKS: RefCell<HashMap<usize, Weak<Boxed>>> = RefCell::default();
    static EMPTY_TUPLE: Cell<Option<Rc<Boxed>>> = const { Cell::new(None) };
}

/// The compiler supplies one kind and one matching rooted word per argument.
pub(super) unsafe fn argument_tuple(
    kinds: *const u8,
    words: *const usize,
    argc: usize,
) -> Option<Rc<Boxed>> {
    let mut tuple = EMPTY_TUPLE
        .take()
        .unwrap_or_else(|| Rc::new(Boxed::Tuple(SmallVec::new())));
    let Some(Boxed::Tuple(items)) = Rc::get_mut(&mut tuple) else {
        unreachable!("only unique empty argument tuples enter the cache");
    };
    items.reserve(argc);
    for i in 0..argc {
        // SAFETY: both arrays have argc entries. Take one reference
        // per native argument in case C retains the tuple.
        unsafe {
            items.push(CallArg::from_native(*kinds.add(i), *words.add(i))?.into_owned());
        }
    }
    Some(tuple)
}

/// A tuple retained or returned by C keeps its original arguments and identity.
pub(super) fn release_arguments(mut tuple: Rc<Boxed>) {
    if let Some(Boxed::Tuple(values)) = Rc::get_mut(&mut tuple) {
        // Release all values and any spilled argument buffer before caching
        // an empty allocation. Drops may reenter; no TLS borrow spans them.
        if values.spilled() {
            *values = SmallVec::new();
        } else {
            values.clear();
        }
        drop(EMPTY_TUPLE.replace(Some(tuple)));
    }
}

pub(super) fn clear_argument_caches() {
    drop(EMPTY_TUPLE.take());
}

impl Drop for Boxed {
    fn drop(&mut self) {
        match self {
            Self::IntCallback(record) => {
                let _ = CALLBACKS.try_with(|cache| cache.borrow_mut().remove(&(*record as usize)));
                // SAFETY: this handle owns one callable record reference.
                unsafe { imre_record_release(*record) };
            }
            Self::Module(def) => {
                // SAFETY: C keeps its module definition and function pointers
                // alive until shutdown. Only the final owning reference gets here.
                if let Some(free) = unsafe { (**def).free } {
                    // SAFETY: the C hook receives its still-live module pointer.
                    unsafe { super::free_module(free, std::ptr::from_mut(self).cast()) };
                }
            }
            Self::Tuple(_) => {}
        }
    }
}

#[repr(transparent)]
pub(super) struct Owned(Py);

// The native str | bytes union tags bytes in the pointer's low bit.
fn unpack(kind: u8, word: usize) -> (u8, usize) {
    if kind == 6 {
        (if word & 1 == 0 { 5 } else { 2 }, word & !1)
    } else {
        (kind, word)
    }
}

impl Owned {
    #[inline(never)]
    unsafe fn callback(word: usize) -> Self {
        let object = CALLBACKS.with_borrow_mut(|cache| {
            if let Some(existing) = cache.get(&word).and_then(Weak::upgrade) {
                return existing;
            }
            // SAFETY: the exact callable word points to a rooted native record.
            unsafe { imre_record_retain(word as *const usize) };
            let object = Rc::new(Boxed::IntCallback(word as *const usize));
            cache.insert(word, Rc::downgrade(&object));
            object
        });
        Self(Py(Rc::into_raw(object).cast_mut().cast()))
    }

    pub(super) fn new(object: Boxed) -> Self {
        Self(Py(Rc::into_raw(Rc::new(object)).cast_mut().cast()))
    }

    pub(super) fn integer(value: Int) -> Self {
        Self(Py::integer(value.into_raw()))
    }

    pub(super) fn try_bytes(value: Bytes) -> Option<Self> {
        let root = BytesOwner::for_c(value).ok()?;
        Some(Self(Py::bits(BytesOwner::into_raw(root) as usize | BYTES)))
    }

    pub(super) fn as_py(&self) -> Py {
        self.0
    }

    /// Transfers a reference returned by an extension to Rust cleanup.
    pub(super) unsafe fn take(value: Py) -> Self {
        Self(value)
    }

    pub(super) fn into_py(self) -> Py {
        std::mem::ManuallyDrop::new(self).0
    }

    /// Returns an independently owned value in the calling module's native ABI.
    pub(super) fn into_native(self, kind: u32) -> Option<usize> {
        let value = self.0;
        // SAFETY: self roots this particular handle throughout inspection/acquisition.
        unsafe {
            match kind {
                0 if value == Py::NONE => Some(0),
                1 if let Some(word) = value.int_word() => {
                    std::mem::forget(self);
                    Some(word)
                }
                2 | 6 if let Some(bytes) = value.bytes() => {
                    std::mem::forget(self);
                    Some(bytes as usize | usize::from(kind == 6))
                }
                5 | 6 if let Some(view) = value.text() => {
                    let ptr = (*view).owner;
                    std::mem::forget(self);
                    Some(ptr as usize)
                }
                3 if let Some(list) = value.list() => {
                    std::mem::forget(self);
                    Some(list as usize)
                }
                4 if let Some(Boxed::IntCallback(record)) = value.boxed() => {
                    imre_record_retain(*record);
                    Some(*record as usize)
                }
                _ => extensions_error(
                    Kind::TypeError,
                    "extension result does not match its declared type",
                    None,
                ),
            }
        }
    }
}

/// A vector argument can borrow a native value or materialize a C handle.
/// A retaining METH_VARARGS tuple also takes ownership of native values.
pub(super) enum CallArg {
    Borrowed(Py),
    Temporary(Owned),
}

impl CallArg {
    /// Acquire the argument before its native root goes away.
    unsafe fn into_owned(self) -> Owned {
        match self {
            Self::Temporary(value) => value,
            Self::Borrowed(value) => {
                // SAFETY: value still borrows a live native root.
                unsafe { value.retain() };
                Owned(value)
            }
        }
    }

    unsafe fn text(word: usize) -> Option<Py> {
        // SAFETY: the caller supplies a rooted string.
        let owner = std::mem::ManuallyDrop::new(unsafe { StrOwner::from_raw(word as *const _) });
        let Ok(view) = owner.extension_view() else {
            return Error::memory_error().returning(None);
        };
        let ptr = view.map_addr(|addr| addr | TEXT);
        Some(Py(ptr.cast_mut().cast()))
    }

    /// The compiler supplies a live word of the indicated exact native type.
    #[inline]
    pub(super) unsafe fn from_native(kind: u8, word: usize) -> Option<Self> {
        let (kind, word) = unpack(kind, word);
        let value = match kind {
            0 => Py::NONE,
            1 => Py::integer(word),
            2 => Py::bits(word | BYTES),
            // SAFETY: kind 5 carries one live native string.
            5 => unsafe { Self::text(word)? },
            3 => Py::bits(word | LIST),
            4 => {
                // SAFETY: kind 4 carries a rooted callable record.
                return Some(Self::Temporary(unsafe { Owned::callback(word) }));
            }
            _ => {
                return extensions_error(
                    Kind::SystemError,
                    "invalid extension parameter type",
                    None,
                );
            }
        };
        Some(Self::Borrowed(value))
    }
}

impl Clone for Owned {
    fn clone(&self) -> Self {
        // SAFETY: self owns the source reference.
        unsafe { self.0.retain() };
        Self(self.0)
    }
}

impl Drop for Owned {
    fn drop(&mut self) {
        // SAFETY: exactly one owned reference is being consumed.
        unsafe { self.0.release() }
    }
}

impl Py {
    // A bytes tag with a null payload denotes None.
    pub(super) const NONE: Self = Self(std::ptr::without_provenance_mut(BYTES));

    pub(super) fn bits(word: usize) -> Self {
        Self(std::ptr::with_exposed_provenance_mut(word))
    }

    pub(super) fn integer(word: usize) -> Self {
        Self::bits(if word & 1 == 1 { word } else { word | BIG_INT })
    }

    pub(super) fn int_word(self) -> Option<usize> {
        let word = self.0.addr();
        if word & 1 == 1 {
            Some(word)
        } else if word & MASK == BIG_INT {
            Some(word & !MASK)
        } else {
            None
        }
    }

    pub(super) fn bytes(self) -> Option<*const Bytes> {
        (self != Self::NONE && self.0.addr() & MASK == BYTES)
            .then(|| self.0.map_addr(|a| a & !MASK).cast_const().cast())
    }

    pub(super) fn text(self) -> Option<*const Utf8View> {
        (self.0.addr() & TEXT_MASK == TEXT).then(|| {
            self.0
                .map_addr(|address| address & !TEXT_MASK)
                .cast_const()
                .cast()
        })
    }

    pub(super) fn list(self) -> Option<*const List> {
        (self.0.addr() & MASK == LIST).then(|| {
            self.0
                .map_addr(|address| address & !MASK)
                .cast_const()
                .cast()
        })
    }

    /// Caller roots this opaque PyObject for the entire returned reference.
    pub(super) unsafe fn boxed<'a>(self) -> Option<&'a Boxed> {
        if self.0.is_null() || self.0.addr() & TEXT_MASK != 0 || self.exception_kind().is_some() {
            return None;
        }
        // SAFETY: all remaining valid untagged pointers are Rc<Boxed> payloads.
        Some(unsafe { &*self.0.cast::<Boxed>() })
    }

    pub(super) unsafe fn retain(self) {
        if let Some(word) = self.int_word() {
            // SAFETY: the caller roots the integer through this acquisition.
            unsafe { imre_int_retain(word) };
        } else if let Some(bytes) = self.bytes() {
            // SAFETY: C roots a native bytes reference.
            unsafe { crate::retain_bytes(bytes) };
        } else if let Some(view) = self.text() {
            // SAFETY: one existing C owner roots both allocations.
            unsafe {
                crate::imre_str_retain((*view).owner);
            }
        } else if let Some(list) = self.list() {
            // SAFETY: this tag carries the original list, with no copied backing storage.
            unsafe { imre_list_retain(list) };
        } else if !self.0.is_null() && self != Self::NONE && self.exception_kind().is_none() {
            // SAFETY: all remaining valid handles are independently counted boxed objects.
            unsafe { Rc::increment_strong_count(self.0.cast::<Boxed>()) };
        }
    }

    pub(super) unsafe fn release(self) {
        if let Some(word) = self.int_word() {
            // SAFETY: the caller transfers one integer reference.
            unsafe { imre_int_release(word) };
        } else if let Some(bytes) = self.bytes() {
            // SAFETY: C transfers a native bytes reference.
            unsafe { crate::release_bytes(bytes) };
        } else if let Some(view) = self.text() {
            // SAFETY: C transfers the native count that roots the view.
            unsafe {
                crate::imre_str_release((*view).owner);
            }
        } else if let Some(list) = self.list() {
            // SAFETY: the caller transfers a reference to this exact native list.
            unsafe { imre_list_release(list) };
        } else if !self.0.is_null() && self != Self::NONE && self.exception_kind().is_none() {
            // SAFETY: the caller transfers one boxed-object reference.
            unsafe { Rc::decrement_strong_count(self.0.cast::<Boxed>()) };
        }
    }
}
