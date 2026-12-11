//! Hash state owned by a native object. OpenSSL handles the MD5 security policy.
use super::{Result, State as HashState, openssl};
use crate::Int;
use crate::objects::exceptions;
use std::borrow::Cow;
use std::fmt;

#[expect(
    clippy::large_enum_variant,
    reason = "the native object already heap-allocates the state"
)]
pub(crate) enum State {
    Portable(HashState),
    OpenSsl(openssl::Stream),
}

impl State {
    pub(crate) fn class_name(&self) -> &'static str {
        match self {
            Self::Portable(hash) => hash.class_name(),
            Self::OpenSsl(_) => HashState::OPENSSL_CLASS,
        }
    }

    pub(crate) fn repr(&self, id: usize) -> impl fmt::Display {
        fmt::from_fn(move |f| match self {
            Self::Portable(hash) => write!(f, "{}", hash.repr(id)),
            Self::OpenSsl(hash) => {
                write!(f, "<{} {} object @ {id:#x}>", hash.name, self.class_name())
            }
        })
    }

    pub(crate) fn name(&self) -> &'static str {
        match self {
            Self::Portable(hash) => hash.name(),
            Self::OpenSsl(hash) => hash.name,
        }
    }

    pub(crate) fn block_size(&self) -> usize {
        match self {
            Self::Portable(hash) => hash.block_size(),
            Self::OpenSsl(hash) => hash.block_size,
        }
    }

    pub(crate) fn digest_size(&self) -> usize {
        match self {
            Self::Portable(hash) => hash.digest_size(),
            Self::OpenSsl(hash) => hash.digest_size,
        }
    }

    /// Select the same public provider as hashlib.new for a typed string and bytes.
    pub(crate) fn public(
        name: &str,
        data: &[u8],
        used_for_security: bool,
    ) -> exceptions::Result<Self> {
        let provider = HashState::provider(name)?;
        if provider.name != "md5" {
            return Ok(Self::Portable(
                provider.create(HashState::public_constructor(name), data),
            ));
        }
        if let Some(ssl) = openssl::provider() {
            match ssl
                .md5(used_for_security)
                .and_then(|digest| Self::openssl("md5", &digest, data))
            {
                Ok(state) => return Ok(state),
                Err(error) if !error.is_kind(exceptions::Kind::ValueError) => return Err(error),
                Err(_) if !matches!(name, "md5" | "MD5") => {
                    return Err(exceptions::Error::new(
                        exceptions::Kind::ValueError,
                        format!("unsupported hash type {name}"),
                    ));
                }
                Err(_) => {}
            }
        }
        Ok(Self::Portable(provider.create(Some("_md5.md5"), data)))
    }

    /// Initialize the EVP stream under the digest's selected OpenSSL policy.
    fn openssl(name: &'static str, digest: &openssl::Digest, data: &[u8]) -> Result<Self> {
        let mut hash = openssl::Stream::new(name, digest)?;
        if !data.is_empty() {
            hash.update(data)?;
        }
        Ok(Self::OpenSsl(hash))
    }

    /// Copy the streaming context without sharing subsequent writes.
    pub(crate) fn try_copy(&self) -> exceptions::Result<Self> {
        Ok(match self {
            Self::Portable(hash) => Self::Portable(hash.clone()),
            Self::OpenSsl(hash) => Self::OpenSsl(hash.try_copy()?),
        })
    }

    pub(crate) fn update_native(&mut self, data: &[u8]) -> Result<()> {
        match self {
            Self::Portable(hash) => {
                hash.update(data);
                Ok(())
            }
            Self::OpenSsl(hash) => hash.update(data),
        }
    }

    /// Portable providers lend the snapshot bytes. OpenSSL hands over its output buffer.
    pub(crate) fn fixed_digest<T>(
        &self,
        method: &str,
        result: impl FnOnce(Cow<'_, [u8]>) -> exceptions::Result<T>,
    ) -> exceptions::Result<T> {
        match self {
            Self::Portable(hash) => hash.fixed_digest(method, |bytes| result(Cow::Borrowed(bytes))),
            Self::OpenSsl(hash) => result(Cow::Owned(hash.digest()?)),
        }
    }

    /// A runtime-selected algorithm may turn out to have a fixed output size.
    pub(crate) fn xof(&self, method: &str, length: &Int) -> exceptions::Result<Vec<u8>> {
        if let Self::Portable(hash) = self
            && hash.is_xof()
        {
            return hash.xof_digest(length);
        }
        Err(exceptions::Error::new(
            exceptions::Kind::TypeError,
            format!("HASH.{method}() takes no arguments (1 given)"),
        ))
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn md5_snapshots_and_copies_are_independent() {
        let mut stream = State::public("md5", b"a", false).ok().unwrap();
        let snapshot = stream.try_copy().ok().unwrap();
        stream.update_native(b"bc").ok().unwrap();
        let hex = |state: &State| {
            state
                .fixed_digest("hexdigest", |data| super::super::hex_text(&data))
                .ok()
                .unwrap()
        };
        assert_eq!(hex(&stream).as_str(), "900150983cd24fb0d6963f7d28e17f72");
        assert_eq!(hex(&snapshot).as_str(), "0cc175b9c0f1b6a831c399e269772661");
    }
}
