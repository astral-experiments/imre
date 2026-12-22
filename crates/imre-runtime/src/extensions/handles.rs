//! Opaque, single-threaded Python.h references. Tagged native values preserve
//! list identity and allow PyList_GetItem to borrow the actual stored integer.

use super::{ModuleDef, Py, extensions_error};
use crate::objects::numeric::{self, NumericKind};
use crate::objects::records::{imre_record_release, imre_record_retain};
use crate::objects::{Object, imre_object_release, imre_object_retain};
use crate::{
    Bytes, BytesOwner, Int, Kind, List, Str, imre_int_release, imre_int_retain, imre_list_release,
    imre_list_retain,
};
use num_bigint::BigInt;
use smallvec::SmallVec;
use std::cell::{Cell, RefCell};
use std::collections::HashMap;
use std::rc::{Rc, Weak};

const BYTES: usize = 2;
const TEXT: usize = 8;
const BOX_MASK: usize = MASK | TEXT;
const NUMERIC: usize = 12;
const LIST: usize = 4;
const BIG_INT: usize = 6;
const MASK: usize = 7;
const _: () = assert!(
    align_of::<BigInt>() >= 8
        && align_of::<List>() >= 8
        && align_of::<Bytes>() >= 8
        && align_of::<Boxed>() >= 16
);

#[repr(align(16))]
pub(super) enum Boxed {
    Module(*const ModuleDef),
    Tuple(TupleItems),
    IntCallback(*const usize),
}

type TupleSlot = Cell<Option<Rc<Boxed>>>;
const ARITY_CLASSES: usize = u32::BITS as usize;

// Share the inline tuple for 0–2 arguments, then group by backing capacity
// (4, 8, 16, …). C can retain a tuple, so a short call must never inherit
// a much wider call's spare storage.
fn arity_class(argc: u32) -> usize {
    (argc.max(2) - 1).ilog2() as usize
}

thread_local! {
    // Aliases to an existing callable must compare equal as PyObject pointers
    // while C owns it. Weak interning never prolongs the receiver's lifetime.
    static CALLBACKS: RefCell<HashMap<usize, Weak<Boxed>>> = RefCell::default();
    static EMPTY_TUPLES: [TupleSlot; ARITY_CLASSES] =
        const { [const { Cell::new(None) }; ARITY_CLASSES] };
}

#[derive(Default)]
pub(super) struct TupleItems(SmallVec<[Py; 2]>);

impl TupleItems {
    pub(super) fn as_slice(&self) -> &[Py] {
        &self.0
    }
}

impl Drop for TupleItems {
    fn drop(&mut self) {
        for &item in &self.0 {
            // SAFETY: CallArguments clears borrowed items or acquires
            // independent references before the final Rc can be dropped.
            unsafe { item.release() }
        }
    }
}

struct CallArguments<'a> {
    tuple: Option<Rc<Boxed>>,
    slot: &'a TupleSlot,
}

impl Drop for CallArguments<'_> {
    fn drop(&mut self) {
        let mut tuple = self.tuple.take().unwrap();
        if let Some(Boxed::Tuple(items)) = Rc::get_mut(&mut tuple) {
            items.0.clear();
            self.slot.set(Some(tuple));
        } else if let Boxed::Tuple(items) = &*tuple {
            // The extension kept this tuple. Give it its own references
            // before control returns to the native caller.
            for &item in items.as_slice() {
                // SAFETY: the native caller still roots the original handles.
                unsafe { item.retain() }
            }
        }
    }
}

/// Caller roots all argc handles until the function returns, including
/// through reentry. Only a tuple that outlives the call needs to own them.
pub(super) unsafe fn with_arguments<T>(
    args: *const Py,
    argc: u32,
    call: impl FnOnce(Py) -> T,
) -> T {
    EMPTY_TUPLES.with(|slots| {
        let slot = &slots[arity_class(argc)];
        let tuple = slot
            .take()
            .unwrap_or_else(|| Rc::new(Boxed::Tuple(TupleItems::default())));
        let mut guard = CallArguments {
            tuple: Some(tuple),
            slot,
        };
        let tuple = guard.tuple.as_mut().unwrap();
        let Some(Boxed::Tuple(items)) = Rc::get_mut(tuple) else {
            unreachable!("expected an unshared, empty tuple")
        };
        if argc != 0 {
            // SAFETY: the compiler supplied argc rooted handles.
            items
                .0
                .extend_from_slice(unsafe { std::slice::from_raw_parts(args, argc as usize) });
        }
        call(Py(Rc::as_ptr(tuple).cast_mut().cast()))
    })
}

pub(super) fn clear_argument_caches() {
    EMPTY_TUPLES.with(|slots| {
        for slot in slots {
            slot.set(None);
        }
    });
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

/// The caller supplies a rooted native callable. Only callbacks need an
/// owned C handle. Generated code drops that handle on both return paths.
#[unsafe(no_mangle)]
unsafe extern "C" fn imre_extension_callback(word: usize) -> Py {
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
    Py(Rc::into_raw(object).cast_mut().cast())
}

impl Owned {
    pub(super) fn new(object: Boxed) -> Self {
        Self(Py(Rc::into_raw(Rc::new(object)).cast_mut().cast()))
    }

    pub(super) fn integer(value: Int) -> Self {
        Self(Py::integer(value.into_raw()))
    }

    pub(super) fn try_bytes(value: Vec<u8>) -> Option<Self> {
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
                5 | 6 if let Some(text) = value.text() => {
                    std::mem::forget(self);
                    Some(text as usize)
                }
                3 if let Some(list) = value.list() => {
                    std::mem::forget(self);
                    Some(list as usize)
                }
                4 if let Some(Boxed::IntCallback(record)) = value.boxed() => {
                    imre_record_retain(*record);
                    Some(*record as usize)
                }
                7..=9
                    if let Some(object) = value.numeric()
                        && matches!(
                            (kind, numeric::kind(&*object)),
                            (7, Some(NumericKind::Array))
                                | (8, Some(NumericKind::FloatView))
                                | (9, Some(NumericKind::ByteView))
                        ) =>
                {
                    std::mem::forget(self);
                    Some(object as usize)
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

    // SlotAlloc aligns native strings, lists and numeric objects to 16 bytes.
    fn aligned<T>(self, tag: usize) -> Option<*const T> {
        (self.0.addr() & BOX_MASK == tag)
            .then(|| self.0.map_addr(|a| a & !BOX_MASK).cast_const().cast())
    }

    pub(super) fn text(self) -> Option<*const Str> {
        self.aligned(TEXT)
    }

    pub(super) fn list(self) -> Option<*const List> {
        self.aligned(LIST)
    }

    pub(super) fn numeric(self) -> Option<*const Object> {
        self.aligned(NUMERIC)
    }

    /// Caller roots this opaque PyObject for the entire returned reference.
    pub(super) unsafe fn boxed<'a>(self) -> Option<&'a Boxed> {
        if self.0.is_null() || self.0.addr() & BOX_MASK != 0 || self.exception_kind().is_some() {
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
        } else if let Some(text) = self.text() {
            // SAFETY: C roots a native string reference.
            unsafe { crate::imre_str_retain(text) };
        } else if let Some(list) = self.list() {
            // SAFETY: this tag carries the original list, with no copied backing storage.
            unsafe { imre_list_retain(list) };
        } else if let Some(object) = self.numeric() {
            // SAFETY: the caller agrees to keep the numeric object alive during acquisition.
            unsafe { imre_object_retain(object) };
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
        } else if let Some(text) = self.text() {
            // SAFETY: C transfers a native string reference.
            unsafe { crate::imre_str_release(text) };
        } else if let Some(list) = self.list() {
            // SAFETY: the caller transfers a reference to this exact native list.
            unsafe { imre_list_release(list) };
        } else if let Some(object) = self.numeric() {
            // SAFETY: the caller transfers one numeric object reference.
            unsafe { imre_object_release(object) };
        } else if !self.0.is_null() && self != Self::NONE && self.exception_kind().is_none() {
            // SAFETY: the caller transfers one boxed-object reference.
            unsafe { Rc::decrement_strong_count(self.0.cast::<Boxed>()) };
        }
    }
}

#[test]
fn extension_calls_reuse_storage_without_inheriting_oversized_buffers() {
    clear_argument_caches();
    let storage_after_call = |args: &[Py]| {
        let argc = args.len().try_into().unwrap();
        // SAFETY: the slice contains only immortal None handles.
        unsafe { with_arguments(args.as_ptr(), argc, |_| ()) };
        EMPTY_TUPLES.with(|slots| {
            let slot = &slots[arity_class(argc)];
            let tuple = slot.take().unwrap();
            let Boxed::Tuple(items) = &*tuple else {
                unreachable!()
            };
            assert!(items.as_slice().is_empty());
            assert!(items.0.capacity() >= args.len());
            assert!(items.0.capacity() <= args.len().max(2).next_power_of_two());
            let storage = items.0.as_ptr();
            slot.set(Some(tuple));
            storage
        })
    };

    let values = [Py::NONE; 65];
    let call = |n| storage_after_call(&values[..n]);
    let buffers: Vec<_> = (0..=values.len()).map(call).collect();
    for (n, storage) in buffers.into_iter().enumerate().rev() {
        assert_eq!(call(n), storage, "new buffer for {n} arguments");
    }
    clear_argument_caches();
}
