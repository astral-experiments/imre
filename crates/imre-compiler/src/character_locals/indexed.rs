//! Reuse a private UTF-8 cursor for scalar reads in a forward index loop.

use std::collections::BTreeMap;

use ruff_python_ast::CmpOp;

use super::{Builtin, Expr, ExprKind, Function, IterNextKind, Statement, Type, ir, one_character};

fn source(value: &Expr, target: usize) -> Option<usize> {
    let ExprKind::Builtin(Builtin::StringGet, args) = &value.kind else {
        return None;
    };
    let [text, index] = args.as_slice() else {
        return None;
    };
    let ExprKind::Local(slot) = text.kind else {
        return None;
    };
    (text.ty == Type::Str && matches!(index.kind, ExprKind::Local(i) if i == target))
        .then_some(slot)
}

/// Only ord and comparisons among exact one-character strings can consume a
/// code point directly. Escaping strings keep their ordinary representation.
fn scalar_source(value: &Expr, target: usize) -> Option<usize> {
    match &value.kind {
        ExprKind::Builtin(Builtin::Ord, args) => source(args.first()?, target),
        ExprKind::Compare(values, ops) if !ir::Compare::has_identity_or_membership(ops) => {
            let mut text = None;
            for item in values {
                if one_character(item).is_none() {
                    let slot = source(item, target)?;
                    if *text.get_or_insert(slot) != slot {
                        return None;
                    }
                }
            }
            text
        }
        _ => None,
    }
}

/// Range cursors decode on every iteration. Expose both scalar reads where
/// the comparison executes unconditionally, outside guards and boolean chains.
fn scalarize_pairs(body: &mut [Statement], target: usize) {
    for stmt in body {
        let (value, last) = match stmt {
            Statement::Assign(_, value) | Statement::Expr(value) => (value, false),
            Statement::If(value, ..) | Statement::Return(value) => (value, true),
            _ => break,
        };
        if let ExprKind::Compare(values, ops) = &mut value.kind
            && !ir::Compare::has_identity_or_membership(ops)
            && let [a, b] = values.as_mut_slice()
            && source(a, target).is_some()
            && source(b, target).is_some()
        {
            super::take_ordinal(a);
            super::take_ordinal(b);
        }
        if last {
            break;
        }
    }
}

fn length_of(bound: &Expr) -> Option<usize> {
    if let ExprKind::Builtin(Builtin::Len, args) = &bound.kind
        && let [
            Expr {
                ty: Type::Str,
                kind: ExprKind::Local(slot),
            },
        ] = args.as_slice()
    {
        Some(*slot)
    } else {
        None
    }
}

/// Cursor setup can run even for an unreachable read.
/// Only hoist a source that the range already reads, or one rooted by a
/// parameter or dominating assignment with no intervening clears or moves.
pub(super) fn specialize(function: &mut Function) {
    let mut rooted = vec![false; function.locals.len()];
    let mut last_write = vec![0; function.locals.len()];
    // (n, s) maps to the statement that proved n <= len(s).
    let mut bounds = BTreeMap::new();
    for &param in &function.params {
        rooted[param] = true;
    }
    for (index, stmt) in function.body.iter_mut().enumerate() {
        let body = std::slice::from_mut(stmt);
        ir::walk_writes(body, |slot, value| {
            last_write[slot] = index;
            if value.is_none() {
                rooted[slot] = false;
            }
        });
        let in_bounds = |n: usize, s: usize| {
            bounds
                .get(&(n, s))
                .is_some_and(|&proof| last_write[n].max(last_write[s]) <= proof)
        };
        ir::rewrite_statements(body, &mut |stmt| {
            specialize_loop(stmt, &mut function.locals, &rooted, in_bounds);
        });
        if let Statement::Assign(slot, value) = stmt {
            rooted[*slot] = true;
            // Restrict min to plain lengths. An arbitrary argument could
            // rebind a string whose length an earlier argument captured.
            if let Some(s) = length_of(value) {
                bounds.insert((*slot, s), index);
            } else if let ExprKind::Builtin(Builtin::IntExtremum { minimum: true }, args) =
                &value.kind
                && args.iter().all(|arg| length_of(arg).is_some())
            {
                for s in args.iter().filter_map(length_of) {
                    bounds.insert((*slot, s), index);
                }
            }
        }
    }
}

/// Keep the original range, including its visible target, break, continue and else.
fn specialize_loop(
    statement: &mut Statement,
    locals: &mut Vec<Type>,
    rooted: &[bool],
    in_bounds: impl Fn(usize, usize) -> bool,
) {
    let Statement::For {
        target, args, body, ..
    } = statement
    else {
        return;
    };
    let bound = match args.as_slice() {
        [bound] => bound,
        [start, bound] if start.tagged_integer_literal() == Some(0) => bound,
        [start, bound, step]
            if start.tagged_integer_literal() == Some(0)
                && step.tagged_integer_literal() == Some(1) =>
        {
            bound
        }
        _ => return,
    };
    let exact = length_of(bound);
    // Cursor setup precedes evaluation of the range. Exclude bound expressions
    // that could rebind the string or establish a new local.
    if exact.is_none() && !matches!(bound.kind, ExprKind::Local(_) | ExprKind::Int(_)) {
        return;
    }
    let target = *target;
    scalarize_pairs(body, target);
    let mut sources = BTreeMap::new();
    ir::walk_expressions(body, &mut |value| {
        if let Some(text) = scalar_source(value, target)
            && locals[text] == Type::Str
            && (exact == Some(text) || rooted[text])
        {
            sources.insert(text, 0);
        }
    });
    if sources.is_empty() {
        return;
    }
    ir::walk_writes(body, |slot, _| {
        if slot == target {
            sources.clear();
        } else {
            sources.remove(&slot);
        }
    });

    if sources.is_empty() {
        return;
    }
    let mut setup = Vec::new();
    let mut advance = Vec::new();
    let mut clear = Vec::new();
    for (&text, slot) in &mut sources {
        let iterator = locals.len();
        *slot = iterator;
        let code = iterator + 1;
        let ready = iterator + 2;
        locals.extend([Type::Iterator, Type::Int, Type::Bool]);
        clear.extend([iterator, code, ready]);
        advance.push(Statement::IterNext {
            kind: IterNextKind::CodePoint,
            iterator,
            key: code,
            value: None,
            ready,
        });
        setup.push(Statement::Assign(
            iterator,
            Expr {
                ty: Type::Iterator,
                kind: ExprKind::Builtin(Builtin::StringIter, vec![Expr::local(text, Type::Str)]),
            },
        ));
    }
    ir::walk_expressions_mut(body, &mut |value| {
        let Some(text) = scalar_source(value, target) else {
            return;
        };
        let Some(&iterator) = sources.get(&text) else {
            return;
        };
        let code = iterator + 1;
        let ready = iterator + 2;
        let read = |get: Expr| {
            let scalar = Expr::local(code, Type::Int);
            if exact == Some(text) || matches!(bound.kind, ExprKind::Local(n) if in_bounds(n, text))
            {
                return scalar;
            }
            // A longer range may skip the read or break first. On exhaustion
            // perform the original checked subscription at its evaluation site.
            Expr {
                ty: Type::Int,
                kind: ExprKind::Scope {
                    body: vec![Statement::If(
                        Expr::local(ready, Type::Bool),
                        vec![],
                        vec![Statement::Expr(get)],
                    )],
                    value: Box::new(scalar),
                    clear: vec![],
                },
            }
        };
        match &mut value.kind {
            ExprKind::Builtin(Builtin::Ord, args) => *value = read(args.pop().unwrap()),
            ExprKind::Compare(values, _) => {
                for item in values {
                    *item = match one_character(item) {
                        Some(ch) => Expr::integer(ch),
                        None => read(item.clone()),
                    };
                }
            }
            _ => unreachable!(),
        }
    });
    body.splice(0..0, advance);
    // Restart after a full scan can decode the entire string. Guard setup
    // if a cursor's source can be nonempty when the range is empty.
    if sources.keys().any(|&s| Some(s) != exact) {
        let nonempty = Expr {
            ty: Type::Bool,
            kind: match exact {
                Some(s) => ExprKind::Builtin(Builtin::Bool, vec![Expr::local(s, Type::Str)]),
                None => ExprKind::Compare(vec![bound.clone(), Expr::integer(0)], vec![CmpOp::Gt]),
            },
        };
        setup = vec![Statement::If(nonempty, setup, vec![])];
    }
    setup.push(std::mem::replace(statement, Statement::Clear(clear[0])));
    *statement = Statement::Scope { body: setup, clear };
}

#[cfg(test)]
mod tests {
    use crate::{CompileOptions, compile};

    #[test]
    fn scalar_reads_share_a_cursor_and_only_unproved_bounds_need_checked_reads() {
        for (bound, body, checked) in [
            ("len(text)", "score += ord(text[i])", false),
            ("limit", "score += ord(text[i])", true),
            ("len(text)", "score += int('é' == text[i])", false),
            ("limit", "ch = text[i]\n        score += ord(ch)", true),
        ] {
            let source = format!(
                "def scan(text: str, limit: int) -> int:\n    score = 0\n    for i in range({bound}):\n        {body}\n    return score\n"
            );
            let llvm = compile(&source, &CompileOptions::default()).unwrap();
            assert!(llvm.contains("call i64 @next_utf8_value("), "{source}");
            assert_eq!(
                llvm.contains("call ptr @imre_str_get("),
                checked,
                "{source}"
            );
            assert!(!llvm.contains("call i64 @imre_ord("), "{source}");
        }
    }

    #[test]
    fn paired_reads_stream_once_per_source_only_when_unconditional() {
        for (test, cursors) in [
            ("a[i] != b[i]", 2),
            ("b[i] <= a[i]", 2),
            ("a[i] != a[i]", 1),
            ("flag and a[i] != b[i]", 0),
            ("'x' == a[i] == b[i]", 0),
        ] {
            let source = format!(
                "def scan(a: str, b: str, flag: bool) -> int:\n    n = min(len(a), len(b))\n    for i in range(n):\n        if {test}:\n            return i\n    return -1\n"
            );
            let llvm = compile(&source, &CompileOptions::default()).unwrap();
            assert_eq!(
                llvm.matches("call ptr @imre_str_bounds(").count(),
                cursors,
                "{test}"
            );
            if cursors > 0 {
                assert!(!llvm.contains("call ptr @imre_str_get("), "{test}");
            }
        }
    }

    #[test]
    fn prefix_batches_require_a_pure_scalar_reduction() {
        for (body, batched) in [
            ("score -= ord(text[i])", true),
            ("if text[i] == '界':\n            score += 1", true),
            ("score = ord(text[i]) + score", true),
            ("score = ord(text[i]) - score", false),
            ("score += ord(text[i])\n        print(i)", false),
            ("score += ord(text[i]) * i", false),
            ("if i > 0:\n            score += ord(text[i])", false),
        ] {
            let source = format!(
                "def scan(text: str, n: int) -> int:\n    score = 0\n    for i in range(n):\n        {body}\n    return score\n"
            );
            let llvm = compile(&source, &CompileOptions::default()).unwrap();
            assert_eq!(
                llvm.contains("call i64 @imre_scalar_prefix("),
                batched,
                "{body}"
            );
        }
    }

    #[test]
    fn rebinding_either_operand_or_skipping_indices_precludes_cursor_reuse() {
        for (range, edit) in [
            ("n", "text = 'new'"),
            ("n", "i = 1"),
            ("0, n, 2", "pass"),
            ("len(text := 'other')", "pass"),
        ] {
            let source = format!(
                "def scan(text: str, n: int) -> None:\n    for i in range({range}):\n        print(ord(text[i]))\n        {edit}\n"
            );
            let llvm = compile(&source, &CompileOptions::default()).unwrap();
            assert!(!llvm.contains("call i64 @next_utf8_value("), "{source}");
        }
    }
}
