//! Native process and installation information exposed by Python's system modules.

use std::io;

/// Read a POSIX configuration string, where zero with errno clear means undefined.
pub(crate) fn confstr_bytes(key: libc::c_int) -> io::Result<Option<Vec<u8>>> {
    let mut small = [0; 255];
    let mut large = Vec::new();
    let mut buffer: &mut [u8] = &mut small;
    let size = loop {
        // SAFETY: errno is thread-local and confstr borrows the writable buffer
        // only until return. Its length includes the terminating NUL.
        let len = unsafe {
            #[cfg(target_os = "linux")]
            {
                *libc::__errno_location() = 0;
            }
            #[cfg(target_os = "macos")]
            {
                *libc::__error() = 0;
            }
            libc::confstr(key, buffer.as_mut_ptr().cast(), buffer.len())
        };
        if len == 0 {
            let error = io::Error::last_os_error();
            return if error.raw_os_error() == Some(0) {
                Ok(None)
            } else {
                Err(error)
            };
        }
        if len <= buffer.len() {
            break len - 1;
        }
        large
            .try_reserve_exact(len - large.len())
            .map_err(|_| io::ErrorKind::OutOfMemory)?;
        large.resize(len, 0);
        buffer = &mut large;
    };
    if large.is_empty() {
        large
            .try_reserve_exact(size)
            .map_err(|_| io::ErrorKind::OutOfMemory)?;
        large.extend_from_slice(&small[..size]);
    } else {
        large.truncate(size);
    }
    Ok(Some(large))
}
