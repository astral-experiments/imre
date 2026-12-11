//! Incremental Zstandard streams. Each object owns one libzstd context.
use crate::{Error, Kind, Result};
use zstd_safe::{DCtx, InBuffer, OutBuffer, ResetDirective};

fn zstd_error(operation: &str, code: usize) -> Error {
    Error::new(
        Kind::ZstdError,
        format!("{operation}: {}", zstd_safe::get_error_name(code)),
    )
}

// Offer at most one more block to the codec, including a zero-sized block when
// max_length is zero: libzstd can still consume a frame header in that case.
fn output_block(
    bytes: &mut Vec<u8>,
    limit: usize,
    pump: impl FnOnce(&mut OutBuffer<'_, [u8]>) -> Result<usize>,
) -> Result<(usize, bool)> {
    let start = bytes.len();
    let space = (32 * 1024).min(limit - start);
    bytes.try_reserve(space).map_err(|_| Error::allocation())?;
    bytes.resize(start + space, 0);
    let mut out = OutBuffer::around(&mut bytes[start..]);
    let remaining = pump(&mut out)?;
    let written = out.pos();
    bytes.truncate(start + written);
    Ok((remaining, written == space))
}

pub(crate) struct Decompressor {
    stream: DCtx<'static>,
    pending: Vec<u8>,
    offset: usize,
    pub(super) eof: bool,
    pub(super) needs_input: bool,
}

impl Decompressor {
    pub(super) fn new() -> Result<Self> {
        let stream = DCtx::try_create()
            .ok_or_else(|| Error::new(Kind::ZstdError, "Unable to create ZSTD_DCtx instance."))?;
        Ok(Self {
            stream,
            pending: Vec::new(),
            offset: 0,
            eof: false,
            needs_input: true,
        })
    }

    pub(super) fn decompress(&mut self, data: &[u8], max_length: usize) -> Result<Vec<u8>> {
        if self.eof {
            return Err(Error::new(
                Kind::EOFError,
                "Already at the end of a Zstandard frame.",
            ));
        }
        let result = self.decode(data, max_length);
        if result.is_err() {
            self.pending.clear();
            self.offset = 0;
            self.needs_input = true;
            self.eof = false;
            let _ = self.stream.reset(ResetDirective::SessionOnly);
        }
        result
    }

    fn decode(&mut self, data: &[u8], max_length: usize) -> Result<Vec<u8>> {
        if self.pending.capacity() - self.pending.len() < data.len() && self.offset != 0 {
            self.pending.drain(..self.offset);
            self.offset = 0;
        }
        self.pending
            .try_reserve(data.len())
            .map_err(|_| Error::allocation())?;
        self.pending.extend_from_slice(data);
        let mut input = InBuffer {
            src: &self.pending[self.offset..],
            pos: 0,
        };
        let mut bytes = Vec::new();
        loop {
            let (remaining, full) = output_block(&mut bytes, max_length, |out| {
                self.stream
                    .decompress_stream(out, &mut input)
                    .map_err(|e| zstd_error("Unable to decompress Zstandard data", e))
            })?;
            self.eof = remaining == 0;
            let consumed = input.pos == input.src.len();
            let limited = bytes.len() == max_length;
            // Exhausting input alone does not prove the stream needs more: a
            // full output window may leave buffered bytes inside libzstd.
            if self.eof || limited || (consumed && !full) {
                self.needs_input = consumed && !limited && !self.eof;
                self.offset += input.pos;
                if consumed {
                    self.pending.clear();
                    self.offset = 0;
                }
                return Ok(bytes);
            }
        }
    }
}
