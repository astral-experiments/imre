//! Tell `imre run` when this image has loaded, so it can unlink its executable.

use std::ffi::CStr;
use std::io::{self, Read, Write};
use std::os::fd::{AsRawFd, FromRawFd, RawFd};
use std::os::unix::net::UnixStream;

const EXEC_PREFIX: &[u8] = b".imre-exec-fd-";

pub(crate) fn wait_for_cleanup(want_original: bool) -> Option<Vec<u8>> {
    #[cfg(target_os = "linux")]
    // SAFETY: AT_EXECFN points to the kernel-provided executable pathname.
    let path = unsafe { libc::getauxval(libc::AT_EXECFN) } as *const libc::c_char;
    #[cfg(target_os = "macos")]
    // SAFETY: dyld image zero is the main executable and remains loaded.
    let path = unsafe { libc::_dyld_get_image_name(0) };
    if path.is_null() {
        return None;
    }
    // SAFETY: the loader owns this NUL-terminated string throughout startup.
    let path = unsafe { CStr::from_ptr(path) }.to_bytes();
    let name = path.rsplit(|&byte| byte == b'/').next().unwrap_or_default();
    let digits = name.strip_prefix(EXEC_PREFIX)?;
    if digits.len() > 10 || !digits.iter().all(u8::is_ascii_digit) {
        return None;
    }
    let fd = std::str::from_utf8(digits).ok()?.parse::<RawFd>().ok()?;
    if fd < 3 {
        return None;
    }

    // A standalone program can have this basename and unrelated inherited
    // descriptors. Peek one byte beyond the longest valid challenge so a
    // longer message sharing its prefix cannot authenticate.
    let mut pid_bytes = [0; size_of::<libc::pid_t>()];
    let expected = name.len() + pid_bytes.len();
    let mut challenge = [0; EXEC_PREFIX.len() + 10 + size_of::<libc::pid_t>() + 1];
    // SAFETY: recv checks the descriptor and writes only into this buffer.
    let received = retry_interrupted(|| unsafe {
        libc::recv(
            fd,
            challenge.as_mut_ptr().cast(),
            challenge.len(),
            libc::MSG_PEEK | libc::MSG_DONTWAIT,
        )
    });
    if received != Some(expected) || &challenge[..name.len()] != name || !is_unix_stream(fd) {
        return None;
    }

    pid_bytes.copy_from_slice(&challenge[name.len()..expected]);
    let pid = libc::pid_t::from_ne_bytes(pid_bytes);
    if pid <= 0 {
        return None;
    }
    // SAFETY: the matching launcher challenge transfers this connected Unix
    // stream to us. Dropping it closes the inherited fd before user code runs.
    let stream = unsafe { UnixStream::from_raw_fd(fd) };
    let result = acknowledge(stream, &mut challenge[..expected], want_original);
    // The socket closed even on error, so a helper writing a long argument
    // vector can always exit. Reap before either entering user code or exiting.
    let reaped = reap_helper(pid);
    match result.and_then(|args| reaped.map(|()| args)) {
        Ok(args) => args,
        Err(error) => {
            // The execing image owns launcher diagnostics and exit status.
            let name = std::env::args_os().next().unwrap_or_default();
            let _ = writeln!(
                io::stderr().lock(),
                "Could not run compiled {}: {error}",
                std::path::Path::new(&name).display()
            );
            std::process::exit(1);
        }
    }
}

fn reap_helper(pid: libc::pid_t) -> io::Result<()> {
    loop {
        let mut status = 0;
        // SAFETY: pid is positive and status is writable.
        if unsafe { libc::waitpid(pid, &mut status, 0) } >= 0 {
            return if status == 0 {
                Ok(())
            } else {
                Err(io::Error::other(
                    "temporary image helper did not exit successfully",
                ))
            };
        }
        let error = io::Error::last_os_error();
        if error.raw_os_error() == Some(libc::ECHILD) {
            return Ok(()); // Automatically reaped with inherited SIGCHLD=SIG_IGN.
        }
        if error.kind() != io::ErrorKind::Interrupted {
            return Err(error);
        }
    }
}

fn acknowledge(
    mut stream: UnixStream,
    challenge: &mut [u8],
    want_original: bool,
) -> io::Result<Option<Vec<u8>>> {
    let fd = stream.as_raw_fd();
    stream.read_exact(challenge)?;
    // SAFETY: the ready byte is readable, the stream owns fd, and NOSIGNAL
    // lets an early launcher exit produce EPIPE without killing the program.
    if retry_interrupted(|| unsafe {
        libc::send(
            fd,
            [if want_original { 2u8 } else { 1 }].as_ptr().cast(),
            1,
            libc::MSG_NOSIGNAL,
        )
    }) != Some(1)
    {
        return Err(io::Error::new(
            io::ErrorKind::BrokenPipe,
            "could not acknowledge the temporary image",
        ));
    }
    // SIGCHLD may be ignored, so waitpid alone cannot convey cleanup errors.
    let mut bytes = [0; size_of::<libc::c_int>()];
    stream.read_exact(&mut bytes)?;
    let errno = libc::c_int::from_ne_bytes(bytes);
    if errno != 0 {
        return Err(io::Error::from_raw_os_error(errno));
    }
    // The launcher closes its endpoint after removing the temporary tree.
    if want_original {
        // A real exec cannot contain more argument bytes than ARG_MAX.
        // Bound allocation even if an unrelated process mimics the handshake.
        // SAFETY: sysconf reads this process's exec limit without pointers.
        let max = unsafe { libc::sysconf(libc::_SC_ARG_MAX) };
        let limit = u64::try_from(max).unwrap_or(64 * 1024 * 1024);
        let too_large = || {
            io::Error::new(
                io::ErrorKind::InvalidData,
                "launcher arguments exceed ARG_MAX",
            )
        };
        let mut bytes = Vec::new();
        let mut count = [0; size_of::<u64>()];
        stream.read_exact(&mut count)?;
        let count = u64::from_ne_bytes(count);
        if count > limit {
            return Err(too_large());
        }
        let count = usize::try_from(count).map_err(|_| too_large())?;
        bytes.try_reserve_exact(count).map_err(io::Error::other)?;
        bytes.resize(count, 0);
        stream.read_exact(&mut bytes)?;
        return Ok(Some(bytes));
    }
    Ok(None)
}

fn is_unix_stream(fd: RawFd) -> bool {
    let mut kind: libc::c_int = 0;
    let mut len = size_of_val(&kind) as libc::socklen_t;
    // SAFETY: both output pointers name writable storage of the given sizes.
    if unsafe {
        libc::getsockopt(
            fd,
            libc::SOL_SOCKET,
            libc::SO_TYPE,
            (&raw mut kind).cast(),
            &mut len,
        )
    } != 0
        || kind != libc::SOCK_STREAM
    {
        return false;
    }
    // SAFETY: zero is a valid initial representation for an address buffer.
    let mut peer: libc::sockaddr_storage = unsafe { std::mem::zeroed() };
    let mut len = size_of_val(&peer) as libc::socklen_t;
    // SAFETY: getpeername writes at most len bytes into peer.
    unsafe {
        libc::getpeername(fd, (&raw mut peer).cast(), &mut len) == 0
            && libc::c_int::from(peer.ss_family) == libc::AF_UNIX
    }
}

fn retry_interrupted(mut call: impl FnMut() -> libc::ssize_t) -> Option<usize> {
    loop {
        let result = call();
        if result >= 0 {
            return Some(result as usize);
        }
        if io::Error::last_os_error().kind() != io::ErrorKind::Interrupted {
            return None;
        }
    }
}
