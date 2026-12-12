//! Decode deeply nested standard JSON without recursing on the Rust stack.
//! Frames contain arena indices, so errors and discarded results unwind iteratively too.
use crate::StrOwner;
use std::rc::Rc;

use super::super::ArenaHint;
use super::super::syntax::{self, Cursor, Failure};
use super::keys::FieldArena;
use super::{Error, Kind, Node, Nodes, Object, Str, View, Words, number};

// Imre has one decoder. CPython's pure scanner counts Python calls and its C
// scanner checks the native stack, so their platform-dependent boundaries differ.
const MAX_OPEN_CONTAINERS: usize = 50_000;

enum Frame {
    Array(Vec<usize>),
    Object { start: usize, key: Option<Str> },
}

impl Frame {
    fn close(&self) -> u8 {
        match self {
            Self::Array(_) => b']',
            Self::Object { .. } => b'}',
        }
    }

    fn key(&mut self, cursor: &mut Cursor<'_>) -> Result<(), Problem> {
        if let Self::Object { key, .. } = self {
            if cursor.peek() != Some(b'"') {
                return Err((
                    cursor.pos,
                    "Expecting property name enclosed in double quotes",
                )
                    .into());
            }
            let start = cursor.pos;
            *key = Some(string(cursor.scalar()?, start)?);
            cursor.space();
            if cursor.peek() != Some(b':') {
                return Err((cursor.pos, "Expecting ':' delimiter").into());
            }
            cursor.pos += 1;
            cursor.space();
        }
        Ok(())
    }

    fn add(&mut self, value: usize, fields: &mut FieldArena) -> Result<(), Problem> {
        match self {
            Self::Array(items) => push(items, value),
            Self::Object { key, .. } => push(
                &mut fields.pending,
                (key.take().expect("parsed key"), value),
            ),
        }
    }

    fn finish(self, fields: &mut FieldArena) -> Result<Node, Problem> {
        Ok(match self {
            Self::Array(items) => Node::Array(items),
            Self::Object { start, .. } => Node::Object(fields.close(start)?),
        })
    }
}

enum Problem {
    Syntax(Failure),
    String(usize, serde_json::Error),
    Parse(Error),
}

impl From<allocator_api2::alloc::AllocError> for Problem {
    fn from(_: allocator_api2::alloc::AllocError) -> Self {
        Self::Parse(Error::allocation())
    }
}

impl From<Failure> for Problem {
    fn from(failure: Failure) -> Self {
        Self::Syntax(failure)
    }
}

fn push<T>(items: &mut Vec<T>, value: T) -> Result<(), Problem> {
    items
        .try_reserve(1)
        .map_err(|_| Problem::Parse(Error::allocation()))?;
    items.push(value);
    Ok(())
}

fn string(token: &str, start: usize) -> Result<Str, Problem> {
    // Cursor::scalar already checked the string for control characters and
    // escapes. Plain keys and values fit directly in their native representation.
    if !token.as_bytes().contains(&b'\\') {
        return Str::try_new(&token[1..token.len() - 1])
            .map_err(|_| Problem::Parse(Error::allocation()));
    }
    serde_json::from_str::<String>(token)
        .map(Str::from)
        .map_err(|e| Problem::String(start, e))
}

fn parse(cursor: &mut Cursor<'_>, hint: ArenaHint) -> Result<Vec<Node>, Problem> {
    let mut frames = Vec::new();
    let mut nodes = Vec::new();
    // The document is still untrusted. Bound the initial reservations and
    // allow normal fallible growth when estimates are unavailable or refused.
    const MAX_RESERVE: usize = 1 << 16;
    let _ = nodes.try_reserve(hint.nodes.min(MAX_RESERVE));
    let mut fields = FieldArena::new(hint.fields.min(MAX_RESERVE))?;
    let digit_limit = crate::integer_text::decimal_digit_limit();
    loop {
        let mut node = match cursor.peek() {
            Some(open @ (b'[' | b'{')) => {
                if frames.len() >= MAX_OPEN_CONTAINERS {
                    return Err(Problem::Parse(Error::new(
                        Kind::RecursionError,
                        "maximum recursion depth exceeded",
                    )));
                }
                cursor.pos += 1;
                cursor.space();
                let mut frame = if open == b'[' {
                    Frame::Array(Vec::new())
                } else {
                    Frame::Object {
                        start: fields.pending.len(),
                        key: None,
                    }
                };
                if cursor.peek() != Some(frame.close()) {
                    frame.key(cursor)?;
                    push(&mut frames, frame)?;
                    continue;
                }
                cursor.pos += 1;
                frame.finish(&mut fields)?
            }
            _ => {
                let start = cursor.pos;
                match cursor.scalar()? {
                    "true" => Node::Bool(true),
                    "false" => Node::Bool(false),
                    "null" => Node::Null,
                    token if token.starts_with('"') => {
                        Node::String(StrOwner::try_new(string(token, start)?)?)
                    }
                    token => {
                        if digit_limit != 0
                            && token.len() > digit_limit as usize
                            && !token.contains(['.', 'e', 'E'])
                        {
                            let digits = token.strip_prefix('-').unwrap_or(token);
                            crate::integer_text::check_input_digits(digits, digit_limit)
                                .map_err(Problem::Parse)?;
                        }
                        number(token)
                    }
                }
            }
        };
        loop {
            let index = nodes.len();
            push(&mut nodes, node)?;
            let Some(frame) = frames.last_mut() else {
                fields.finish();
                return Ok(nodes);
            };
            cursor.space();
            frame.add(index, &mut fields)?;
            match cursor.peek() {
                Some(close) if close == frame.close() => {
                    cursor.pos += 1;
                    node = frames.pop().unwrap().finish(&mut fields)?;
                }
                Some(b',') => {
                    let comma = cursor.pos;
                    cursor.pos += 1;
                    cursor.space();
                    if cursor.peek() == Some(frame.close()) {
                        let message = match frame {
                            Frame::Array(_) => "Illegal trailing comma before end of array",
                            Frame::Object { .. } => "Illegal trailing comma before end of object",
                        };
                        return Err((comma, message).into());
                    }
                    frame.key(cursor)?;
                    break;
                }
                _ => return Err((cursor.pos, "Expecting ',' delimiter").into()),
            }
        }
    }
}

impl Problem {
    fn finish(self, text: &str, owner: impl FnOnce() -> Option<StrOwner>) -> Error {
        let (at, message) = match self {
            Problem::Parse(error) => return error,
            Problem::Syntax((at, message)) => (at, std::borrow::Cow::Borrowed(message)),
            Problem::String(start, error) => {
                let message = error.to_string();
                let message = message
                    .rsplit_once(" at line ")
                    .map_or(message.as_str(), |(msg, _)| msg);
                (
                    text.floor_char_boundary(start + error.column().saturating_sub(1)),
                    std::borrow::Cow::Owned(message.to_owned()),
                )
            }
        };
        owner().map_or_else(Error::allocation, |doc| syntax::at_error(doc, at, &message))
    }
}

pub(super) fn loads(
    text: &str,
    owner: impl FnOnce() -> Option<StrOwner>,
    hint: ArenaHint,
) -> Result<*const Object, Error> {
    let mut cursor = Cursor {
        source: text,
        pos: 0,
    };
    cursor.space();
    let mut nodes = parse(&mut cursor, hint)
        .and_then(|nodes| {
            cursor.space();
            if cursor.pos == text.len() {
                Ok(nodes)
            } else {
                Err((cursor.pos, "Extra data").into())
            }
        })
        .map_err(|problem| problem.finish(text, owner))?;
    let index = nodes.len() - 1;
    // A standard root list, unlike its nested views, may be mutated by its caller.
    if let Node::Array(children) = &mut nodes[index] {
        let children = std::mem::take(children);
        let nodes = Rc::new(nodes);
        let document = Nodes::Deep(nodes.clone());
        let mut result = Words::new(5);
        result
            .values
            .try_reserve_exact(children.len())
            .map_err(|_| Error::allocation())?;
        result.values.extend(
            children
                .into_iter()
                .map(|i| View::handle(&document, i) as usize),
        );
        Ok(View {
            nodes: Nodes::DeepRoot(nodes, result.into_object()),
            index,
        }
        .into_handle())
    } else {
        Ok(View {
            nodes: Nodes::Deep(Rc::new(nodes)),
            index,
        }
        .into_handle())
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn prefix_decodes_constants_and_overflow_and_ends_before_whitespace() {
        let text = "π{ \"x\" : [ NaN, Infinity, -Infinity, 1e999 ] }   tail";
        let mut cursor = Cursor {
            source: text,
            pos: "π".len(),
        };
        let Ok(nodes) = parse(&mut cursor, ArenaHint::default()) else {
            panic!("valid JSON prefix")
        };
        assert_eq!(&text[cursor.pos..], "   tail");
        assert_eq!(nodes.last().unwrap().lookup("x"), Some(4));
        assert!(matches!(nodes[0], Node::ConstantNan));
        assert!(matches!(nodes[1], Node::Float(f64::INFINITY)));
        assert!(matches!(nodes[2], Node::Float(f64::NEG_INFINITY)));
        assert!(matches!(nodes[3], Node::Float(f64::INFINITY)));
    }

    #[test]
    fn prefix_preserves_error_positions() {
        for (text, at) in [("π null", 1), ("π[ { \"x\" :  ?} ]", 12)] {
            let mut cursor = Cursor {
                source: text,
                pos: "π".len(),
            };
            let Err(problem) = parse(&mut cursor, ArenaHint::default()) else {
                panic!("invalid JSON prefix")
            };
            let error = problem.finish(text, || Some(StrOwner::new(Str::new(text))));
            assert_eq!(
                error.json_decode_fields(),
                Some(("Expecting value", text, at))
            );
        }
    }
}
