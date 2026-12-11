//! Keep the named image available to its loader, then unlink it before user code.

use std::ffi::{CStr, CString, OsString};
use std::io::{self, Write};
use std::os::fd::{AsRawFd, RawFd};
use std::os::unix::ffi::OsStrExt;
use std::os::unix::net::UnixStream;
use std::os::unix::process::CommandExt;
use std::path::Path;
use std::process::{Command, ExitStatus};

use tempfile::TempDir;

/// Keep the compiler's own children waitable, then restore Python's inherited action.
pub(super) struct CompileChildren(Option<libc::sigaction>);

impl CompileChildren {
    pub(super) fn prepare() -> io::Result<Self> {
        // SAFETY: sigaction initializes the output buffer without changing the disposition.
        let mut inherited = unsafe { std::mem::zeroed::<libc::sigaction>() };
        // SAFETY: a null action only queries SIGCHLD. inherited is writable for the call.
        if unsafe { libc::sigaction(libc::SIGCHLD, std::ptr::null(), &mut inherited) } != 0 {
            return Err(io::Error::last_os_error());
        }
        if inherited.sa_sigaction != libc::SIG_IGN && inherited.sa_flags & libc::SA_NOCLDWAIT == 0 {
            return Ok(Self(None));
        }
        // SAFETY: a default handler, an empty mask and zero flags form a valid action.
        let mut action = unsafe { std::mem::zeroed::<libc::sigaction>() };
        action.sa_sigaction = libc::SIG_DFL;
        // SAFETY: sigemptyset initializes the writable mask field of this local action.
        unsafe { libc::sigemptyset(&mut action.sa_mask) };
        // SAFETY: action holds SIG_DFL, an empty mask and zero flags. A null output
        // pointer tells sigaction to discard the previous disposition.
        if unsafe { libc::sigaction(libc::SIGCHLD, &action, std::ptr::null_mut()) } != 0 {
            return Err(io::Error::last_os_error());
        }
        Ok(Self(Some(inherited)))
    }

    pub(super) fn restore(mut self) -> io::Result<()> {
        self.reset()
    }

    fn reset(&mut self) -> io::Result<()> {
        if let Some(action) = &self.0 {
            // SAFETY: action was returned by sigaction for this signal.
            if unsafe { libc::sigaction(libc::SIGCHLD, action, std::ptr::null_mut()) } != 0 {
                return Err(io::Error::last_os_error());
            }
            self.0 = None;
        }
        Ok(())
    }
}

impl Drop for CompileChildren {
    fn drop(&mut self) {
        let _ = self.reset();
    }
}

pub(super) fn launch(
    output: &Path,
    directory: TempDir,
    source: &Path,
    args: impl Iterator<Item = OsString>,
) -> io::Result<ExitStatus> {
    let (mut control, peer) = UnixStream::pair()?;
    let peer_fd = peer.as_raw_fd();
    // The runtime reads the kernel's executable name. argv[0] remains the source.
    let name = format!(".imre-exec-fd-{peer_fd}");
    let executable = directory.path().join(&name);
    std::fs::rename(output, &executable)?;
    let mut program = Command::new(executable);
    program.arg0(source).args(args);
    // SAFETY: the peer is live through exec. fcntl only makes this descriptor
    // inheritable in the process about to become the compiled program.
    unsafe {
        program.pre_exec(move || {
            if libc::fcntl(peer_fd, libc::F_SETFD, 0) < 0 {
                return Err(io::Error::last_os_error());
            }
            Ok(())
        })
    };
    let image = CString::new(program.get_program().as_bytes())?;
    let dir = CString::new(directory.path().as_os_str().as_bytes())?;
    let mut argv = Vec::new();
    for arg in std::env::args_os() {
        argv.extend_from_slice(arg.as_bytes());
        argv.push(0);
    }
    let fd = control.as_raw_fd();
    // A fatal signal to the process group immediately after fork must not
    // kill the cleanup child. Only the execing thread restores its old mask.
    // SAFETY: an all-zero bit pattern is valid for sigset_t on Linux and macOS.
    let mut previous = unsafe { std::mem::zeroed() };
    // SAFETY: sigfillset initializes mask before pthread_sigmask reads it.
    // Both sets are live and distinct throughout pthread_sigmask.
    let blocked = unsafe {
        let mut mask = std::mem::zeroed();
        libc::sigfillset(&mut mask);
        libc::pthread_sigmask(libc::SIG_BLOCK, &mask, &mut previous)
    };
    if blocked != 0 {
        return Err(io::Error::from_raw_os_error(blocked));
    }
    // SAFETY: the child uses only the inherited buffers and async-signal-safe
    // syscalls before _exit. No allocation, locks or destructors after fork.
    let pid = unsafe { libc::fork() };
    if pid == 0 {
        // SAFETY: the child owns its descriptor table and never returns.
        unsafe {
            libc::close(peer_fd);
            // Group signals directed at the Python process must not prevent cleanup.
            libc::setpgid(0, 0);
        }
        cleanup(fd, &image, &dir, &argv);
    }

    let fork_error = (pid < 0).then(io::Error::last_os_error);
    // SAFETY: previous is the mask saved by the successful pthread_sigmask.
    let restored =
        unsafe { libc::pthread_sigmask(libc::SIG_SETMASK, &previous, std::ptr::null_mut()) };
    if let Some(error) = fork_error {
        return Err(error);
    }

    // The helper unlinks exactly our image and removes the directory if empty,
    // even when exec fails or the parent disappears before acknowledgment.
    let _ = directory.keep();
    let mut challenge = name.into_bytes();
    challenge.extend_from_slice(&pid.to_ne_bytes());
    let sent = if restored == 0 {
        control.write_all(&challenge)
    } else {
        Err(io::Error::from_raw_os_error(restored))
    };
    drop(control);
    let error = match sent {
        Ok(()) => program.exec(),
        Err(e) => e,
    };
    drop(peer);
    // Failed exec. Closing the socket above lets the helper finish before we return.
    // SAFETY: pid is the child returned by fork, and waitpid accepts a null status pointer.
    while unsafe { libc::waitpid(pid, std::ptr::null_mut(), 0) } < 0
        && io::Error::last_os_error().kind() == io::ErrorKind::Interrupted
    {}
    Err(error)
}

fn cleanup(fd: RawFd, image: &CStr, dir: &CStr, argv: &[u8]) -> ! {
    let mut ready = 0u8;
    // SAFETY: the pointers and slices were prepared before fork. The image is
    // no longer needed once its runtime acknowledges loading or closes its fd.
    unsafe {
        while libc::read(fd, (&raw mut ready).cast(), 1) < 0
            && io::Error::last_os_error().kind() == io::ErrorKind::Interrupted
        {}
        let mut errno: libc::c_int = 0;
        if libc::unlink(image.as_ptr()) != 0 {
            errno = io::Error::last_os_error()
                .raw_os_error()
                .unwrap_or(libc::EIO);
        }
        if libc::rmdir(dir.as_ptr()) != 0 && errno == 0 {
            errno = io::Error::last_os_error()
                .raw_os_error()
                .unwrap_or(libc::EIO);
        }
        if matches!(ready, 1 | 2) {
            send_all(fd, &errno.to_ne_bytes());
            if errno == 0 && ready == 2 {
                send_all(fd, &(argv.len() as u64).to_ne_bytes());
                send_all(fd, argv);
            }
        }
        libc::_exit(i32::from(errno != 0));
    }
}

// Called only in the helper, where _exit closes the socket on error.
fn send_all(fd: RawFd, mut bytes: &[u8]) {
    while !bytes.is_empty() {
        // SAFETY: the slice stays live throughout send, including retries.
        let n = unsafe { libc::send(fd, bytes.as_ptr().cast(), bytes.len(), libc::MSG_NOSIGNAL) };
        if n < 0 && io::Error::last_os_error().kind() == io::ErrorKind::Interrupted {
            continue;
        }
        if n <= 0 {
            // SAFETY: only the post-fork cleanup child calls send_all. _exit terminates
            // it without running destructors.
            unsafe { libc::_exit(1) };
        }
        bytes = &bytes[n as usize..];
    }
}
