//! Expose dictionary updates through private integer temporaries before loop cloning.

use crate::ir::{self, Binary, Builtin, Expr, ExprKind, ItemOrder, Module, Statement, Type};

fn inert_int(expr: &Expr) -> bool {
    expr.ty == Type::Int
        && (matches!(expr.kind, ExprKind::Local(_)) || expr.tagged_integer_literal().is_some())
}

/// Shared by scalar and batched dictionary updates. Bare locals are definitely
/// bound. An inert delta can precede an addition without changing the lookup.
pub(crate) fn operands<'a>(
    table: &Expr,
    key: &Expr,
    value: &'a Expr,
) -> Option<(Binary, &'a Expr, &'a Expr)> {
    let ExprKind::Binary(op @ (Binary::Add | Binary::Subtract), left, right) = &value.kind else {
        return None;
    };
    let (lookup, delta) = if *op == Binary::Add && inert_int(left) {
        (right, left)
    } else {
        (left, right)
    };
    let ExprKind::Builtin(Builtin::DictGetDefault, args) = &lookup.kind else {
        return None;
    };
    let [receiver, index, default] = args.as_slice() else {
        return None;
    };
    let same = |a: &Expr, b: &Expr| {
        a.ty == b.ty
            && matches!((&a.kind, &b.kind), (ExprKind::Local(i), ExprKind::Local(j)) if i == j)
    };
    (same(receiver, table) && same(index, key) && inert_int(default) && inert_int(delta))
        .then_some((*op, default, delta))
}

pub(crate) fn specialize(module: &mut Module) {
    if !module.source_frames.is_empty() {
        return;
    }
    for f in module.functions.iter_mut().chain([&mut module.entry]) {
        if f.locals.iter().any(|ty| matches!(ty, Type::Dict(_))) {
            let private = f.single_use_locals();
            forward(&mut f.body, &private);
        }
    }
}

fn forward(body: &mut Vec<Statement>, private: &[bool]) {
    for stmt in body.iter_mut() {
        ir::statement_children_mut(stmt, |child| {
            if let ir::ChildMut::Suite(suite) = child {
                forward(suite, private);
            }
        });
    }
    // Walk backwards from a store to absorb chains of copies in linear time.
    // The first evaluated expression is always the RHS of an assignment.
    body.reverse();
    body.dedup_by(|prev, next| {
        let Statement::Assign(slot, value) = prev else {
            return false;
        };
        let Statement::SetItem(ItemOrder::Assignment, table, _, rhs) = next else {
            return false;
        };
        if !private[*slot] || value.ty != Type::Int || !matches!(table.ty, Type::Dict(_)) {
            return false;
        }
        let reads =
            |e: &Expr| e.ty == Type::Int && matches!(e.kind, ExprKind::Local(i) if i == *slot);
        if reads(rhs) {
            std::mem::swap(value, rhs);
            return true;
        }
        if let ExprKind::Binary(op @ (Binary::Add | Binary::Subtract), a, b) = &mut rhs.kind {
            if *op == Binary::Add && inert_int(a) && reads(b) {
                // The producer ran first in the original program.
                std::mem::swap(a, b);
            }
            if reads(a) && inert_int(b) {
                std::mem::swap(value, a);
                return true;
            }
        }
        false
    });
    body.reverse();
}

#[cfg(test)]
mod tests {
    use crate::{CompileOptions, compile};

    #[test]
    fn forward_only_private_integer_values() {
        for (body, combined) in [
            ("d[k] = n + d.get(k, 0)", true),
            (
                "v = d.get(k, 0)\n    w = v\n    count = n + w\n    d[k] = count",
                true,
            ),
            ("v = d.get(k, n)\n    d[k] = v - n", true),
            ("v = d.get(k, n)\n    d[k] = n - v", false),
            ("v = d.get(k, n)\n    d[k] = v + 1\n    print(v)", false),
            ("v = d.get(k, n)\n    d[k] = d.pop(k) + v", false),
            ("v = d.get(k, n)\n    d[k] = v + d.pop(k)", false),
            (
                "v = 0\n    try:\n        v = d.get(k, n)\n        d[k] = v + 1\n    finally:\n        print(v)",
                false,
            ),
        ] {
            let source =
                format!("def update(d: dict[str, int], k: str, n: int) -> None:\n    {body}\n");
            let llvm = compile(&source, &CompileOptions::default()).unwrap();
            assert_eq!(
                llvm.contains("call void @imre_dict_accumulate_default("),
                combined,
                "{body}"
            );
        }
    }

    #[test]
    fn private_lookup_keeps_batched_word_counting_available() {
        let source = "def count(words: list[str], d: dict[str, int], n: int) -> None:\n    for k in words:\n        v = d.get(k, 0)\n        d[k] = n + v\n";
        for plain_native in [false, true] {
            let options = CompileOptions {
                plain_native,
                ..Default::default()
            };
            let llvm = compile(source, &options).unwrap();
            assert_eq!(
                llvm.contains("call i64 @imre_dict_count_strings("),
                !plain_native
            );
        }
    }
}
