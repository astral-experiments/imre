//! Keep the source and byte spans when a temporary split list is only counted and indexed.
use super::*;
use crate::ir::{Function, Node, all_nodes, rewrite_statements};

fn projection(value: &Expr) -> Option<(usize, Option<u8>)> {
    let ExprKind::Builtin(op, args) = &value.kind else {
        return None;
    };
    let (source, index) = match (op, args.as_slice()) {
        (Builtin::Len, [source]) => (source, None),
        (
            Builtin::ListGet(_),
            [
                source,
                Expr {
                    kind: ExprKind::Int(n),
                    ..
                },
            ],
        ) if value.ty == Type::Str => {
            let index = n.parse::<u8>().ok()?;
            if index >= 16 {
                return None;
            }
            (source, Some(index))
        }
        _ => return None,
    };
    let ExprKind::Local(slot) = source.kind else {
        return None;
    };
    Some((slot, index))
}

/// A second read of a field could observe its identity. A loop could repeat a single read.
fn uses(following: &[Statement], slot: usize) -> (usize, u16) {
    let mut seen = 0_u16;
    let mut count = 0;
    for stmt in following {
        let mut found = 0;
        let safe = all_nodes(std::slice::from_ref(stmt), &mut |node, _| {
            let value = match node {
                Node::Statement(Statement::Assign(target, _)) => return *target != slot,
                Node::Statement(
                    Statement::Return(_)
                    | Statement::Expr(_)
                    | Statement::If(..)
                    | Statement::Raise(_),
                ) => return true,
                Node::Statement(_) => return false,
                Node::Expression(value) => value,
            };
            if let Some((read, index)) = projection(value)
                && read == slot
            {
                if let Some(index) = index {
                    let bit = 1 << index;
                    if seen & bit != 0 {
                        return false;
                    }
                    seen |= bit;
                }
                found += 1;
            }
            !matches!(value.kind, ExprKind::Scope { .. })
        });
        if !safe {
            break;
        }
        count += found;
    }
    (count, seen)
}

/// Require every write to produce a split and every use to follow its own producer.
pub(super) fn specialize(f: &mut Function, reads: &[usize], writes: &[usize]) {
    #[derive(Clone, Default)]
    struct Uses {
        reads: usize,
        writes: usize,
        mask: u16,
    }
    let mut uses_by_slot = vec![Uses::default(); reads.len()];
    super::capture(&mut f.body, &mut |slot, value, following| {
        if !split(value) && value.byte_split().is_none() {
            return None;
        }
        let (count, mask) = uses(following, slot);
        let entry = &mut uses_by_slot[slot];
        entry.writes += 1;
        entry.reads += count;
        entry.mask |= mask;
        None
    });
    for (slot, entry) in uses_by_slot.iter_mut().enumerate() {
        if entry.writes != writes[slot] || entry.reads != reads[slot] {
            entry.mask = 0;
        }
    }
    if !uses_by_slot.iter().any(|entry| entry.mask != 0) {
        return;
    }
    rewrite_statements(&mut f.body, &mut |stmt| {
        if let Statement::Assign(slot, value) = stmt
            && uses_by_slot[*slot].mask != 0
            && (split(value) || value.byte_split().is_some())
        {
            let byte = value.byte_split().map(|(_, byte)| byte);
            let ExprKind::Builtin(op, args) = &mut value.kind else {
                unreachable!()
            };
            args.truncate(1);
            *op =
                Builtin::SplitTextSource(16 - uses_by_slot[*slot].mask.leading_zeros() as u8, byte);
            value.ty = Type::Str;
            f.locals[*slot] = Type::Str;
        }
    });
    walk_expressions_mut(&mut f.body, &mut |value| {
        if let Some((slot, index)) = projection(value)
            && uses_by_slot[slot].mask != 0
        {
            let op = match (index, &mut value.kind) {
                (None, _) => Builtin::SplitTextLen,
                (Some(index), ExprKind::Builtin(Builtin::ListGet(origin), _)) => {
                    Builtin::SplitTextField(index, origin.take())
                }
                _ => unreachable!("indexed projections use a checked list read"),
            };
            value.kind = ExprKind::Builtin(op, vec![Expr::local(slot, Type::Str)]);
        }
    });
}
