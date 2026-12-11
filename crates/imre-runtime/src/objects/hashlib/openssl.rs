//! The optional system OpenSSL 3 provider. Executables without libcrypto can
//! still use the bundled digest implementations.
use std::ffi::{CStr, c_char, c_int, c_ulong, c_void};
use std::ptr::{self, NonNull};
use std::sync::OnceLock;

use super::{Error, Kind, Result};

type Fetch = unsafe extern "C" fn(*mut c_void, *const c_char, *const c_char) -> *mut c_void;
type Free = unsafe extern "C" fn(*mut c_void);
type Size = unsafe extern "C" fn(*const c_void) -> c_int;
type PeekError = unsafe extern "C" fn() -> c_ulong;
type ClearErrors = unsafe extern "C" fn();
type ErrorString = unsafe extern "C" fn(c_ulong) -> *const c_char;

#[cfg(unix)]
macro_rules! symbol {
    ($handle:expr, $name:expr, $signature:ty) => {{
        // SAFETY: the candidate library is live and the symbol name is terminated.
        let address = unsafe { libc::dlsym($handle.as_ptr(), $name.as_ptr()) };
        NonNull::new(address).map(|p| {
            // SAFETY: each name is paired with its declared OpenSSL 3 function signature.
            unsafe { std::mem::transmute::<*mut c_void, $signature>(p.as_ptr()) }
        })
    }};
}

mod stream;
pub(crate) use stream::Stream;

pub(crate) struct Provider {
    fetch: Fetch,
    free: Free,
    size: Size,
    peek: PeekError,
    clear: ClearErrors,
    library: ErrorString,
    reason: ErrorString,
    stream: stream::Functions,
}

pub(crate) fn provider() -> Option<&'static Provider> {
    static PROVIDER: OnceLock<Option<Provider>> = OnceLock::new();
    PROVIDER.get_or_init(Provider::load).as_ref()
}

impl Provider {
    fn load() -> Option<Self> {
        #[cfg(target_os = "linux")]
        let name = c"libcrypto.so.3";
        #[cfg(target_os = "macos")]
        let name = c"libcrypto.3.dylib";
        #[cfg(not(any(target_os = "linux", target_os = "macos")))]
        return None;
        #[cfg(any(target_os = "linux", target_os = "macos"))]
        {
            // SAFETY: dlopen receives a terminated soname and valid loader flags.
            let handle = NonNull::new(unsafe {
                libc::dlopen(name.as_ptr(), libc::RTLD_NOW | libc::RTLD_LOCAL)
            })?;
            let result = Self::functions(handle);
            // A successful process-wide provider retains its loader reference for
            // the lifetime of all cached function pointers and fetched digests.
            if result.is_none() {
                // SAFETY: no function pointers from this handle were published.
                unsafe { libc::dlclose(handle.as_ptr()) };
            }
            result
        }
    }

    #[cfg(unix)]
    fn functions(handle: NonNull<c_void>) -> Option<Self> {
        Some(Self {
            fetch: symbol!(handle, c"EVP_MD_fetch", Fetch)?,
            free: symbol!(handle, c"EVP_MD_free", Free)?,
            size: symbol!(handle, c"EVP_MD_get_size", Size)?,
            peek: symbol!(handle, c"ERR_peek_last_error", PeekError)?,
            clear: symbol!(handle, c"ERR_clear_error", ClearErrors)?,
            library: symbol!(handle, c"ERR_lib_error_string", ErrorString)?,
            reason: symbol!(handle, c"ERR_reason_error_string", ErrorString)?,
            stream: stream::Functions::load(handle)?,
        })
    }

    pub(super) fn md5(&'static self, used: bool) -> Result<Digest> {
        let properties = if used { ptr::null() } else { c"-fips".as_ptr() };
        // SAFETY: the default context is requested and the strings remain valid
        // throughout the call. A nonnull return owns one EVP_MD reference.
        let md = NonNull::new(unsafe {
            (self.clear)();
            (self.fetch)(ptr::null_mut(), c"md5".as_ptr(), properties)
        })
        .ok_or_else(|| self.error("unsupported hash type md5"))?;
        Ok(Digest { provider: self, md })
    }

    fn error(&self, fallback: &str) -> Error {
        // SAFETY: these functions read the calling thread's OpenSSL error queue;
        // library and reason strings are owned by the loaded library.
        unsafe {
            let code = (self.peek)();
            (self.clear)();
            if code != 0 {
                let reason = (self.reason)(code);
                if !reason.is_null() {
                    let reason = CStr::from_ptr(reason).to_string_lossy();
                    let library = (self.library)(code);
                    if !library.is_null() {
                        let library = CStr::from_ptr(library).to_string_lossy();
                        return Error::new(Kind::ValueError, format!("[{library}] {reason}"));
                    }
                    return Error::new(Kind::ValueError, reason.as_ref());
                }
            }
        }
        Error::new(Kind::ValueError, fallback)
    }
}

pub(crate) struct Digest {
    provider: &'static Provider,
    md: NonNull<c_void>,
}

impl Drop for Digest {
    fn drop(&mut self) {
        // SAFETY: this is the reference returned by EVP_MD_fetch.
        unsafe { (self.provider.free)(self.md.as_ptr()) };
    }
}

impl Digest {
    pub(crate) fn size(&self) -> i32 {
        // SAFETY: the digest is owned by self through the call.
        unsafe { (self.provider.size)(self.md.as_ptr()) }
    }
}
