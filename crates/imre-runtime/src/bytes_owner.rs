//! Native bytes handles point at the Vec. A terminated view, when requested,
//! belongs to that same allocation for as long as any Python or C owner lives.
use super::Bytes;
use allocator_api2::{alloc::AllocError, boxed::Box};
use std::ops::Deref;
use std::ptr;
use std::sync::atomic::{AtomicPtr, Ordering};
use triomphe::{Arc, ArcBorrow};

#[derive(Debug)]
#[repr(C)]
struct Storage {
    bytes: Bytes,
    // Null, an owned len+1 boxed slice, or our own terminated Vec's pointer.
    view: AtomicPtr<u8>,
}

const _: () = assert!(size_of::<Storage>() == 32 && align_of::<Storage>() == 8);

impl Storage {
    fn new(bytes: Bytes) -> Self {
        Self {
            bytes,
            view: AtomicPtr::default(),
        }
    }

    #[cold]
    fn terminate(&self) -> Result<*mut u8, AllocError> {
        let n = self.bytes.len();
        let mut buffer = Box::<[u8]>::try_new_uninit_slice(n + 1)?;
        buffer[..n].write_copy_of_slice(&self.bytes);
        buffer[n].write(0);
        // SAFETY: both the content and terminator are initialized.
        let raw = Box::into_raw(unsafe { buffer.assume_init() });
        let data = raw.cast::<u8>();
        match self
            .view
            .compare_exchange(ptr::null_mut(), data, Ordering::AcqRel, Ordering::Acquire)
        {
            Ok(_) => Ok(data),
            Err(published) => {
                // SAFETY: this thread still owns its unpublished buffer.
                drop(unsafe { Box::from_raw(raw) });
                Ok(published)
            }
        }
    }

    // Only final release or exclusive mutation can invalidate a view.
    fn reset(&mut self) {
        let view = std::mem::take(self.view.get_mut());
        if !view.is_null() && (self.bytes.capacity() == 0 || view != self.bytes.as_mut_ptr()) {
            let raw = ptr::slice_from_raw_parts_mut(view, self.bytes.len() + 1);
            // SAFETY: this is the slice published in terminate. Its original
            // length is still known because all mutation starts with reset.
            drop(unsafe { Box::from_raw(raw) });
        }
    }
}
impl Drop for Storage {
    fn drop(&mut self) {
        self.reset();
    }
}

#[derive(Clone, Debug)]
pub(crate) struct BytesOwner(Arc<Storage>);

impl BytesOwner {
    pub(crate) fn new(bytes: Bytes) -> Self {
        Self(Arc::new(Storage::new(bytes)))
    }

    fn try_storage(storage: Storage) -> Result<Self, AllocError> {
        Arc::try_new(storage).map(Self).map_err(|_| AllocError)
    }

    pub(crate) fn try_new(bytes: Bytes) -> Result<Self, AllocError> {
        Self::try_storage(Storage::new(bytes))
    }

    /// A C constructor may fill these bytes through this pointer before
    /// publication. Capture the writable pointer from the exclusive Vec.
    pub(crate) fn for_c(mut bytes: Bytes) -> Result<Self, AllocError> {
        bytes.try_reserve_exact(1).map_err(|_| AllocError)?;
        bytes.spare_capacity_mut()[0].write(0);
        let view = AtomicPtr::new(bytes.as_mut_ptr());
        Self::try_storage(Storage { bytes, view })
    }

    /// The caller must root the native bytes object throughout access.
    pub(crate) unsafe fn c_buffer(bytes: *const Bytes) -> Result<*mut u8, AllocError> {
        // SAFETY: opaque handles point at the beginning of Storage.
        let storage = unsafe { &*bytes.cast::<Storage>() };
        let view = storage.view.load(Ordering::Acquire);
        if view.is_null() {
            storage.terminate()
        } else {
            Ok(view)
        }
    }

    pub(crate) fn as_ptr(&self) -> *const Bytes {
        self.0.as_ptr().cast()
    }

    pub(crate) fn into_raw(this: Self) -> *const Bytes {
        Arc::into_raw(this.0).cast()
    }

    pub(crate) unsafe fn from_raw(ptr: *const Bytes) -> Self {
        // SAFETY: caller transfers one strong reference to the Storage.
        Self(unsafe { Arc::from_raw(ptr.cast()) })
    }

    pub(crate) unsafe fn acquire(ptr: *const Bytes) -> Self {
        // SAFETY: caller roots a Storage for the duration of the increment.
        Self(unsafe { ArcBorrow::from_ptr(ptr.cast::<Storage>()) }.clone_arc())
    }

    pub(crate) fn get_mut(this: &mut Self) -> Option<&mut Bytes> {
        let storage = Arc::get_mut(&mut this.0)?;
        storage.reset();
        Some(&mut storage.bytes)
    }

    pub(crate) fn unwrap_or_clone(mut this: Self) -> Bytes {
        if let Some(bytes) = Self::get_mut(&mut this) {
            std::mem::take(bytes)
        } else {
            this.to_vec()
        }
    }

    #[cfg(test)]
    pub(crate) fn strong_count(this: &Self) -> usize {
        Arc::strong_count(&this.0)
    }

    pub(crate) fn ptr_eq(a: &Self, b: &Self) -> bool {
        Arc::ptr_eq(&a.0, &b.0)
    }
}

impl Deref for BytesOwner {
    type Target = Bytes;
    fn deref(&self) -> &Bytes {
        &self.0.bytes
    }
}
impl AsRef<Bytes> for BytesOwner {
    fn as_ref(&self) -> &Bytes {
        &self.0.bytes
    }
}
impl Default for BytesOwner {
    fn default() -> Self {
        Self::new(Vec::new())
    }
}

impl PartialEq for BytesOwner {
    fn eq(&self, other: &Self) -> bool {
        Self::ptr_eq(self, other) || self.as_ref() == other.as_ref()
    }
}

impl Eq for BytesOwner {}

impl std::hash::Hash for BytesOwner {
    fn hash<H: std::hash::Hasher>(&self, state: &mut H) {
        self.as_ref().hash(state);
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn span(root: &BytesOwner) -> &[u8] {
        // SAFETY: the rooted buffer includes one trailing NUL.
        unsafe {
            let ptr = BytesOwner::c_buffer(root.as_ptr()).unwrap();
            std::slice::from_raw_parts(ptr, root.len() + 1)
        }
    }

    #[test]
    fn bytes_io_requires_exclusive_storage_and_invalidates_its_terminated_view() {
        for mut root in [BytesOwner::default(), BytesOwner::for_c(vec![]).unwrap()] {
            let snapshot = root.clone();
            assert_eq!(span(&snapshot), b"\0");
            assert!(BytesOwner::get_mut(&mut root).is_none());
            drop(snapshot);
            *BytesOwner::get_mut(&mut root).unwrap() = vec![0, 255];
            assert_eq!(span(&root), b"\0\xff\0");
            assert_eq!(BytesOwner::unwrap_or_clone(root), [0, 255]);
        }
    }

    #[test]
    fn simultaneous_c_exposures_share_one_buffer() {
        let root = BytesOwner::new(vec![255; 1024]);
        let start = std::sync::Barrier::new(8);
        std::thread::scope(|scope| {
            let threads: Vec<_> = (0..8)
                .map(|_| {
                    scope.spawn(|| {
                        start.wait();
                        span(&root).as_ptr().addr()
                    })
                })
                .collect();
            for thread in threads {
                assert_eq!(thread.join().unwrap(), span(&root).as_ptr().addr());
            }
        });
        assert!(span(&root).ends_with(b"\xff\0"));
    }
}
