//! Source locations retained by native raises and calls.
use std::collections::HashMap;
use std::io::Write;

use icu_properties::{CodePointMapData, props::EastAsianWidth};

use super::RaiseOrigin;

struct Frame<'a> {
    file: &'a str,
    name: Option<&'a str>,
    line: u64,
    span: Option<[u32; 3]>,
}

impl<'a> From<&'a RaiseOrigin> for Frame<'a> {
    fn from(origin: &'a RaiseOrigin) -> Self {
        match origin {
            RaiseOrigin::Line(file, line) => Self {
                file,
                name: None,
                line: *line,
                span: None,
            },
            RaiseOrigin::Frame {
                file,
                name,
                line,
                span,
            } => Self {
                file,
                name: Some(name),
                line: u64::from(*line),
                span: *span,
            },
        }
    }
}

fn display_width(text: &str) -> usize {
    if text.is_ascii() {
        return text.len();
    }
    let widths = CodePointMapData::<EastAsianWidth>::new();
    text.chars()
        .map(|ch| match widths.get(ch) {
            EastAsianWidth::Wide | EastAsianWidth::Fullwidth => 2,
            _ => 1,
        })
        .sum()
}

impl<'a> Frame<'a> {
    fn render(&self, sources: &mut HashMap<&'a str, Option<String>>, out: &mut impl Write) {
        let _ = write!(out, "  File \"{}\", line {}", self.file, self.line);
        if let Some(name) = self.name {
            let _ = write!(out, ", in {name}");
        }
        let _ = writeln!(out);
        if self.file.starts_with('<') && self.file.ends_with('>') {
            return;
        }
        let source = sources
            .entry(self.file)
            .or_insert_with(|| std::fs::read_to_string(self.file).ok());
        let Some(raw) = usize::try_from(self.line)
            .ok()
            .and_then(|line| line.checked_sub(1))
            .and_then(|i| source.as_deref()?.lines().nth(i))
        else {
            return;
        };
        let line = raw.trim();
        if line.is_empty() {
            return;
        }
        let _ = writeln!(out, "    {line}");
        if let Some(span) = self.span {
            let [start, split, end] = span.map(|i| i as usize);
            let indent = raw.len() - raw.trim_start().len();
            if let (Some(prefix), Some(primary), Some(secondary)) = (
                raw.get(indent..start),
                raw.get(start..split),
                raw.get(split..end),
            ) && (!primary.is_empty()
                || !prefix.trim().is_empty()
                || !raw[end..].trim().is_empty())
            {
                let _ = writeln!(
                    out,
                    "    {}{}{}",
                    " ".repeat(display_width(prefix)),
                    "~".repeat(display_width(primary)),
                    "^".repeat(display_width(secondary)),
                );
            }
        }
    }
}

pub(super) fn write_raise_origins(origins: &[RaiseOrigin], out: &mut impl Write) {
    if origins.is_empty() {
        return;
    }
    let _ = writeln!(out, "Traceback (most recent call last):");
    let mut sources = HashMap::new();
    let mut frames = origins.iter().rev().map(Frame::from).peekable();
    while let Some(first) = frames.next() {
        first.render(&mut sources, out);
        let same = |next: &Frame<'_>| {
            first.name.is_some()
                && next.file == first.file
                && next.name == first.name
                && next.line == first.line
        };
        let mut count = 1;
        while let Some(frame) = frames.next_if(same) {
            count += 1;
            if count <= 3 {
                frame.render(&mut sources, out);
            }
        }
        if count > 3 {
            let repeated = count - 3;
            let _ = writeln!(
                out,
                "  [Previous line repeated {repeated} more time{}]",
                if repeated == 1 { "" } else { "s" }
            );
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn native_tracebacks_collapse_recursive_frames() {
        let frame = RaiseOrigin::Frame {
            file: "<example>",
            name: "recur",
            line: 7,
            span: None,
        };
        let mut bytes = Vec::new();
        write_raise_origins(&vec![frame; 5], &mut bytes);
        assert_eq!(
            String::from_utf8(bytes).unwrap(),
            format!(
                "Traceback (most recent call last):\n{}  [Previous line repeated 2 more times]\n",
                "  File \"<example>\", line 7, in recur\n".repeat(3),
            )
        );
    }

    #[test]
    fn traceback_columns_use_byte_offsets_and_display_width() {
        let mut sources = HashMap::from([("app.py", Some("  界 = x[0]\n".to_owned()))]);
        let site = Frame {
            file: "app.py",
            name: None,
            line: 1,
            span: Some([8, 9, 12]),
        };
        let mut bytes = Vec::new();
        site.render(&mut sources, &mut bytes);
        assert_eq!(
            String::from_utf8(bytes).unwrap(),
            "  File \"app.py\", line 1\n    界 = x[0]\n         ~^^^\n"
        );
    }
}
